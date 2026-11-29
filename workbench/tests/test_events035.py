import tempfile,unittest,json
from pathlib import Path
from xc90.event_analysis import Rule,scan,load_profile,load_export,save_preset,presets,export_events,series
from xc90.investigation import records,report
from xc90.service_catalog import search
from xc90.vida_db import REQUIRED

K=('adapter supply','V','adapter')
def rows(items):return [dict(t=t,time_utc='test',name=K[0],unit=K[1],address=K[2],value=v) for t,v in items]
class Event035(unittest.TestCase):
    def test_dwell_clear_and_windows(self):
        q=Rule(K,'below',12,12.2,2,5,2,2);e=scan(rows([(0,13),(1,11),(2,11),(3,11),(4,12.1),(5,12.3),(6,11),(7,11),(8,11),(9,11)]),q);self.assertEqual([x['trigger'] for x in e],[3,8]);self.assertEqual([r['t'] for r in e[0]['samples']],[1,2,3,4,5]);self.assertFalse(e[0]['post_truncated']);self.assertTrue(e[1]['post_truncated'])
    def test_gap_and_manual(self):
        q=Rule(K,'below',12,12.2,3,2,5,5);r=rows([(0,11),(10,11),(11,11),(12,11)]);self.assertEqual(scan(r,q),[]);e=scan(r,q,9);self.assertEqual(e[0]['kind'],'manual');self.assertEqual(e[0]['trigger'],10);self.assertTrue(e[0]['post_truncated'])
    def test_unit_responder_and_threshold_validation(self):
        q=Rule(K,'below',12,12.2);r=rows([(0,11)]);r[0]['address']='different';self.assertFalse(scan(r,q));
        for x in [(12,11),(float('nan'),13)]:
            with self.assertRaises(ValueError):Rule(K,'below',*x)
    def test_real_profiles_and_preset(self):
        p=load_profile('nov28_off');self.assertTrue(p['samples']);self.assertIn(K,series(p['samples']));q=Rule(K,'below',12,12.2,2,5,30,60);e=scan(p['samples'],q);self.assertTrue(e)
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'test.sqlite3';save_preset(db,'My preset',['Engine speed']);self.assertEqual(presets(db)['My preset'],['Engine speed']);out=Path(td)/'events.json';export_events(out,p,q,e);self.assertEqual(json.loads(out.read_text())['format'],'xc90-offline-events-1');self.assertRaises(FileExistsError,export_events,out,p,q,e)
    def test_saved_report_responders(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'report.json';p.write_text(json.dumps(dict(application='XC90 Workbench',vins={'x':'SECRET'},samples=[dict(pid='0C',name='Engine speed',unit='rpm',address='18DAF110',value=1,time_utc='2026-11-28T12:00:00+00:00'),dict(pid='0C',name='Engine speed',unit='rpm',address='18DAF118',value=2,time_utc='2026-11-28T12:00:00+00:00')])));r=load_export(p);self.assertEqual(len(series(r['samples'])),2);self.assertNotIn('SECRET',json.dumps(r))
    def test_new_datasets_and_catalog(self):
        from test_investigation034 import fixture
        d=fixture();d['fault_counters']=[dict(fault_id='1',readout_id='2',counter_name='FC1',value='7'),dict(fault_id='1',readout_id='4',counter_name='FC1',value='99')];r=records(d);self.assertEqual(len(r[0]['fault_counters']),1);self.assertIn('counter_name=FC1',report('a',{},r,r[0]));self.assertIn('document_catalog',REQUIRED);self.assertEqual(len(search({'document_catalog':[{'title':'Transmission oil','vcc_number':'VCC-1','path':'x'}]},'oil transmission')),1)
