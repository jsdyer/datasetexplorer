"""Exercise one complete Singapore capture and its negative paths without the provider."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import singapore as sg

NOW = datetime(2026, 12, 19, 18, tzinfo=timezone.utc)
WHEN = '2026-02-19T23:35:58+08:00'


def fixture(cid, key):
    uid = 'd_' + cid.zfill(32)
    item = dict(datasetId=uid, name='Resale flats '+cid, format='CSV', managedBy='Housing Board',
                collectionIds=[cid], createdAt=WHEN, lastUpdatedAt=WHEN, description='private '+key,
                coverageStart='2017-12-01T08:00:00+08:00', coverageEnd='2018-01-01T00:00:00+08:00')
    return dict(code=0, data=dict(
        collectionMetadata=dict(collectionId=cid, name='Housing '+cid, childDatasets=[uid]),
        datasetMetadata=[item]))


class SingaporeTests(TestCase):
    def setUp(self):
        self.first = sg.collect(NOW, 'synthetic', ['189'], get=fixture)

    def test_extend_config_and_keep_older_capture(self):
        self.assertEqual(self.first['status'], 'ok')
        capture = sg.collect(NOW+timedelta(hours=1), 'synthetic', ['189','8001'], self.first,
                             get=fixture, pause=lambda _:None)
        self.assertEqual(len(capture['sample']['datasets']), 2)
        self.assertEqual(capture['sample']['datasets'][0]['updated'], WHEN)
        self.assertNotIn('synthetic', json.dumps(capture))
        self.assertEqual(len(self.first['sample']['datasets']), 1)
        sg.validate(self.first)

    def test_partial_or_changed_responses_never_replace_prior(self):
        for edit in ('drop', 'repeat', 'echo', 'agency', 'id', 'time', 'backwards', 'date', 'link'):
            def source(cid, key):
                doc = fixture(cid, key)
                if cid=='189':
                    return doc
                meta = doc['data']['collectionMetadata']
                rows = doc['data']['datasetMetadata']
                if edit=='drop': rows.clear()
                if edit=='repeat': rows.append(rows[0])
                if edit=='echo': rows[0]['name'] = key
                if edit=='agency': rows[0]['managedBy'] = ''
                if edit=='id': meta['collectionId'] = '999'
                if edit=='time': rows[0]['lastUpdatedAt'] = 'not a date'
                if edit=='backwards': rows[0]['coverageEnd'] = '2010-01-01T00:00:00Z'
                if edit=='date': rows[0]['createdAt'] = '2099-12-20T00:00:00Z'
                if edit=='link': rows[0]['collectionIds'] = []
                return doc
            failed = sg.collect(NOW+timedelta(days=1),'synthetic',['189','306'],self.first,get=source,pause=lambda _:None)
            self.assertEqual(failed['status'],'invalid',edit)
            self.assertEqual(failed['sample'], self.first['sample'])
            self.assertEqual(failed['lastSuccessAt'],self.first['checkedAt'])
        def rollback(cid,key):
            doc = fixture(cid,key)
            doc['data']['datasetMetadata'][0]['lastUpdatedAt']='2025-12-01T00:00:00Z'
            return doc
        self.assertEqual(sg.collect(NOW+timedelta(days=1),'synthetic',['189'],self.first,get=rollback)['status'],'invalid')

    def test_fail_closed(self):
        with patch.object(sg,'build_opener') as opener:
            self.assertEqual(sg.collect(NOW,'',['189'])['status'],'missing')
            self.assertEqual(sg.collect(NOW,'synthetic',['../elsewhere'])['status'],'invalid')
            opener.assert_not_called()
            self.assertIsNone(sg.NoRedirect().redirect_request(None,None,None,None,None,None))
            for http,status in [(401,'rejected'),(403,'rejected'),(429,'quota'),(502,'upstream')]:
                opener.return_value.open.side_effect=HTTPError('https://example.org',http,'synthetic',{},None)
                doc=sg.collect(NOW,'synthetic',['189'])
                self.assertEqual(doc['status'],status)
                self.assertNotIn('synthetic',json.dumps(doc))
                req=opener.return_value.open.call_args.args[0]
                self.assertEqual(req.get_header('X-api-key'),'synthetic')
                self.assertEqual(req.full_url,sg.BASE+'189/metadata?withDatasetMetadata=true')

    def test_health_contains_no_payload(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            sg.build_health(p)
            self.assertEqual(json.loads((p/'api-health.json').read_bytes())[0]['status'],'pending')
            (p/'singapore.json').write_text(json.dumps(self.first))
            sg.build_health(p)
            health=json.loads((p/'api-health.json').read_bytes())
            self.assertEqual(health,[dict(key=sg.KEY,status='ok',checkedAt=self.first['checkedAt'],
                                          lastSuccessAt=self.first['checkedAt'])])
