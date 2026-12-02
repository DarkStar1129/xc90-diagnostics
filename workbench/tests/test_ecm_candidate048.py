import ctypes as C,json,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from xc90 import ecm_service_candidate as e, active_service as a,volvo_uds
from xc90.j2534 import J2534,Message,make_message
from xc90.trace_index import allowed_request
from test_active_service045 import ServiceDLL,Clock,VIN,set_u32

FRAME=bytes.fromhex('14ffffff')
class ECMDLL(ServiceDLL):
    def __init__(self,scenario='good'):
        super().__init__();self.case=scenario;self.software='31342618 AA';self.clear=False;self.speed=0;self.after_failure=False
    def WriteMsgs(self,ch,ptr,count,timeout):
        m=C.cast(ptr,C.POINTER(Message)).contents;data=bytes(m.Data[:m.DataSize]);p=data[4:];cid=int.from_bytes(data[:4],'big')
        if p==b'\x01\x0d':
            self.sent.append(data);replies=[b'\x41\x0d'+bytes((self.speed,))]
        elif p==b'\x22\xf1\x88':
            assert cid==0x18DA10F1;self.sent.append(data);replies=[b'\x62\xf1\x88'+self.software.encode().ljust(24,b'\0')]
        elif p in e.MASKS:
            assert cid==0x18DA10F1;self.sent.append(data);replies=[b'\x59\x02\xfe'+(b'' if self.clear else bytes.fromhex('c120876c'))] if not self.after_failure else []
        elif p==FRAME:
            assert cid==0x18DA10F1 and m.TxFlags==0x140;self.sent.append(data)
            if self.case=='native':return 7
            if self.case=='interrupt':raise KeyboardInterrupt()
            self.clear=self.case not in ('remain','negative','wrong')
            replies={'good':[b'\x54'],'remain':[b'\x54'],'pending':[b'\x7f\x14\x78',b'\x54'],'overflow':[b'\x7f\x14\x78']*8+[b'\x54'],'negative':[b'\x7f\x14\x22'],'silent':[],'wrong':[b'\x54'],'conflict':[b'\x54',b'\x7f\x14\x22'],'postfail':[b'\x54']}[self.case]
            if self.case=='postfail':self.after_failure=True
        else:return super().WriteMsgs(ch,ptr,count,timeout)
        self.queued=[]
        for b in replies:
            msg=make_message(0x18DAF118 if p==FRAME and self.case=='wrong' else a.RESPONSE,b,can_bits=29);msg.RxStatus=0x100;self.queued.append(msg)
        set_u32(count,1);return 0

class Candidate(unittest.TestCase):
    def setup(self,case='good'):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);p=Path(td.name);ext=p/'before.txt';ext.write_text('Synthetic prior fault report');f=ECMDLL(case);t=J2534('fake',dll=f,clock=Clock());t.open();self.addCleanup(t.close);return t,f,ext,p/'audit.jsonl'
    def approve(self):
        # Explicitly test-only: no shipped configuration or UI can enable this gate.
        for obj,name,value in [(e,'RELEASE_APPROVED',True),(J2534,'service_capabilities',frozenset({'generic_emissions_clear',e.CAPABILITY}))]:
            p=patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
    def count(self,f):return sum(x[4:]==FRAME for x in f.sent)
    def test_shipped_gate_and_read_allowlists(self):
        t,f,p,l=self.setup();self.assertNotIn(e.CAPABILITY,t.service_capabilities)
        for fn in (lambda:e.prepare(t,VIN,p,l,True),lambda:t._clear_ecm_candidate_once(),lambda:volvo_uds.validate_request(0x10,FRAME)):
            with self.assertRaises(ValueError):fn()
        self.assertFalse(allowed_request(0x18DA10F1,FRAME));self.assertEqual(self.count(f),0)
    def test_capability_and_class_required(self):
        t,f,p,l=self.setup()
        with patch.object(e,'RELEASE_APPROVED',True):
            with self.assertRaises(ValueError):e.guard(t)
        self.approve()
        with self.assertRaises(ValueError):e.guard(SimpleNamespace(**t.__dict__,service_capabilities=t.service_capabilities))
    def test_ack_and_pending(self):
        self.approve()
        for scenario in ('good','pending','remain'):
            t,f,p,l=self.setup(scenario);prepared=e.prepare(t,VIN,p,l,True);self.assertEqual(self.count(f),0);r=e.execute(prepared,t,e.CONFIRM)
            self.assertEqual(self.count(f),1);self.assertTrue(r['ack']);self.assertEqual(r['pending_count'],int(scenario=='pending'));self.assertIn('remain' if scenario=='remain' else 'no faults observed',r['status'])
            self.assertEqual([json.loads(x)['event'] for x in l.read_text().splitlines()],['prepared','armed','sent','finished'])
            with self.assertRaises(ValueError):e.execute(prepared,t,e.CONFIRM)
            with self.assertRaises(ValueError):e.prepare(t,VIN,p,l.with_name('retry.jsonl'),True)
    def test_unverified_cases(self):
        self.approve()
        for scenario in ('overflow','negative','silent','wrong','native','conflict','postfail'):
            t,f,p,l=self.setup(scenario);r=e.execute(e.prepare(t,VIN,p,l,True),t,e.CONFIRM)
            self.assertEqual(self.count(f),1);self.assertNotIn('no faults observed',r['status']);self.assertIn('finished',l.read_text())
            if scenario=='overflow':self.assertEqual(r['pending_count'],8)
    def test_preconditions(self):
        self.approve()
        for name,value in [('volts',11800),('rpm',600),('speed',1),('software','other'),('diag','other'),('vin','TEST1234567890124'),('clear',True)]:
            t,f,p,l=self.setup();setattr(f,name,value)
            with self.assertRaises(ValueError):e.prepare(t,VIN,p,l,True)
            self.assertEqual(self.count(f),0);self.assertFalse(l.exists())
    def test_expired_changed_or_refused(self):
        self.approve()
        for mode in ('expiry','audit','external','confirm','state','epoch','stop'):
            t,f,p,l=self.setup();prep=e.prepare(t,VIN,p,l,True);confirm=e.CONFIRM;stop=threading.Event()
            if mode=='expiry':prep.when-=121
            if mode=='audit':l.write_text('changed')
            if mode=='external':p.write_text('changed')
            if mode=='confirm':confirm='wrong'
            if mode=='state':f.clear=True
            if mode=='epoch':t.connection_epoch+=1
            if mode=='stop':stop.set()
            with self.assertRaises(ValueError):e.execute(prep,t,confirm,stop)
            self.assertEqual(self.count(f),0)
    def test_stop_at_exchange(self):
        self.approve();t,f,p,l=self.setup();prep=e.prepare(t,VIN,p,l,True);stop=threading.Event();original=t._exchange
        def exchange(payload,*args,**kw):
            if payload==FRAME:stop.set()
            return original(payload,*args,**kw)
        with patch.object(t,'_exchange',side_effect=exchange):r=e.execute(prep,t,e.CONFIRM,stop)
        self.assertEqual(self.count(f),0);self.assertEqual(r['status'],'not sent')
    def test_interruption_preserves_armed(self):
        self.approve();t,f,p,l=self.setup('interrupt');prep=e.prepare(t,VIN,p,l,True)
        with self.assertRaises(KeyboardInterrupt):e.execute(prep,t,e.CONFIRM)
        self.assertEqual([json.loads(x)['event'] for x in l.read_text().splitlines()],['prepared','armed']);self.assertEqual(self.count(f),1)
