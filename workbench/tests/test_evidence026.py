import copy
import json
import unittest
from pathlib import Path
from xc90.body_review import compare, render, key_evidence, body_comparison

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.d=json.loads(Path(__file__).with_name('release025_captures.json').read_text())
    def test_live_pair_bit_inventory(self):
        text=compare(self.d['off'],self.d['idling'])
        self.assertIn('B1.bit0 0->1',text)
        self.assertIn('B1.bit5 0->1',text)
        self.assertIn('B3.bit4 0->1',text)
        self.assertIn('B4.bit3 0->1',text)
        self.assertIn('647.0',text)
        self.assertIn('mapping',text)
    def test_patterns_and_invalid(self):
        d=copy.deepcopy(self.d['off']);d['body_checks']+=self.d['idling']['body_checks']
        text=key_evidence(d)
        self.assertIn('patterns: 2',text);self.assertIn('B1.bit0',text)
        d['body_checks'][0]['raw_status']='invented'
        self.assertIn('Unverified attempts: 1',key_evidence(d))
    def test_same_ccm_code_changed_bytes(self):
        a=copy.deepcopy(self.d['ccm']);a['body_checks'][0]['frames'][0]['data']='00 80 10 01 8f 29 ee 1b 00 a1 00 39'
        text=compare(a,self.d['ccm'])
        self.assertIn('Present in both: CCM-00A1',text)
        self.assertIn('changed; meaning undecoded',text)
    def test_missing_target_not_absence(self):
        self.assertIn('not captured in both',body_comparison(self.d['off'],self.d['ccm']))
    def test_invalid_latest_does_not_use_old_success(self):
        a=self.d['ccm'];b=copy.deepcopy(a)
        r=copy.deepcopy(b['body_checks'][0]);r['status']='cancelled';b['body_checks'].append(r)
        text=compare(a,b)
        self.assertIn('no absence inferred',text)
        self.assertNotIn('No longer returned: CCM',text)
    def test_empty_reply_is_not_repair(self):
        a=self.d['ccm'];b=copy.deepcopy(a);r=b['body_checks'][0]
        r['frames']=r['frames'][:1];r['frames'][0]['data']='00 80 10 01 cb 29 ee 1b 00 00 00 00'
        text=compare(a,b)
        self.assertIn('No longer returned: CCM-00A1',text)
        self.assertIn('do not establish a repair',text)
    def test_identity_guard(self):
        a=self.d['ccm'];b=copy.deepcopy(a);b['vins']={'x':'DIFFERENT'}
        self.assertIn('comparison refused',compare(a,b))
        self.assertNotIn('BODY FAULT COMPARISON',compare(a,b))
    def test_supplied_ccm_recomputed(self):
        d=self.d['ccm'];d['body_checks'][0]['fault_result']={'state':'fake'}
        self.assertIn('CCM-00A1',render(d))
        self.assertTrue(d['body_checks'][0]['obd_after_verified'])
    def test_empty_key_evidence(self):
        self.assertIn('Missing: a complete key-status block',key_evidence({}))
