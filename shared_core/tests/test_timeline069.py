import copy
import unittest
try:
    from xc90 import catalog_intelligence as c, transmission_timeline as t
except ImportError:
    import catalog_intelligence as c
    import transmission_timeline as t
from test_catalog_intelligence067 import identity, capture, report
from test_transmission_freeze068 import definitions, snapshot


def run_fixture(*ops):
    captures=[dict(o,tcm_recording_id=1,recording_elapsed_s=i*2) for i,o in enumerate(ops)]
    r=report(identity(),*captures)
    r['tcm_recordings']=[dict(id=1,source='hardware',operation=ops[0]['operation'],captures=copy.deepcopy(captures),actual_duration_s=10)]
    return r


def review(r,associated=True): return t.retained_timeline(definitions(),r,associated,c)


def semantic(msg,thread='001'):
    return f'12:00:00,000 [DiagConnection  ][{thread}][VehCom]  {msg}'


def inventory(*lines): return t.vida_inventory('\n'.join(['Starting new logsession: test',*lines]),1)['parameters']


class TimelineTests(unittest.TestCase):
    def test_dedup_and_values(self):
        r=review(run_fixture(capture(2),capture(3,'62D9040032')))
        self.assertEqual(r['duplicate_copies'],2); self.assertEqual(r['runs'][0]['series_summary']['D904'],dict(count=2,minimum=49,maximum=50));self.assertEqual(r['snapshots'],[])
    def test_ring_only_retained(self):
        r=run_fixture(capture(2),capture(3));r['volvo_diagnostics']=r['volvo_diagnostics'][:1];self.assertEqual(review(r)['runs'][0]['series_summary']['D904']['count'],2)
    def test_conflicting_copies(self):
        r=run_fixture(capture());r['tcm_recordings'][0]['captures'][0]['status']='failed';self.assertIn('withheld',review(r)['state'])
    def test_duplicate_recent(self):
        r=run_fixture(capture());r['volvo_diagnostics'].append(r['volvo_diagnostics'][-1]);self.assertIn('withheld',review(r)['state'])
    def test_identity_missing_or_late(self):
        r=run_fixture(capture());r['volvo_diagnostics'][0]=identity(3);self.assertEqual(review(r)['runs'][0]['series_summary']['D904']['count'],0)
    def test_gate(self): self.assertEqual(review(run_fixture(capture()),False)['runs'],[])
    def test_non_monotonic_run(self):
        r=run_fixture(capture(2),capture(3));r['tcm_recordings'][0]['captures'].reverse();self.assertIn('withheld',review(r)['state'])
    def test_missing_and_invalid_gaps(self):
        r=review(run_fixture(capture(2),capture(3,'62D90400'),capture(4,'62D9040032')));self.assertEqual(t.series_segments(r['runs'][0],'D904'),[[(0,49)],[(4,50)]])
    def test_sequence_gap(self):
        r=review(run_fixture(capture(2),capture(4)));self.assertEqual(len(t.series_segments(r['runs'][0],'D904')),2)
    def test_zero_distinct_from_missing(self):
        r=review(run_fixture(snapshot(payload='0000')));self.assertEqual(r['runs'][0]['series_summary']['D905']['minimum'],0);self.assertIsNone(r['runs'][0]['series_summary']['D906']['minimum'])
    def test_unknown_ratio_sentinel(self):
        r=review(run_fixture(snapshot(did='DA00',payload='FFFF')));self.assertEqual(r['runs'][0]['series_summary']['DA00']['count'],0)
    def test_orphan_not_plotted(self):
        r=run_fixture(capture());r['tcm_recordings']=[];a=review(r);self.assertFalse(a['runs']);self.assertTrue(a['snapshots'][0]['orphan_recording_copy'])
    def test_invalid_elapsed(self):
        r=run_fixture(capture());r['tcm_recordings'][0]['captures'][0]['recording_elapsed_s']=float('nan');self.assertIn('withheld',review(r)['state'])
    def test_raw_vida_shape(self):
        r=inventory(semantic("VehComm request: Ecu '18', Message '22DA07'"),semantic("VehComm response: '62DA070000000008000200FFA5FF650200FFCA'"));self.assertEqual(r['DA07']['positive_lengths'],{'16':1})
    def test_thread_pending_and_negative(self):
        r=inventory(semantic("VehComm request: Ecu '18', Message '22D905'"),semantic("VehComm request: Ecu '18', Message '22D906'",'002'),semantic("VehComm response: '7F2278'"),semantic("VehComm response: '7F2231'",'002'),semantic("VehComm response: '62D9050000'"));self.assertEqual(r['D905']['positive_lengths'],{'2':1});self.assertEqual(r['D906']['negative'],1)
    def test_superseded_and_session_boundary(self):
        r=inventory(semantic("VehComm request: Ecu '18', Message '22D905'"),semantic("VehComm request: Ecu '10', Message '22D905'"),semantic("VehComm response: '62D9050000'"),semantic("VehComm request: Ecu '18', Message '22D906'"),'Starting new logsession: next',semantic("VehComm response: '62D9060000'"));self.assertEqual(r['D905']['missing'],1);self.assertEqual(r['D906']['missing'],1)

if __name__=='__main__': unittest.main()
