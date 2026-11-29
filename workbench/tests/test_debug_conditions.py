import copy
import json
import unittest
from pathlib import Path
from unittest.mock import Mock
from xc90.debug_evidence import inspect_bytes, summarize
from xc90.capture_conditions import normalize, describe
from xc90.body_review import render, verified_raw
from xc90.body_faults import decode
from xc90.session import Session

TX = '''>> 1.000s PTWriteMsgs(14, 00000000, 1, 2000)
   Msg[0] 32772:CAN_PS. 12 bytes. TxF=00000100
   \\__  00 0f ff fe cd 40 a6 6c 41 01 00 00
'''
FIRST = '''<< 1.010s PTReadMsgs(14, 00000000, 1, 60)
   Msg[0] 1.001s. 32772:CAN_PS. Actual data 12 of 12 bytes. RxS=00000100
   \\__  00 80 00 03 8f 40 e6 6c 41 1e 23 43
'''
LAST = '''<< 1.030s PTReadMsgs(14, 00000000, 1, 60)
   Msg[0] 1.020s. 32772:CAN_PS. Actual data 12 of 12 bytes. RxS=00000100
   \\__  00 80 00 03 49 00 00 00 00 00 00 00
'''
FULL=(TX+FIRST+LAST).encode()

class DebugTests(unittest.TestCase):
    def test_complete(self):
        r=inspect_bytes(FULL)
        self.assertEqual([e['value'] for e in r['events'] if e['kind']=='key'],['E66C411E234300'])
    def test_cumulative_midline_boundary(self):
        a=FULL[:-8]
        rows=summarize([('long',FULL),('short',a)])
        self.assertEqual(rows[0]['keys'],{})
        self.assertEqual(rows[1]['keys'],{'E66C411E234300':1})
        self.assertEqual(rows[1]['tx'],{})
        self.assertEqual(rows[1]['parent'],'short')
    def test_duplicate(self):
        rows=summarize([('a',FULL),('b',FULL)])
        self.assertTrue(rows[1]['duplicate']);self.assertEqual(rows[1]['keys'],{})
    def test_independent(self):
        rows=summarize([('a',FULL),('b',b'Independent\n'+FULL)])
        self.assertIsNone(rows[1]['parent']);self.assertEqual(sum(rows[1]['keys'].values()),1)
    def test_wrong_source(self):
        r=inspect_bytes(FULL.replace(b'00 80 00 03 49',b'00 80 00 04 49'))
        self.assertFalse(any(e['kind']=='key' for e in r['events']))
    def test_wrong_metadata(self):
        r=inspect_bytes(FULL.replace(b'RxS=00000100',b'RxS=00000000'))
        self.assertFalse(any(e['kind']=='key' for e in r['events']))
    def test_no_request(self):
        r=inspect_bytes((FIRST+LAST).encode())
        self.assertEqual(r['events'],[])
    def test_reset_does_not_pair(self):
        r=inspect_bytes((TX+FIRST+'-- 1.02s PTClose(1)\n'+LAST).encode())
        self.assertFalse(any(e['kind']=='key' for e in r['events']))
    def test_extra_frame_rejected(self):
        r=inspect_bytes((TX+FIRST+LAST+LAST).encode())
        self.assertFalse(any(e['kind']=='key' for e in r['events']))
    def test_limits_and_nul(self):
        with self.assertRaises(ValueError):summarize([])
        with self.assertRaises(ValueError):inspect_bytes(b'\x00')

class ConditionsTests(unittest.TestCase):
    def test_defaults_not_assumed(self):
        self.assertEqual(set(normalize().values()),{'unknown'})
        self.assertIn('not recorded',describe(None))
    def test_invalid_rejected(self):
        with self.assertRaises(ValueError):normalize({'engine':'racing'})
        with self.assertRaises(ValueError):normalize({'secret':'x'})
    def test_copy_and_display(self):
        a={'engine':'off','lower_hatch':'open'};b=normalize(a);a['engine']='idling'
        self.assertEqual(b['engine'],'off');self.assertIn('not measured',describe(b))
    def test_session_retains_conditions_without_hardware(self):
        s=Session.__new__(Session);s.source='simulator';s.body_checks=[]
        a={'passenger_door':'open','blower':'off'}
        r=s.check_cem(conditions=a);a['blower']='on'
        self.assertEqual(r['reported_conditions']['blower'],'off')
        self.assertIn('passenger door=open',render({'body_checks':[r]}))
    def test_actual_cem_and_five_body_captures(self):
        d=json.loads(Path(__file__).with_name('release026_captures.json').read_text())
        rows=d['body_checks'];self.assertEqual(len(rows),7)
        self.assertTrue(all(r['obd_after_verified'] and r['cleanup_errors']==[] for r in rows))
        self.assertEqual(verified_raw(rows[0]),'E66C411E234300')
        codes=[c['code'] for r in rows[2:] for c in decode(r)['codes']]
        self.assertEqual(codes,['CCM-00A1','UEM-0004','AUD-0002'])
        # Old report does not gain invented conditions.
        self.assertTrue(all('reported_conditions' not in r for r in rows))
