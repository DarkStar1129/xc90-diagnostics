import ctypes as C, json, tempfile, threading, unittest
from pathlib import Path
from test_workbench import Fake29DLL, Clock, set_u32
from xc90.j2534 import J2534,Message,make_message
from xc90 import active_service as a
from xc90.service_validation import review_audit,sri_report
from xc90.service_validation_ui import link_audit,linked
from xc90 import maintenance
from xc90.obd import validate_request
VIN='TEST1234567890123'

class ServiceDLL(Fake29DLL):
    def __init__(self,scenario='good'):
        super().__init__();self.scenario=scenario;self.cleared=False;self.rpm=0;self.volts=12600;self.pending=False;self.vin=VIN;self.diag='30788964 AA'
    def Ioctl(self,ident,operation,incoming,outgoing):
        if operation==3:set_u32(outgoing,self.volts);return 0
        return super().Ioctl(ident,operation,incoming,outgoing)
    def WriteMsgs(self,channel,pointer,count,timeout):
        m=C.cast(pointer,C.POINTER(Message)).contents;data=bytes(m.Data[:m.DataSize]);self.sent.append(data);p=data[4:]
        assert m.TxFlags==0x140
        if p==b'\x22\xf1\x10':assert data[:4].hex()=='18da10f1';r=b'\x62\xf1\x10'+self.diag.encode().ljust(24,b'\0')
        else:
            assert data[:4].hex()=='18db33f1'
            if p==b'\x04':
                if self.scenario=='native-error':return 7
                if self.scenario=='negative':r=b'\x7f\x04\x22'
                elif self.scenario=='silent':self.cleared=True;self.queued=[];set_u32(count,1);return 0
                else:self.cleared=self.scenario!='remain';r=b'\x44'
            else:
                r={b'\x09\x02':b'\x49\x02\x01'+self.vin.encode(),b'\x01\x0c':b'\x41\x0c'+(self.rpm*4).to_bytes(2,'big'),b'\x01\x0d':b'\x41\x0d\0',b'\x01\x42':b'\x41\x42'+self.volts.to_bytes(2,'big'),b'\x03':b'\x43\0' if self.cleared else b'\x43\x01\x03\x00',b'\x07':b'\x47\x01\x03\x01' if self.pending else b'\x47\0',b'\x01\x01':b'\x41\x01'+(b'\0' if self.cleared else b'\x81')+b'\x07\x65\0'}[p]
        msg=make_message(a.RESPONSE,r,can_bits=29);msg.RxStatus=0x100;self.queued=[msg];set_u32(count,1);return 0

class ActiveService(unittest.TestCase):
    def setup(self,scenario='good'):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);p=Path(d.name);e=p/'prior.txt';e.write_text('Synthetic saved pre-service evidence');log=p/'audit.jsonl';f=ServiceDLL(scenario);from xc90.service_interlock import initialize;registry=p/'interlock.sqlite3';initialize(registry,reviewed=True);t=J2534('fake',dll=f,clock=Clock(),service_registry=registry);t.open();self.addCleanup(t.close);return t,f,e,log
    def count(self,f):return sum(x[4:]==b'\x04' for x in f.sent)
    def test_native_path_once_and_independent_review(self):
        t,f,e,log=self.setup();p=a.prepare(t,VIN,e,log,True);self.assertEqual(self.count(f),0)
        self.assertEqual(review_audit(log)['events'],['prepared']);r=a.execute(p,t,a.CONFIRM);self.assertEqual(self.count(f),1);self.assertIn('now empty',r['status']);v=review_audit(log);self.assertTrue(v['positive_ecm_reply']);self.assertEqual(v['after_codes']['stored'],[])
        with self.assertRaises(ValueError):a.execute(p,t,a.CONFIRM)
        with self.assertRaises(ValueError):a.prepare(t,VIN,e,log.with_name('retry.jsonl'),True)
        with self.assertRaises(ValueError):validate_request(b'\x04')
        db=log.with_suffix('.sqlite3');j=maintenance.save_job(db,{'title':'Investigate emissions','status':'Planned'});link_audit(db,j,log);self.assertEqual(linked(db)[0]['job_id'],j);self.assertEqual(maintenance.jobs(db)[0]['status'],'Planned')
    def test_safety_rejections(self):
        for case in ('voltage','rpm','vin','diag','empty','no-consent','stop'):
            with self.subTest(case=case):
                t,f,e,log=self.setup();stop=threading.Event();consent=True
                if case=='voltage':f.volts=11800
                elif case=='rpm':f.rpm=650
                elif case=='vin':f.vin='TEST1234567890124'
                elif case=='diag':f.diag='unknown'
                elif case=='empty':f.cleared=True
                elif case=='no-consent':consent=False
                elif case=='stop':stop.set()
                with self.assertRaises(ValueError):a.prepare(t,VIN,e,log,consent,stop)
                self.assertEqual(self.count(f),0);self.assertFalse(log.exists())
    def test_changed_state_or_missing_confirmation_never_writes(self):
        for case in ('state','confirmation','expired','changed-audit','stop'):
            with self.subTest(case=case):
                t,f,e,log=self.setup();p=a.prepare(t,VIN,e,log,True);stop=threading.Event();confirm=a.CONFIRM
                if case=='state':f.pending=True
                elif case=='confirmation':confirm='no'
                elif case=='expired':p.when-=121
                elif case=='changed-audit':log.write_text('modified')
                elif case=='stop':stop.set()
                with self.assertRaises(ValueError):a.execute(p,t,confirm,stop)
                self.assertEqual(self.count(f),0)
    def test_uncertain_outcomes_and_remaining_codes(self):
        for scenario in ('native-error','negative','silent','remain'):
            with self.subTest(scenario=scenario):
                t,f,e,log=self.setup(scenario);p=a.prepare(t,VIN,e,log,True);r=a.execute(p,t,a.CONFIRM);self.assertEqual(self.count(f),1);self.assertNotIn('now empty',r['status']);v=review_audit(log)
                if scenario=='remain':self.assertIn('remain',v['result'])
                else:self.assertIn('Unverified',v['result']);self.assertFalse(v['positive_ecm_reply'])
    def test_raw_audit_mismatch_and_sri_scope(self):
        t,f,e,log=self.setup();p=a.prepare(t,VIN,e,log,True);r=a.execute(p,t,a.CONFIRM)
        lines=[json.loads(x) for x in log.read_text().splitlines()];lines[0]['data']['before']['rpm']=1;log.write_text('\n'.join(json.dumps(x) for x in lines))
        with self.assertRaises(ValueError):review_audit(log)
        r=sri_report({'alternate_parameters':[{'variant_id':'1267','parenttype':'BLOFF','name':'Engine time since service =','bits':'16'},{'variant_id':'194','parenttype':'BLOFF','name':'Service'}]});self.assertEqual(len(r['fields']),1);self.assertIsNone(r['fields'][0]['observed_before'])
    def test_private_evidence_bundle(self):
        from xc90.service_bundle import build_bundle,check_bundle
        t,f,e,log=self.setup();p=a.prepare(t,VIN,e,log,True);a.execute(p,t,a.CONFIRM)
        after=e.with_name('after.txt');after.write_text('Separate synthetic post-report');z=log.with_suffix('.zip')
        r=build_bundle(log,e,z,after);self.assertTrue(r['bundle']['post_report_present']);self.assertEqual(check_bundle(z)['sha256'],review_audit(log)['sha256'])
        e.write_text('Changed');with_path=z.with_name('bad.zip')
        with self.assertRaises(ValueError):build_bundle(log,e,with_path)
        self.assertFalse(with_path.exists())
