import copy
import json
from pathlib import Path
import unittest
from xc90.body_faults import decode
from xc90.body_review import render

ROWS=json.loads(Path(__file__).with_name('body_fault_fixtures.json').read_text())

class BodyFaultDecodeTests(unittest.TestCase):
    def test_real_car_captures(self):
        expected={'29':'CCM-00A1','47':'UEM-0004','6D':'AUD-0002'}
        for row in ROWS:
            with self.subTest(target=row['target']):
                d=decode(row)
                if row['target'] in expected:
                    self.assertEqual(d['state'],'fault record received')
                    self.assertEqual(d['codes'][0]['code'],expected[row['target']])
                    self.assertEqual(len(bytes.fromhex(d['codes'][0]['raw_status_counters'])),6)
                else:
                    self.assertEqual(d['state'],'empty reply');self.assertEqual(d['codes'],[])
                self.assertTrue(row['obd_after_verified'])
    def test_aud_intermediates(self):
        row=next(r for r in ROWS if r['target']=='6D')
        self.assertEqual(decode(row)['intermediate_replies'],['7EAE23','7EAE23'])
        self.assertIn('AUD-0002',render({'body_checks':[row]}))
        r=copy.deepcopy(row);r['frames']=r['frames'][:2]
        self.assertIsNone(decode(r)['codes'])
    def test_missing_duplicate_reordered_frames_unknown(self):
        row=ROWS[0]
        variants=[[],row['frames'][:1],row['frames'][:2],list(reversed(row['frames'])),row['frames']*2]
        for frames in variants:
            r=dict(row,frames=frames)
            self.assertIsNone(decode(r)['codes'])
    def test_wrong_source_target_metadata_padding(self):
        for field,value in [('protocol',6),('rx_status',0x109),('data_size',11),('extra_data_index',5),('data','bad hex')]:
            r=copy.deepcopy(ROWS[0]);r['frames'][0][field]=value
            self.assertIsNone(decode(r)['codes'])
        r=copy.deepcopy(ROWS[0]);r['target']='47';self.assertIsNone(decode(r)['codes'])
        r=copy.deepcopy(ROWS[0]);r['frames'][-1]['data']=r['frames'][-1]['data'][:-2]+'01'
        self.assertIsNone(decode(r)['codes'])
    def test_failed_or_cancelled_capture_never_empty(self):
        row=next(r for r in ROWS if r['target']=='40')
        for status in ['stopped','transport error; unknown','frame limit; status unknown','not started']:
            self.assertIsNone(decode(dict(row,status=status))['codes'])
    def test_saved_decoded_result_not_trusted(self):
        r=copy.deepcopy(ROWS[0]);r['frames']=[];r['fault_result']={'state':'empty reply','codes':[]}
        self.assertIsNone(decode(r)['codes'])
        self.assertIn('Fault status UNKNOWN',render({'body_checks':[r]}))
    def test_unknown_code_kept_without_guess(self):
        r=copy.deepcopy(ROWS[0]);r['frames'][0]['data']=r['frames'][0]['data'].replace('00 a1','12 34')
        d=decode(r);self.assertEqual(d['codes'][0]['code'],'CCM-1234')
        self.assertEqual(d['codes'][0]['description'],'Description unavailable')
