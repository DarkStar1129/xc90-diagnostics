import hashlib
import tempfile
import tracemalloc
import unittest
from pathlib import Path
try:
    from xc90 import catalog_intelligence as c
except ImportError:
    import catalog_intelligence as c
from test_catalog_intelligence067 import catalog, make_archive

class StreamTests(unittest.TestCase):
    def test_scope_preserves_candidates(self):
        data=catalog();data['parameters'] += [dict(data['parameters'][0],variant_id='9999')]*1000
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.zip';make_archive(path,data)
            full=c.load_catalog(path);scoped=c.load_catalog(path,scoped=True)
            self.assertEqual(c.parameter_candidates(full),c.parameter_candidates(scoped))
            self.assertEqual(c.d904_definition_ok(full),c.d904_definition_ok(scoped))
            self.assertEqual(len(scoped['parameters']),1)
    def test_discarded_row_digest_and_shape(self):
        data=catalog();data['parameters'] += [dict(data['parameters'][0],variant_id='9999')]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.zip'
            def malformed(raw,m):
                raw['parameters.csv']+=b'9999,bad\n';m['files']['parameters.csv']=hashlib.sha256(raw['parameters.csv']).hexdigest()
            make_archive(p,data,malformed)
            with self.assertRaisesRegex(ValueError,'Malformed'):c.load_catalog(p,scoped=True)
            make_archive(p,data,lambda raw,m:raw.update({'parameters.csv':raw['parameters.csv'].replace(b'9999',b'9998')}))
            with self.assertRaisesRegex(ValueError,'digest'):c.load_catalog(p,scoped=True)
    def test_cancel_and_progress(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.zip';make_archive(p,catalog());calls=[]
            with self.assertRaises(c.ReviewCancelled):c.load_catalog(p,scoped=True,cancel=lambda:bool(calls),progress=calls.append)
            self.assertTrue(calls)
    def test_memory_ceiling(self):
        data=catalog();data['parameters'] += [dict(data['parameters'][0],variant_id='9999',name='x'*100)]*120000
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.zip';make_archive(p,data)
            tracemalloc.start()
            try:
                result=c.load_catalog(p,scoped=True);_,peak=tracemalloc.get_traced_memory()
            finally:tracemalloc.stop()
            self.assertEqual(len(result['parameters']),1)
            self.assertLess(peak,8*1024*1024)
    def test_retention_refuses_not_truncates(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.zip';make_archive(p,catalog())
            with patch.object(c,'MAX_RETAINED_ROWS',1):
                with self.assertRaisesRegex(ValueError,'retained-data limit'):c.load_catalog(p,scoped=True)

    def test_complete_review_matches_unfiltered_catalog(self):
        from unittest.mock import patch
        from test_fault_coverage066 import header, end, request, reply, identity_payload, line
        data=catalog();data['parameters'] += [dict(data['parameters'][0],variant_id='9999')]*100
        data['readouts']=[dict(readout_id='1',workshop_id='1',captured_at='synthetic'),dict(readout_id='2',workshop_id='2',captured_at='synthetic')]
        data['faults']=[dict(fault_id='1',readout_id='1',ecu='UEM',hex_value='0004',description='Synthetic',status='Permanent'),dict(fault_id='2',readout_id='2',ecu='UEM',hex_value='0004',description='Other',status='Intermittent')]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.zip';log=Path(d)/'fixture.log';make_archive(p,data)
            log.write_text('\n'.join(header()+[request('18','22F110'),reply(identity_payload(c.TCM_PART)),line('CarComRepository','general_GetEcuId, EcuId: '+c.TCM_PART+', Result: 1323',level='Event'),end()]),encoding='utf-8')
            full=c.load_catalog(p)
            with patch.object(c,'load_catalog',return_value=full):
                expected=c.review(log,p,1,1,None,1)
            self.assertEqual(c.review(log,p,1,1,None,1),expected)
