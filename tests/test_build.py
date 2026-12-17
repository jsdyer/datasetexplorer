"""Small repeatable import failures. No network or credentials needed."""
import gzip
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build


def uid(n):
    return f"aaaaaaaa-1234-4234-abcd-{n:012d}"


def dataset(n):
    return dict(id=uid(n), title=f"Dataset {n}", resources=[
        {"name": "Web link", "format": "CSV", "url": "https://example.org/one.csv"},
        {"name": "Survey", "format": "ZIP", "url": "ftp://example.org/one.zip"},
        {"name": "Broken", "url": "https:/missing-host"},
    ])


class ImportTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.source = self.base / "data.gz"
        self.portal = self.base / "live.json"
        self.stage = self.base / "stage"
        self.stage.mkdir()
        self.source_rows = [dataset(i) for i in range(321)]
        self.portal_ids = [r["id"] for r in self.source_rows]

    def run_build(self):
        self.source.write_bytes(gzip.compress(b"".join(
            json.dumps(row).encode() + b"\n" for row in self.source_rows)))
        self.portal.write_text(json.dumps(dict(success=True, result=self.portal_ids)))
        with patch.object(build, "REFERENCE_SIZE", 321):
            build.build(self.source, self.stage, "2026-12-16", self.portal)

    def test_unsorted_source_and_small_live_difference(self):
        self.portal_ids[-1] = uid(800)
        self.source_rows.reverse()
        self.run_build()
        data = self.stage / "data"
        checks = json.loads((data / "manifest.json").read_text())["checks"]
        self.assertEqual(checks["portal"]["shared"], 320)
        self.assertEqual(checks["portal"]["exportOnly"], 1)
        self.assertEqual(checks["resourceRows"], 963)
        self.assertEqual(checks["webLinks"], 321)
        self.assertEqual(checks["metadataOnly"], 642)
        self.assertEqual(checks["sourceRows"], 321)
        details = json.loads(gzip.decompress((data / "records-0.json.gz").read_bytes()))
        self.assertEqual(details[0][0], uid(320))
        self.assertEqual([r[3] for r in details[0][1][3]], ["https://example.org/one.csv", "", ""])
        self.assertEqual([r[6] for r in details[0][1][3]], ["web", "ftp", "metadata"])

    def test_duplicate_with_same_total(self):
        self.source_rows[-1]["id"] = uid(0).upper()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_build()

    def test_different_ids_same_count(self):
        self.portal_ids[:5] = [uid(400+i) for i in range(5)]
        with self.assertRaisesRegex(ValueError, "overlap"):
            self.run_build()

    def test_truncated_complete_rows(self):
        self.source_rows = self.source_rows[:-8]
        with self.assertRaisesRegex(ValueError, "overlap"):
            self.run_build()

    def test_both_sources_incomplete(self):
        self.source_rows = self.source_rows[:150]
        self.portal_ids = self.portal_ids[:150]
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.run_build()

    def test_missing_records_or_changed_format(self):
        self.source_rows[-1].pop("resources")
        with self.assertRaisesRegex(ValueError, "resource list"):
            self.run_build()

    def test_swapped_detail_pages(self):
        self.run_build()
        data = self.stage / "data"
        with self.assertRaisesRegex(ValueError, "wrong file"):
            build.verify_files(data, set(self.portal_ids), ["index-0.json.gz"],
                               ["records-1.json.gz", "records-0.json.gz"])

    def test_duplicate_reference_keys(self):
        self.portal_ids[-1] = self.portal_ids[1]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.run_build()
