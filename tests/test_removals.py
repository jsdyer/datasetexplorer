"""Check original record links, saved timestamps and lossless refreshes offline."""
import csv
import gzip
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from merged.opendatagraveyard.scripts import build as log


class RemovalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.saved = self.root / "snapshot"
        shutil.copytree(log.SNAPSHOT, self.saved)
        self.source = self.root / "deleted.csv"
        self.source.write_bytes(gzip.decompress((self.saved / "deleted.csv.gz").read_bytes()))
        self.manifest = json.loads((self.saved / "manifest.json").read_bytes())
        self.originals = {f.name: f.read_bytes() for f in self.saved.iterdir()}

    def test_offline_build_preserves_original_record_suffixes(self):
        log.build_saved(self.root, self.saved)
        data = self.root / "data"
        self.assertEqual((data / "manifest.json").read_bytes(), self.originals["manifest.json"])
        rows = []
        for name in self.manifest["index"]:
            rows.extend(json.loads(gzip.decompress((data / name).read_bytes())))
        self.assertGreaterEqual(len(rows), 3934)
        self.assertEqual(len(rows), self.manifest["count"])
        self.assertEqual(log.history(rows), log.history(log.graveyard(self.source)))
        dates = {row[6] for row in rows if row[0] == "f061b5e6-6b5d-d417-18b2-d40b8e8cb889"}
        self.assertTrue({"2026-03-18 11:30:56.616131", "2026-03-18 11:30:56", "2025-07-14 00:00:00"} <= dates)
        page = (log.ROOT / "web/index.html").read_text()
        self.assertIn('data-tool-id="opendatagraveyard"', page)
        self.assertEqual(page.count("/assets/tool-metrics.js"), 1)
        self.assertIn('rel="canonical" href="https://coolcode.ca/datasetexplorer/opendatagraveyard/"', page)

    def test_nested_log_probe_is_listed_by_host(self):
        host = json.loads((log.ROOT.parents[1] / "tool.json").read_text())
        nested = json.loads((log.ROOT / "tool.json").read_text())
        self.assertEqual(nested["url"], host["url"] + "opendatagraveyard/")
        probe, = nested["data_info"]["probes"]
        self.assertIn(probe, host["data_info"]["probes"])
        self.assertEqual(probe["url"], "https://coolcode.ca" + nested["url"] + "data/manifest.json")
        self.assertEqual(probe["path"], ["built"])
        self.assertEqual(probe["count_at"]["path"], ["count"])

    def test_older_export_cannot_replace_evidence(self):
        with self.assertRaisesRegex(ValueError, "older"):
            log.refresh(self.source, self.root, "2016-01-01", self.saved)
        self.assertEqual(self.originals, {f.name: f.read_bytes() for f in self.saved.iterdir()})

    def update_source(self, replace_first):
        with self.source.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.reader(file))
        extra = rows[1].copy()
        extra[rows[0].index(log.KEYS["date"])] = "2026-05-08 08:02:01.123456"
        rows[1:2 if replace_first else 1] = [extra]
        with self.source.open("w", encoding="utf-8-sig", newline="") as file:
            csv.writer(file).writerows(rows)

    def test_equal_size_substitution_cannot_replace_evidence(self):
        self.update_source(replace_first=True)
        with self.assertRaisesRegex(ValueError, "history"):
            log.refresh(self.source, self.root, self.manifest["publisherDate"], self.saved)
        self.assertEqual(self.originals, {f.name: f.read_bytes() for f in self.saved.iterdir()})

    def test_additive_refresh_retains_full_export(self):
        self.update_source(replace_first=False)
        log.refresh(self.source, self.root, self.manifest["publisherDate"], self.saved)
        self.assertEqual(gzip.decompress((self.saved / "deleted.csv.gz").read_bytes()), self.source.read_bytes())
        after = json.loads((self.saved / "manifest.json").read_bytes())
        self.assertEqual(after["count"], self.manifest["count"] + 1)
        self.assertEqual(after["publisherDate"], self.manifest["publisherDate"])

    def test_stale_manifest_blocks_publication(self):
        self.manifest["count"] += 1
        (self.saved / "manifest.json").write_text(json.dumps(self.manifest))
        with self.assertRaisesRegex(ValueError, "manifest"):
            log.build_saved(self.root, self.saved)
