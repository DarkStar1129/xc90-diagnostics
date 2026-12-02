import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
try:
    from xc90 import ecm_acceptance as a
except ImportError:
    import ecm_acceptance as a

VIN='TEST1234567890123'
UTC='2026-01-01T00:00:00+00:00'
EXTERNAL=b'Synthetic evidence only'
CODE=dict(code='ECM-U012087',base_code='U0120',failure_type_hex='87',raw_dtc_hex='C12087',status_hex='6C')

def sample(codes=True):
    raw={'0902':(b'\x49\x02\x01'+VIN.encode()).hex(),'22f110':(b'\x62\xf1\x10'+b'30788964 AA'.ljust(24,b'\0')).hex(),'22f188':(b'\x62\xf1\x88'+b'31342618 AA'.ljust(24,b'\0')).hex(),'010c':'410c0000','010d':'410d00','0142':'41423138','03':'4300','07':'4700','0101':'410000076500'}
    raw['0101']='410100076500'
    for mask in a.MASKS:raw[mask]='5902fe'+('c120876c' if codes else '')
    return dict(utc=UTC,raw=raw,vin_sha256=hashlib.sha256(VIN.encode()).hexdigest(),identity={'22f110':'30788964 AA','22f188':'31342618 AA'},rpm=0,speed=0,adapter_v=12.6,ecm_v=12.6,faults={m:[dict(CODE)] if codes else [] for m in a.MASKS},stored=[],pending=[],monitor={'reported_dtc_count':0,'mil_on':False,'readiness_bytes':'07 65 00'})

def fixture():
    response=dict(ack=True,negative=False,reply_hex='54',pending_count=1,completion_reason='all configured responders replied',elapsed_ms=100.0)
    data=[('prepared',dict(source='synthetic-driver-only',before=sample(),external={'sha256':hashlib.sha256(EXTERNAL).hexdigest(),'size':len(EXTERNAL),'name':'private-filename.txt'},conditions_user_confirmed=True)),('armed',sample()),('sent',{'adapter_accepted':True}),('response',response),('finished',dict(response,adapter_accepted=True,after=sample(False),verification='complete in supported masks',status='acknowledged; no faults observed in supported masks'))]
    return [dict(format=a.FORMAT,event=e,utc=UTC,data=d) for e,d in data]

def encode(rows):return ('\n'.join(json.dumps(r) for r in rows)+'\n').encode()

class Acceptance(unittest.TestCase):
    def test_complete_sanitized(self):
        r=a.review_bytes(encode(fixture()),EXTERNAL)
        self.assertTrue(r['positive_ecm_reply']);self.assertFalse(r['physical_acceptance']);self.assertFalse(r['live_authorized']);self.assertEqual(r['pending_count'],1)
        self.assertEqual([x['after_count'] for x in r['comparison']],[0,0]);self.assertEqual(r['comparison'][0]['not_observed_after'],['ECM-U012087'])
        self.assertNotIn(VIN,json.dumps(r));self.assertNotIn(VIN.encode().hex(),json.dumps(r));self.assertNotIn('private-filename',json.dumps(r));self.assertNotIn('reply_hex',json.dumps(r));self.assertEqual(r['external_pre_report'],'hash and size match')
    def test_interrupted_and_postread_failure(self):
        for n in range(1,5):
            r=a.review_bytes(encode(fixture()[:n]));self.assertEqual(r['interrupted'],n>1);self.assertEqual(r['adapter_accepted'],n>=3);self.assertEqual(r['positive_ecm_reply'],n==4);self.assertIsNone(r['comparison'][0]['after_count'])
        rows=fixture();rows[-1]['data'].update(after=None,verification='failed or interrupted',status='acknowledged; post-read failed');r=a.review_bytes(encode(rows));self.assertTrue(r['positive_ecm_reply']);self.assertIn('failed',r['recorded_state'])
    def test_unknown_vs_not_sent(self):
        rows=fixture()[:2];rows.append(dict(format=a.FORMAT,event='finished',utc=UTC,data=dict(ack=False,adapter_accepted=False,after=None,status='not sent')))
        self.assertEqual(a.review_bytes(encode(rows))['recorded_state'],'reported not sent')
        rows[-1]['data']['status']='unknown';self.assertIn('may have occurred',a.review_bytes(encode(rows))['recorded_state'])
        rows=fixture();rows[3]['data'].update(ack=False,reply_hex='',pending_count=8,completion_reason='pending limit reached');rows[-1]['data'].update(rows[3]['data']);rows[-1]['data'].update(after=None,verification='deferred; no automatic post-read',status='unknown');r=a.review_bytes(encode(rows));self.assertFalse(r['positive_ecm_reply']);self.assertIsNone(r['comparison'][0]['after_count'])
    def test_reject_inconsistency(self):
        for index,key,value in [(0,'source','hardware'),(2,'adapter_accepted',False),(3,'ack',False),(3,'pending_count',9),(4,'ack',False),(4,'adapter_accepted',False),(4,'status','not sent')]:
            rows=fixture();rows[index]['data'][key]=value
            with self.subTest(index=index,key=key),self.assertRaises(ValueError):a.review_bytes(encode(rows))
        rows=fixture();rows[-1]['data']['after']['faults'][a.MASKS[0]]=[dict(CODE)];self.assertRaises(ValueError,a.review_bytes,encode(rows))
        rows=fixture();rows[1]['data']['raw']['0142']='41420000';self.assertRaises(ValueError,a.review_bytes,encode(rows))
        self.assertRaises(ValueError,a.review_bytes,encode(fixture()),b'Changed')
        self.assertRaises(ValueError,a.review_bytes,encode(fixture()[1:]))
        self.assertRaises(ValueError,a.review_bytes,encode(fixture())+b'{"event":')
    def test_exclusive_cli_output(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'audit.jsonl';path.write_bytes(encode(fixture()));out=Path(td)/'report.json';argv=[sys.executable,"-m","xc90.ecm_acceptance",str(path),'--output',str(out)]
            r=subprocess.run(argv,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertTrue(out.exists());old=out.read_bytes()
            r=subprocess.run(argv,capture_output=True,text=True);self.assertNotEqual(r.returncode,0);self.assertEqual(old,out.read_bytes())
