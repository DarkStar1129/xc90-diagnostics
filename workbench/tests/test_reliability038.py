import json, tempfile, unittest
from pathlib import Path
from xc90 import reliability as r, maintenance as m
from xc90.event_analysis import load_profile

K=('adapter supply','V','adapter')
def recording(path,values,source='hardware'):
    path.write_text(json.dumps({'application':'XC90 Workbench','source':source,'adapter_voltage_samples':[dict(name=K[0],unit=K[1],value=v,time_utc='2026-11-28T12:00:%02d+00:00'%s) for s,v in values]}))

class Reliability038(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.db=self.root/'research.sqlite3';self.job=m.save_job(self.db,dict(title='Test repair',status='Planned'))
    def tearDown(self):self.temp.cleanup()
    def test_timeline_and_exact_comparison(self):
        a,b=self.root/'a.json',self.root/'b.json';recording(a,[(0,11),(10,12)]);recording(b,[(0,13),(1,14)])
        p,q=r.load_recording(a),r.load_recording(b);t=r.timeline(p,K);self.assertEqual(t['gaps'],[(0,10)]);self.assertEqual(t['stats']['mean'],11.5);self.assertEqual(r.compare(p,q)[0]['last_delta'],2);self.assertIsNone(r.compare(p,load_profile('nov28_off'))[0]['last_delta']);self.assertIsNone(r.timeline(p,('missing','V','adapter'))['stats'])
    def test_association_hash_and_simulated_rejection(self):
        a=self.root/'a.json';recording(a,[(0,11)]);r.associate(self.db,self.job,'Before',a);row=r.associations(self.db,self.job)[0];self.assertEqual(r.linked_profile(row)['source'],'hardware');recording(a,[(0,12)])
        with self.assertRaises(ValueError):r.linked_profile(row)
        recording(a,[(0,12)],'simulation')
        with self.assertRaises(ValueError):r.associate(self.db,self.job,'After',a)
    def test_parts_create_edit(self):
        p=dict(part_number='EXAMPLE',description='Test part',brand='Test',quantity=0,cost='1.25',job_id=self.job);i=r.save_part(self.db,p);self.assertEqual(r.parts(self.db)[0]['quantity'],0);self.assertEqual(r.parts(self.db)[0]['cost_cents'],125);r.save_part(self.db,dict(p,quantity=2),i);self.assertEqual(r.parts(self.db)[0]['quantity'],2)
        with self.assertRaises(ValueError):r.save_part(self.db,dict(p,quantity=-1))
        with self.assertRaises(ValueError):r.save_part(self.db,dict(p,job_id=9999))
    def test_backup_ledger(self):
        p=self.root/'backup.sqlite3';r.backup(self.db,p);row=r.backup_history(self.db)[0];self.assertEqual(r.verify_backup(row)['integrity'],'ok');self.assertEqual(m.jobs(p)[0]['id'],self.job)
        with p.open('ab') as f:f.write(b'changed')
        with self.assertRaises(ValueError):r.verify_backup(row)
    def test_gauge(self):
        self.assertEqual(r.gauge_fraction(12,10,14),.5);self.assertEqual(r.gauge_fraction(5,10,14),0);self.assertEqual(r.gauge_fraction(15,10,14),1)
        with self.assertRaises(ValueError):r.gauge_fraction(12,14,10)
    def test_isolated_worker(self):
        report=r.isolated_replay('nov28_off');self.assertEqual(report['exchanges'],84);self.assertFalse(report['mismatches']);self.assertEqual(r.isolated_replay('nov28_off','timeout')['matching_replies'],0)
        with self.assertRaises(ValueError):r.isolated_replay('invalid')
