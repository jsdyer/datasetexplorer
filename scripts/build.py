#!/usr/bin/env python3
"""Download and preprocess the official Open Government source into a static site."""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
MODE = "catalogue"
CATALOGUE = "https://open.canada.ca/static/od-do-canada.jsonl.gz"
SOURCE = CATALOGUE
DIRECTORY = "https://open.canada.ca/data/api/3/action/package_list"
# Reviewed complete JSONL on 2026-12-16. Require review if BOTH channels shrink.
REFERENCE_SIZE = 48567
ID = re.compile(r"^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$", re.I)
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def translated(obj, key, lang):
    value = obj.get(key)
    return clean(value.get(lang)) if isinstance(value, dict) else ""


def date_only(value):
    text = clean(value)[:10]
    if DATE.fullmatch(text):
        try:
            return datetime.fromisoformat(text).date().isoformat()
        except ValueError:
            pass
    return ""


def download(path, url=SOURCE):
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "CoolCode static catalogue snapshot builder/1.0"})
            with urlopen(req, timeout=90) as response, path.open("wb") as output:
                shutil.copyfileobj(response, output)
                length = response.headers.get("Content-Length")
                if length is not None and output.tell() != int(length):
                    raise OSError("Incomplete catalogue response")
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


def resource_fields(raw):
    if not isinstance(raw, list):
        raise ValueError("Missing resource list")
    for res in raw:
        if not isinstance(res, dict):
            raise ValueError("Invalid catalogue resource")
        name = translated(res, "name_translated", "en") or clean(res.get("name"))
        fr = translated(res, "name_translated", "fr")
        url = clean(res.get("url"))
        # Preserve the publisher's label and format even when the URL cannot
        # become a browser link. Never invent or repair a URL.
        filename = ""
        access = "metadata"
        try:
            parts = urlsplit(url)
            if parts.scheme in ("ftp", "amqps"):
                access = parts.scheme
            if parts.scheme in ("https", "http") and parts.hostname and parts.username is None:
                _ = parts.port  # validates the declared port
                if not re.search(r"[\s\\]", parts.netloc):
                    filename = unquote(parts.path.rsplit("/", 1)[-1])
                    access = "web"
        except ValueError:
            pass
        fmt = clean(res.get("format")).upper() or "UNSPECIFIED"
        yield [name or fr or filename or "Publisher resource", fr, fmt,
               url if access == "web" else "", filename, clean(res.get("size")), access]


def verify_listing(ids, directory):
    if len(ids) * 10 < REFERENCE_SIZE * 9:
        raise ValueError(f"Only {len(ids)} entries. Review export coverage before publishing.")
    if directory is None:
        return None
    doc = json.loads(directory.read_bytes())
    keys = doc.get("result") if isinstance(doc, dict) and doc.get("success") is True else None
    if not isinstance(keys, list) or not keys or not all(isinstance(i, str) and ID.fullmatch(i) for i in keys):
        raise ValueError("Invalid independent portal ID list")
    live = {i.lower() for i in keys}
    if len(live) != len(keys):
        raise ValueError("Duplicate ID in portal list")
    # The live catalogue changes between exports. Never silently replace
    # source records or treat the two timestamps as the same edition.
    shared = len(live & ids)
    if shared * 100 < max(len(live), len(ids)) * 99:
        raise ValueError(f"ID overlap below 99% ({shared} shared, {len(live)} live, {len(ids)} exported)")
    return {"source": DIRECTORY, "live": len(live), "shared": shared,
            "liveOnly": len(live) - shared, "exportOnly": len(ids) - shared}


def verify_files(data, ids, index, shards):
    # Read back the actual deliverables. Equal counts cannot detect a
    # duplicated page, a wrong detail number or a missing resource.
    pending = {}
    for name in index:
        for row in json.loads(gzip.decompress((data / name).read_bytes())):
            if row[0] in pending:
                raise ValueError("Repeated search record")
            pending[row[0]] = row[9], row[8]
    if pending.keys() != ids:
        raise ValueError("Search identifiers differ from export")
    for number, name in enumerate(shards):
        for uid, detail in json.loads(gzip.decompress((data / name).read_bytes())):
            if pending.pop(uid, None) != (number, len(detail[3])):
                raise ValueError("Unmatched detail, wrong file or changed resource count")
    if pending:
        raise ValueError("Missing detail records")


