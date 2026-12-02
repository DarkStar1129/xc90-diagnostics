import tempfile, unittest, json
from pathlib import Path
from xc90 import maintenance,service_operations as s
from xc90.service_evidence import compare_recordings, procedure_candidates

class ServiceOperations044(unittest.TestCase):
    def test_simulation_requires_confirmation_and_is_not_live(self):
        with self.assertRaises(ValueError):s.simulate('Engine DTC clear')
        r=s.simulate('Engine DTC clear',True);self.assertEqual(r['after']['permanent'],['P0300']);self.assertEqual(r['mode'],'SIMULATION ONLY')
        self.assertEqual(s.simulate('Service reminder reset',True)['after']['elapsed_days'],0)
        with self.assertRaises(ValueError):s.simulate('Volvo module DTC clear',True)
    def test_external_sri_maintenance_transaction(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.sqlite3';job=maintenance.save_job(p,dict(title='Oil change',system='Engine',status='Completed',service_date='2026-11-29',mileage=126000))
            orig=maintenance.jobs(p)[0]
            args=(p,job,'Service reminder reset','Instrument cluster','Due','Not displayed','User observation')
            with self.assertRaises(ValueError):s.record_external(*args)
            with self.assertRaises(ValueError):s.record_external(*args,True,next_due_miles='125000')
            self.assertEqual(s.history(p),[])
            i=s.record_external(*args,True,next_due_date='2027-05-29',next_due_miles='131000');r=s.history(p)[0];self.assertEqual(r['id'],i);self.assertEqual(r['mode'],'External / user reported');self.assertEqual(len(maintenance.jobs(p)),2)
            self.assertEqual(maintenance.jobs(p)[1],orig);self.assertEqual(maintenance.jobs(p)[0]['due_mileage'],131000)
            with self.assertRaises(ValueError):s.record_external(*args,True,next_due_miles='132000')
            self.assertEqual(len(s.history(p)),1)
    def test_incomplete_job_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.sqlite3';job=maintenance.save_job(p,dict(title='Oil',status='Planned'))
            with self.assertRaises(ValueError):s.record_external(p,job,'Service reminder reset','VIDA','Due','Gone','',True)
            self.assertEqual(len(maintenance.jobs(p)),1)
    def test_recording_comparison(self):
        with tempfile.TemporaryDirectory() as d:
            a,b=[Path(d)/x for x in ('a.json','b.json')]
            def make(p,day,codes,source='hardware',vin='YV4TEST0000000100'):
                t='2026-11-%02dT12:00:00+00:00'%day
                p.write_text(json.dumps(dict(application='XC90 Workbench',source=source,started_utc=t,exported_utc=t,vins={'ECM':vin},codes={'18DAF110/stored':dict(address='18DAF110',kind='stored',codes=codes,status='response received',time_utc=t)})))
            make(a,27,['P0300']);make(b,28,[]);r=compare_recordings(a,b);self.assertEqual(r['comparisons'][0]['not_observed_after'],['P0300']);self.assertNotIn('YV1CZ',json.dumps(r))
            make(b,28,[],source='simulation')
            with self.assertRaises(ValueError):compare_recordings(a,b)
            make(b,28,[],vin='YV4TEST0000000101')
            with self.assertRaises(ValueError):compare_recordings(a,b)
            with self.assertRaises(ValueError):compare_recordings(a,a)
