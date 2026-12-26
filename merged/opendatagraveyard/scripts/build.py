#!/usr/bin/env python3
"""Download and preprocess the official Open Government source into a static site."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "snapshot"
MODE = "graveyard"
DELETED = ("https://open.canada.ca/data/dataset/2916fad5-ebcc-4c86-b0f3-4f619b29f412"
           "/resource/d22d2aca-155b-4978-b5c1-1d39837e1993/download/deleted.csv")
SOURCE = DELETED
KEYS = {
    "title": "Title (English) / Titre (anglais)",
    "french": "Title (French) / Titre (français)",
    "org": "Organization / Organisation",
    "id": "Record ID / Identificateur du dossier",
    "date": "Date and Time Deleted/ Date et heure de suppression",
}
ID = re.compile(r"^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$", re.I)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def date_only(value):
    text = clean(value)[:10]
    if DATE.fullmatch(text):
        try:
            return datetime.fromisoformat(text).date().isoformat()
        except ValueError:
            pass
    return ""


def download(path):
    for attempt in range(3):
        try:
            req = Request(SOURCE, headers={"User-Agent": "CoolCode static catalogue snapshot builder/1.0"})
            with urlopen(req, timeout=90) as response, path.open("wb") as output:
                shutil.copyfileobj(response, output)
                header = response.headers.get("Last-Modified")
            try:
                return parsedate_to_datetime(header).date().isoformat() if header else ""
            except (ValueError, TypeError):
                return ""
        except OSError as exc:
            if attempt == 2:
                raise ValueError(f"Official download failed after three attempts: {exc}") from exc
            print(f"Download retry {attempt + 1}: {exc}", file=sys.stderr)
            time.sleep(2 ** (attempt + 1))


def write_json(path, data):
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    if path.suffix == ".gz":
        with path.open("wb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, compresslevel=6, mtime=0) as out:
            out.write(body)
    else:
        path.write_bytes(body)


def graveyard(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, mode="rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(KEYS.values()).issubset(reader.fieldnames or []):
            raise ValueError(f"Deletion log columns changed: {reader.fieldnames}")
        for line in reader:
            row = {field: clean(line.get(key)) for field, key in KEYS.items()}
            title = row["title"] or row["french"]
            day = date_only(row["date"])
            if not ID.fullmatch(row["id"]) or not title or not day or None in line:
                raise ValueError(f"Invalid deletion at line {reader.line_num}")
            datetime.fromisoformat(row["date"])
            # Preserve repeated deletions, including timestamps on the same day.
            yield [row["id"], title, row["french"], row["org"].split("|")[0].strip(),
                   day, [day[5:7]], row["date"], "", 0]


def build(path, stage, updated, *, built=None):
    data = stage / "data"
    data.mkdir()
    shards = []
    rows = list(graveyard(path))
    if len(rows) < 3934:  # Verified complete 2026-12-26 snapshot
        raise ValueError(f"Only {len(rows)} valid source entries; export appears incomplete.")
    rows.sort(key=lambda x: (x[6], x[0]), reverse=True)
    # Year/org/format labels are derived directly from the same rows as search.
    index = []
    for offset in range(0, len(rows), 12000):
        name = f"index-{len(index)}.json.gz"
        write_json(data / name, rows[offset:offset + 12000])
        index.append(name)
    manifest = {
        "mode": MODE, "count": len(rows), "source": SOURCE, "publisherDate": updated,
        "built": built or datetime.now(timezone.utc).date().isoformat(), "newest": rows[0][4],
        "index": index, "shards": shards,
    }
    write_json(data / "manifest.json", manifest)
    initial = sum((data / name).stat().st_size for name in index)
    print(f"{len(rows):,} entries, {initial / 1024 ** 2:.1f} MiB compressed search index, {len(shards)} detail files")

    return manifest, rows


def history(rows):
    # Repeated IDs are legitimate events. A later dump must retain the full
    # evidence for each one, even if the total number of records increases.
    return Counter(tuple(row[:5] + [row[6]]) for row in rows)


def refresh(path, stage, updated, saved=SNAPSHOT):
    _, rows = build(path, stage, updated)
    previous = json.loads((saved / "manifest.json").read_text())
    if not updated or date_only(updated) != updated or updated < previous["publisherDate"]:
        raise ValueError("Missing or older deletion feed date")
    previous_rows = list(graveyard(saved / "deleted.csv.gz"))
    if len(previous_rows) != previous["count"] or history(previous_rows) - history(rows):
        raise ValueError("Deletion history changed or is incomplete. Review the publisher export.")
    # Keep the complete bilingual CSV, including fields beyond the search index.
    compressed = stage / "deleted.csv.gz"
    with path.open("rb") as source, compressed.open("wb") as target:
        with gzip.GzipFile(filename="", mode="wb", fileobj=target, compresslevel=6, mtime=0) as out:
            shutil.copyfileobj(source, out)
    compressed.replace(saved / "deleted.csv.gz")
    (stage / "data" / "manifest.json").replace(saved / "manifest.json")


def build_saved(stage, saved=SNAPSHOT):
    previous = json.loads((saved / "manifest.json").read_text())
    if not all(previous[key] and date_only(previous[key]) == previous[key]
               for key in ("publisherDate", "built")):
        raise ValueError("Invalid saved deletion feed dates")
    manifest, _ = build(saved / "deleted.csv.gz", stage, previous["publisherDate"], built=previous["built"])
    if manifest != previous:
        raise ValueError("Saved deletion feed does not match its manifest")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--saved", action="store_true", help="Publish the last checked deletion feed offline")
    mode.add_argument("--refresh", action="store_true", help="Check and retain a new official deletion feed")
    mode.add_argument("--input", type=Path, help="Use a locally saved official export")
    p.add_argument("--output", type=Path, default=ROOT / "dist")
    args = p.parse_args()
    if args.refresh:
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            stage = Path(tmp)
            src = stage / "deleted.csv"
            refresh(src, stage, download(src))
        return
    output = args.output.resolve()
    if output.is_relative_to(SNAPSHOT):
        p.error("Keep the saved feed outside the output directory.")
    if output == ROOT or output in ROOT.parents or output == ROOT / "web" or (ROOT / "web") in output.parents:
        p.error("Choose a dedicated output directory outside the source web directory.")
    if args.input and args.input.resolve().is_relative_to(output):
        p.error("Keep the local export outside the output directory.")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="coolcode-data-", dir=output.parent) as tmp:
            temp = Path(tmp)
            src = args.input or (temp / "source")
            stage = temp / "site"
            shutil.copytree(ROOT / "web", stage)
            if args.saved:
                build_saved(stage)
            else:
                build(src, stage, "" if args.input else download(src))
            if output.exists():
                shutil.rmtree(output)
            stage.replace(output)
    except (OSError, ValueError, KeyError, csv.Error, EOFError) as exc:
        p.exit(1, f"Build failed: {exc}\n")


if __name__ == "__main__":
    main()
