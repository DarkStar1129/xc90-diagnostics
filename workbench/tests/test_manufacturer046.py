import copy, json, tempfile, unittest
from pathlib import Path
from xc90.manufacturer_service import analyze_bytes
from xc90.trace_index import index_bytes,allowed_request

# Synthetic messages reproduce framing only; no raw vehicle capture fixtures.
def call(t,write,raw,proto='CAN_PS',channel=2,flags=None,sent=True):
    data=bytes.fromhex(raw);n=len(data);num={'CAN_PS':32772,'ISO15765':6}[proto]
    if write:
        return ('>> %.3fs PTWriteMsgs(%d, 0, 1, 1000)\n   Msg[0] %d:%s. %d bytes. TxF=%08X\n   \\__  %s\n%s\n'%(t,channel,num,proto,n,0x100 if flags is None else flags,data.hex(' '),'   Sent 1/1' if sent else '   Sent 0/1')).encode()
    return ('<< %.3fs PTReadMsgs(%d, 0, 1, 60)\n   Msg[0] %.3fs. %d:%s. Actual data %d of %d bytes. RxS=%08X\n   \\__  %s\n'%(t,channel,t,num,proto,n,n,0x100 if flags is None else flags,data.hex(' '))).encode()

def trace():
    return (call(1,True,'18DA10F114FFFFFF','ISO15765')+call(1.1,False,'18DAF1107F1478','ISO15765')+call(1.2,False,'18DAF11054','ISO15765')+
            call(2,True,'000FFFFECB2EAF1100000000')+call(2.1,False,'00800101CC2E7EAF23000000')+call(2.2,False,'00800101CB2EEF1100000000')+
            call(3,True,'000FFFFECB51B20100000000')+call(3.1,False,'00800009CB51F20100000000'))

import hashlib, zipfile, sqlite3
from xc90 import maintenance,external_service,vida_db,definition_engine,integrated
from xc90.transport_replay import checked_trace
from xc90.volvo_uds import validate_request
from xc90.knowledge import connect
from contextlib import closing
from test_vida_db030 import bundle


def capture(path,raw,partial=False):
    h=hashlib.sha256(raw).hexdigest();name='evidence/'+h+'/MonProJLR_synthetic.txt'
    with zipfile.ZipFile(path,'w') as z:
        z.writestr(name,raw);z.writestr('session.json','{}');z.writestr('summary.json','{}')
        z.writestr('checkpoints/0001.json',json.dumps({'files':[{'source':'MonProJLR_synthetic.txt','status':'captured','archive_parts':[name],'captured_bytes':len(raw),'sha256':h,'tail_only':partial}]}))

class Manufacturer046(unittest.TestCase):
    def test_passive_and_no_replay(self):
        r=analyze_bytes(trace());self.assertEqual(r['counts'],{'acknowledged':3});self.assertEqual([x['pending_count'] for x in r['events']],[1,1,0]);self.assertFalse(index_bytes(trace())['exchanges'])
        self.assertNotIn('14FFFFFF',json.dumps(r).upper());self.assertNotIn('B201',json.dumps(r).upper())
        for cid,req in ((0x18DA10F1,'14FFFFFF'),(0x000FFFFE,'CB51B20100000000'),(0x000FFFFE,'CB29AF1100000000'),(0x18DB33F1,'04')):
            self.assertFalse(allowed_request(cid,bytes.fromhex(req)))
            with self.assertRaises(ValueError):checked_trace({'format':'xc90-scoped-trace-1','exchanges':[{'request_id':'%08X'%cid,'request':req,'reads':[]}]})
        with self.assertRaises(ValueError):validate_request(0x10,bytes.fromhex('14FFFFFF'))
    def test_external_link_and_duplicate(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);z=p/'cap.zip';db=p/'r.sqlite3';capture(z,trace(),True)
            j=maintenance.save_job(db,{'title':'Oil change','status':'Completed','service_date':'2026-01-01','mileage':10000});orig=maintenance.jobs(db)
            with self.assertRaises(ValueError):external_service.link(db,j,z,'DIM SRI reset')
            r=external_service.link(db,j,z,'DIM SRI reset',confirmed=True);self.assertEqual(r['positive_observations'],1);self.assertTrue(r['capture']['partial_warning']);self.assertIsNone(r['sri_after']);self.assertEqual(maintenance.jobs(db),orig)
            self.assertEqual(external_service.history(db)[0]['job_id'],j)
            with self.assertRaises(sqlite3.IntegrityError):external_service.link(db,j,z,'DIM SRI reset',confirmed=True)
            j2=maintenance.save_job(db,{'title':'Planned','status':'Planned'});z2=p/'cap2.zip';capture(z2,trace()+b'\n')
            with self.assertRaises(ValueError):external_service.link(db,j2,z2,'DIM SRI reset',confirmed=True)
    def test_review_paths_no_db_mutation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);db=p/'missing.sqlite3';self.assertIn('No VIDA',vida_db.library(db));self.assertIn('0 matching',vida_db.search(db,'x'));self.assertIn('Import your',definition_engine.audit(db));self.assertEqual(integrated.preference(db),'Light');self.assertFalse(db.exists())
            z=p/'research.zip';bundle(z);vida_db.ingest(z,db);integrated.preference(db,'Dark');h=hashlib.sha256(db.read_bytes()).hexdigest()
            self.assertIn('IMPORT',vida_db.library(db));self.assertIn('Transmission temperature',vida_db.search(db,'temperature'));self.assertIn('OFFLINE',definition_engine.audit(db));self.assertEqual(integrated.preference(db),'Dark');self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(),h)
    def test_changed_external_report_blocks_existing_emissions_clear(self):
        from xc90 import active_service as a
        from test_active_service045 import VIN, ActiveService
        case=ActiveService();self.addCleanup(case.doCleanups);t,f,e,log=case.setup();prep=a.prepare(t,VIN,e,log,True);e.write_text('Changed')
        with self.assertRaises(ValueError):a.execute(prep,t,a.CONFIRM)
        self.assertEqual(case.count(f),0)
