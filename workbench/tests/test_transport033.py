import copy,json,tempfile,unittest
from pathlib import Path
from xc90.transport_replay import PROFILES,SCENARIOS,load_profile,run_profile,ReplayTransport,checked_trace,import_bundle
from xc90.network_explorer import snapshots,module_rows,detail
from xc90.body_variants import candidates

class ReplayTests(unittest.TestCase):
    def test_actual_profiles(self):
        for profile,n in zip(PROFILES,(62,84,60)):
            r=run_profile(load_profile(profile));self.assertEqual(len(r),n);self.assertEqual(sum(bool(x['reply_count']) for x in r),n)
            self.assertTrue(any(x['diagnostic'].get('read_status_counts',{}).get('0x09') for x in r))
    def test_scenarios(self):
        t=load_profile('nov28_off');t['exchanges']=t['exchanges'][:1]
        for scenario in SCENARIOS:
            r=run_profile(t,scenario)[0];self.assertEqual(bool(r['reply_count']),scenario in ('recorded','negative','partial timeout'))
        self.assertIn('failed',run_profile(t,'driver error')[0]['result'])
    def test_lifecycle_and_missing_no_fallback(self):
        t=load_profile('nov28_off');t['exchanges']=t['exchanges'][:1];r=ReplayTransport(t);r.open()
        try:
            self.assertTrue(r.request(b'\x01\x00',timeout=.3));self.assertFalse(r.request(b'\x01\x00',timeout=.3))
            self.assertFalse(r.request(b'\x01\x05',timeout=.3))
            with self.assertRaises(ValueError):r.request(b'\x04')
        finally:r.close()
        self.assertFalse(r.fake.device);self.assertFalse(r.fake.channel);self.assertFalse(r.fake.filters)
    def test_import_scope(self):
        t=load_profile('nov28_off');t['exchanges']=t['exchanges'][:1];bad=copy.deepcopy(t);bad['exchanges'][0]['request']='0902'
        with self.assertRaises(ValueError):checked_trace(bad)
        bad=copy.deepcopy(t);b=next(b for b in bad['exchanges'][0]['reads'] if b['replies']);b['replies'][0]['payload']='4902014142'
        with self.assertRaises(ValueError):checked_trace(bad)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'fixture.json';p.write_text(json.dumps({'format':'xc90-trace-bundle-1','traces':[t]}));self.assertEqual(len(import_bundle(p)),1)
    def test_topology_partial(self):
        with tempfile.TemporaryDirectory() as d:
            rows=snapshots(Path(d)/'research.sqlite3');self.assertEqual(len(rows),4)
            for data in rows:
                modules={r['module']:r for r in module_rows(data)};self.assertEqual(len(modules),16);self.assertNotIn('online',str(modules['ECM']['state']).lower())
                if data.get('partial'):self.assertNotIn('No faults',detail(modules['AUD']))
            off=next(r for r in rows if 'Nov 28 off' in r['source']);m={x['module']:x for x in module_rows(off)};self.assertEqual(m['CCM']['state'],'Parameter replies observed');self.assertEqual(m['AUD']['state'],'Not established')
    def test_body_candidate_metadata_only(self):
        d={'variants':[{'variant_id':'3404','diagnum':'31346663 AA','ecu_name':'Climate control unit'}], 'body_configs':[{'variant_id':'3404','comm_address':'29'}]}
        r,_=candidates(d);self.assertEqual(r[0]['state'],'Catalog only');r,_=candidates(d,[('31346663 AA','3404')]);self.assertEqual(r[0]['state'],'Exact evidence candidate')
