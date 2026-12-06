import tempfile,unittest,threading,hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xc90 import active_service as a,maintenance,reliability,service_operations,external_service,service_validation_ui,investigation
from xc90.j2534 import J2534
from xc90.transport_replay import ReplayTransport, checked_trace
from xc90.trace_index import allowed_request
from test_active_service045 import ServiceDLL,Clock,VIN
class Hardening(unittest.TestCase):
    def test_impostor_and_replay_denied(self):
        t=SimpleNamespace(source='hardware',can_bits=29,baud=500000,channel=1,request_id=0x18DB33F1,filter_pairs=[(a.RESPONSE,0x18DA10F1)],service_capabilities={'generic_emissions_clear'})
        for obj in [t,ReplayTransport({'format':'xc90-scoped-trace-1','exchanges':[]})]:
            self.assertFalse(a.available(obj))
            with self.assertRaises(ValueError):a.guard(obj)
    def test_cancel_at_transmit_boundary(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);e=p/'e.txt';e.write_text('Synthetic');f=ServiceDLL();from xc90.service_interlock import initialize;registry=p/'interlock.sqlite3';initialize(registry,reviewed=True);t=J2534('fake',dll=f,clock=Clock(),service_registry=registry);t.open();self.addCleanup(t.close);prep=a.prepare(t,VIN,e,p/'audit.jsonl',True);stop=threading.Event();original=t._exchange
            def exchange(payload,*args,**kwargs):
                if payload==b'\x04':stop.set()
                return original(payload,*args,**kwargs)
            with patch.object(t,'_exchange',side_effect=exchange):result=a.execute(prep,t,a.CONFIRM,stop)
            self.assertTrue(result['not_sent']);self.assertFalse(any(x[4:]==b'\x04' for x in f.sent));self.assertIn('Not sent',result['status'])
    def test_no_schema_on_review(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.sqlite3';readers=[maintenance.jobs,lambda p:maintenance.links(p,1),maintenance.evidence_options,reliability.parts,lambda p:reliability.associations(p,1),reliability.backup_history,service_operations.history,external_service.history,service_validation_ui.linked,investigation.load_imports]
            for fn in readers:self.assertEqual(fn(p),[])
            self.assertFalse(p.exists());maintenance.save_job(p,{'title':'Test','status':'Planned'});h=hashlib.sha256(p.read_bytes()).hexdigest()
            for fn in readers:fn(p)
            self.assertEqual(h,hashlib.sha256(p.read_bytes()).hexdigest())
    def test_exact_service_frames_outside_replay(self):
        for cid,p in [(0x18DB33F1,b'\x04'),(0x18DA10F1,bytes.fromhex('14ffffff')),(0x000ffffe,bytes.fromhex('cb51b20100000000')),(0x000ffffe,bytes.fromhex('cb2eaf1100000000'))]:
            self.assertFalse(allowed_request(cid,p));self.assertRaises(ValueError,checked_trace,{'format':'xc90-scoped-trace-1','exchanges':[{'request_id':format(cid,'X'),'request':p.hex(),'reads':[]}]})
