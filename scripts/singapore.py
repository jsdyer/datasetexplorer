"""Collect a bounded set of Singapore catalogue records without downloading datasets."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / 'web/singapore.json'
CONFIG = ROOT / 'scripts/sg-collections.json'
KEY = 'DATA_GOV_SG_API_KEY'
BASE = 'https://api-production.data.gov.sg/v2/public/api/collections/'
STATES = ('missing', 'rejected', 'quota', 'upstream', 'invalid')
MAX_BYTES = 2_000_000
UTC = timezone.utc


def require(value):
    if not value:
        raise ValueError('Invalid Singapore metadata')


def collection_id(value):
    require(isinstance(value, str) and re.fullmatch('[1-9][0-9]{0,9}', value))
    return value


def stamp(value):
    require(isinstance(value, str) and len(value) <= 38)
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    require(dt.tzinfo is not None)
    return dt


def validate_sample(sample):
    require(set(sample) == {'checkedAt', 'datasets'})
    checked = stamp(sample['checkedAt'])
    rows = sample['datasets']
    require(isinstance(rows, list) and 0 < len(rows) <= 3000)
    seen = set()
    for r in rows:
        require(set(r) == {'id', 'title', 'collection', 'agency', 'collectionId', 'format',
                           'created', 'updated', 'start', 'end'})
        require(re.fullmatch('d_[a-f0-9]{32}', r['id']) and r['id'] not in seen)
        seen.add(r['id'])
        collection_id(r['collectionId'])
        for k in ('title', 'collection', 'agency', 'format'):
            v = r[k]
            require(isinstance(v, str) and v.strip() and len(v) <= 600 and v.isprintable())
        for k in ('created', 'updated'):
            require(stamp(r[k]) <= checked + timedelta(days=1))
        start = stamp(r['start']) if r['start'] is not None else None
        end = stamp(r['end']) if r['end'] is not None else None
        require(not start or not end or start <= end)


def validate(doc):
    require(set(doc) == {'status', 'checkedAt', 'lastSuccessAt', 'sample'})
    require(doc['status'] in ('ok', *STATES))
    checked = stamp(doc['checkedAt'])
    if doc['sample'] is None:
        require(doc['status'] != 'ok' and doc['lastSuccessAt'] is None)
    else:
        validate_sample(doc['sample'])
        require(doc['sample']['checkedAt'] == doc['lastSuccessAt'])
        success = stamp(doc['lastSuccessAt'])
        require(success == checked if doc['status'] == 'ok' else success < checked)


class SourceError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(cid, key):
    url = BASE + collection_id(cid) + '/metadata?withDatasetMetadata=true'
    headers = {'x-api-key': key, 'Accept': 'application/json',
               'User-Agent': 'CoolCode Dataset Explorer/1.0 (https://coolcode.ca/datasetexplorer/)'}
    try:
        with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=25) as response:
            require(response.status == 200 and response.geturl() == url)
            body = response.read(MAX_BYTES + 1)
            require(len(body) <= MAX_BYTES and key.encode() not in body)
            return json.loads(body)
    except HTTPError as e:
        e.close()
        if e.code in (401, 403):
            raise SourceError('rejected') from None
        raise SourceError('quota' if e.code == 429 else 'upstream') from None
    except OSError:
        raise SourceError('upstream') from None


def parse(cid, payload):
    code = payload['code']
    if code in (401, 403, 429):
        raise SourceError('quota' if code == 429 else 'rejected')
    require(type(code) is int and code == 0 and not payload.get('errorMsg'))
    data = payload['data']
    meta, items = data['collectionMetadata'], data['datasetMetadata']
    children = meta['childDatasets']
    require(meta['collectionId'] == cid and isinstance(items, list) and items)
    require(isinstance(children, list) and len(set(children)) == len(children) == len(items))
    require(set(children) == {r['datasetId'] for r in items})
    for r in items:
        require(isinstance(r['collectionIds'], list) and cid in r['collectionIds'])
        yield dict(id=r['datasetId'], title=r['name'], collection=meta['name'], collectionId=cid,
                   agency=r['managedBy'], format=r['format'], created=r['createdAt'],
                   updated=r['lastUpdatedAt'], start=r.get('coverageStart'), end=r.get('coverageEnd'))


def collect(now, key, ids, previous=None, get=request, pause=time.sleep):
    checked = now.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
    if previous:
        validate(previous)
        require(stamp(checked) > stamp(previous['checkedAt']))
    old = previous and previous['sample']
    sample = old
    try:
        if not key:
            raise SourceError('missing')
        if not re.fullmatch(r'[!-~]{1,1024}', key):
            raise SourceError('rejected')
        require(isinstance(ids, list) and 1 <= len(ids) <= 20 and len(set(ids)) == len(ids))
        rows = []
        for cid in ids:
            if rows:
                pause(3)
            rows.extend(parse(cid, get(collection_id(cid), key)))
        candidate = dict(checkedAt=checked, datasets=rows)
        validate_sample(candidate)
        require(key not in json.dumps(candidate, ensure_ascii=False))
        if old:
            saved = {r['id']: stamp(r['updated']) for r in old['datasets'] if r['collectionId'] in ids}
            for r in rows:
                require(r['id'] not in saved or stamp(r['updated']) >= saved[r['id']])
        sample, status = candidate, 'ok'
    except SourceError as e:
        status = str(e) if str(e) in STATES else 'invalid'
    except Exception:
        # Never log raw errors, headers or response bodies.
        status = 'invalid'
    doc = dict(status=status, checkedAt=checked, lastSuccessAt=sample and sample['checkedAt'], sample=sample)
    validate(doc)
    return doc


def build_health(stage):
    path = stage / 'singapore.json'
    if path.exists():
        doc = json.loads(path.read_bytes())
        validate(doc)
    else:
        doc = dict(status='pending', checkedAt=None, lastSuccessAt=None, sample=None)
        path.write_text(json.dumps(doc) + '\n')
    health = {k: doc[k] for k in ('status', 'checkedAt', 'lastSuccessAt')}
    (stage / 'api-health.json').write_text(json.dumps([dict(key=KEY, **health)]) + '\n')


def main():
    previous = json.loads(STORE.read_bytes()) if STORE.exists() else None
    doc = collect(datetime.now(UTC), os.environ.get(KEY, '').strip(), json.loads(CONFIG.read_bytes()), previous)
    STORE.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    print('Singapore catalogue check', doc['status'])
    if doc['status'] != 'ok':
        if not os.getenv('GITHUB_OUTPUT'):
            raise SystemExit(1)
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            print('failed=true', file=output)


if __name__ == '__main__':
    main()