def catalogue(path, counts):
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8-sig") as stream:
        for n, line in enumerate(stream, 1):
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError(f"Invalid catalogue entry on line {n}")
            counts["sourceRows"] += 1
            uid = clean(item.get("id"))
            title = translated(item, "title_translated", "en") or clean(item.get("title"))
            french = translated(item, "title_translated", "fr")
            if not ID.fullmatch(uid) or uid.lower() in seen or not (title or french):
                raise ValueError(f"Bad or duplicate identifier or absent title on line {n}")
            seen.add(uid.lower())
            organization = item.get("organization") or {}
            org = clean(organization.get("title")).split("|")[0].strip() if isinstance(organization, dict) else ""
            date = date_only(item.get("date_modified") or item.get("metadata_modified"))
            resources = list(resource_fields(item.get("resources")))
            counts["resourceRows"] += len(item["resources"])
            counts["webLinks"] += sum(r[6] == "web" for r in resources)
            counts["metadataOnly"] += sum(r[6] != "web" for r in resources)
            formats = sorted({res[2] for res in resources})
            names = dict.fromkeys(label for r in resources for label in (r[0], r[1], r[4]) if label)
            words = item.get("keywords") or {}
            keywords = []
            if isinstance(words, dict):
                for lang in ("en", "fr"):
                    group = words.get(lang)
                    if isinstance(group, list):
                        keywords.extend(clean(k) for k in group)
            terms = " ".join(dict.fromkeys([*keywords, *names]))
            notes = translated(item, "notes_translated", "en") or clean(item.get("notes")) or translated(item, "notes_translated", "fr")
            licence = clean(item.get("license_title"))
            details = [notes[:5000], licence, clean(item.get("license_url")), resources, date_only(item.get("date_published"))]
            yield [uid, title or french, french, org, date, formats, date, terms, len(resources)], details


def build(path, stage, updated, directory=None):
    data = stage / "data"
    data.mkdir()
    rows = []
    shards = []
    details = []
    counts = dict(sourceRows=0, resourceRows=0, webLinks=0, metadataOnly=0)
    for row, detail in catalogue(path, counts):
        if detail is not None:
            shard = len(shards)
            row.append(shard)
            details.append([row[0], detail])
            if len(details) >= 320:
                name = f"records-{shard}.json.gz"
                write_json(data / name, details)
                shards.append(name)
                details = []
        rows.append(row)
    if details:
        name = f"records-{len(shards)}.json.gz"
        write_json(data / name, details)
        shards.append(name)
    ids = {row[0] for row in rows}
    if counts["sourceRows"] != len(ids) or counts["resourceRows"] != counts["webLinks"] + counts["metadataOnly"]:
        raise ValueError("Unaccounted catalogue rows or resources")
    counts["portal"] = verify_listing({uid.lower() for uid in ids}, directory)
    counts["idSha256"] = hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()
    rows.sort(key=lambda x: (x[6], x[0]), reverse=True)
    # Year/org/format labels are derived directly from the same rows as search.
    index = []
    for offset in range(0, len(rows), 12000):
        name = f"index-{len(index)}.json.gz"
        write_json(data / name, rows[offset:offset + 12000])
        index.append(name)
    verify_files(data, ids, index, shards)
    write_json(data / "manifest.json", {
        "checks": counts,
        "mode": MODE, "count": len(rows), "source": SOURCE, "publisherDate": updated,
        "built": datetime.now(timezone.utc).date().isoformat(), "newest": rows[0][4],
        "index": index, "shards": shards,
    })
    initial = sum((data / name).stat().st_size for name in index)
    print(f"{len(rows):,} entries, {initial / 1024 ** 2:.1f} MiB compressed search index, {len(shards)} detail files")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, help="Saved package_list JSON for an offline check with --input")
    p.add_argument("--input", type=Path, help="Use a locally saved official export")
    p.add_argument("--output", type=Path, default=ROOT / "dist")
    args = p.parse_args()
    output = args.output.resolve()
    if output == ROOT or output in ROOT.parents or output == ROOT / "web" or (ROOT / "web") in output.parents:
        p.error("Choose a dedicated output directory outside the source web directory.")
    if args.directory and not args.input:
        p.error("Use --directory with --input")
    if any(f and f.resolve().is_relative_to(output) for f in (args.input, args.directory)):
        p.error("Keep the local export outside the output directory.")
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="coolcode-data-", dir=output.parent) as tmp:
            temp = Path(tmp)
            src = args.input or (temp / "source")
            updated = "" if args.input else download(src)
            stage = temp / "site"
            shutil.copytree(ROOT / "web", stage)
            directory = args.directory
            if not args.input:
                directory = temp / "package_list.json"
                download(directory, DIRECTORY)
            build(src, stage, updated, directory)
            from singapore import build_health
            build_health(stage)
            subprocess.run([
                sys.executable, str(ROOT / "merged/opendatagraveyard/scripts/build.py"),
                "--saved", "--output", str(stage / "opendatagraveyard"),
            ], check=True)
            if output.exists():
                shutil.rmtree(output)
            stage.replace(output)
    except (OSError, ValueError, KeyError, EOFError, subprocess.CalledProcessError) as exc:
        p.exit(1, f"Build failed: {exc}\n")


if __name__ == "__main__":
    main()
