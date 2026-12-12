import copy
import unittest
from unittest.mock import Mock, patch

from xc90.tcm_temperature import decode, reading, latest, graph_report, profile_status
from xc90.graphs import build_series
from xc90.review import render_review


def capture(value='003F', sequence=1, elapsed=0):
    return dict(module='TCM', target='18', source='hardware', operation='TCM oil candidate (raw)',
        operation_sequence=sequence, tcm_recording_id=1, recording_elapsed_s=elapsed,
        time_utc='2026-10-18T00:26:39+00:00', status='read complete', responses=[dict(
            request='22 D9 04', response='62 D9 04 '+value, status='raw reply captured', response_id='18DAF118')])


def report():
    op = capture()
    return dict(application='XC90 Workbench', source='hardware', volvo_diagnostics=[op],
        module_scans=[dict(modules=[dict(target='18', source='hardware', fields={
            'F110':'30774456 AB', 'F188':'31216194 AB'})])],
        tcm_recordings=[dict(id=1, capture_note='Engine off, ignition II', captures=[op])])


class TemperatureTests(unittest.TestCase):
    def test_three_vida_reference_points(self):
        for raw,c,f in [('001A',26,78.8),('0029',41,105.8),('003F',63,145.4)]:
            result=decode('62D904'+raw)
            self.assertEqual((result['celsius'],result['fahrenheit']), (c,f))
            self.assertEqual(result['status'],'VIDA-matched value')

    def test_bounds_are_not_signed_guesses(self):
        for value in ('FFFF','FFEC','00C9','7FFF','8000'):
            self.assertIsNone(decode('62D904'+value)['celsius'])
        for value in (0,25,64,200):
            r=decode('62D904%04X'%value)
            self.assertEqual(r['celsius'],value)
            self.assertIn('Provisional',r['status'])

    def test_malformed_and_wrong_header(self):
        for value in ('','62D9043F','62D904003F00','62D905003F','7F2231','nothex'):
            with self.assertRaises(ValueError): decode(value)

    def test_identity_required_and_conflicts_block(self):
        r=report(); self.assertIsNone(profile_status(r))
        r['module_scans']=[]
        self.assertIsNone(latest(r)['celsius'])
        r=report(); r['module_scans'][0]['modules'][0]['fields']['F188']='different'
        self.assertIn('differs',latest(r)['status'])

    def test_check_identity_survives_operation_retention(self):
        r=report();r['module_scans']=[]
        identity=dict(target='18',source='hardware',operation='Identification',responses=[
            dict(did='F110',status='decoded',value='30774456 AB'),
            dict(did='F188',status='decoded',value='31216194 AB')])
        r['diagnostic_checks']=[dict(steps=[dict(result=identity)])]
        self.assertEqual(latest(r)['celsius'],63)
        identity['responses'][1]['value']='different'
        self.assertIsNone(latest(r)['celsius'])

    def test_source_and_responder_mismatch(self):
        for field,value in [('source','simulation'),('response_id','18DAF110')]:
            r=report();op=r['volvo_diagnostics'][0]
            (op if field=='source' else op['responses'][0])[field]=value
            self.assertIsNone(latest(r)['celsius'])

    def test_latest_failed_or_interrupted_is_unknown(self):
        for status in ('no response; unknown','stopped; unknown','transport error; unknown'):
            r=report();op=capture(sequence=2);op['responses'][0]['status']=status
            r['volvo_diagnostics'].append(op)
            self.assertIsNone(latest(r)['celsius'])
        op['responses']=[]
        self.assertIsNone(latest(r)['celsius'])

    def test_projection_deduplicates_preserves_input_and_raw(self):
        r=report();before=copy.deepcopy(r);g=graph_report(r)
        self.assertEqual(r,before)
        self.assertEqual(len(g['samples']),2)
        c=build_series(g,('TCM 18','D904','°C'),1)
        f=build_series(g,('TCM 18','D904','°F'),1)
        self.assertEqual((c['count'],c['minimum'],f['minimum']),(1,63,145.4))
        self.assertEqual(c['points'][0]['raw_data_hex'],'00 3F')

    def test_failure_breaks_graph_line_and_clock_order_preserved(self):
        r=report(); a=capture(sequence=1,elapsed=0);b=capture(sequence=2,elapsed=2);c=capture(sequence=3,elapsed=4)
        b['responses'][0]['status']='no response; unknown'; c['time_utc']='2020-01-01T00:00:00+00:00'
        r['tcm_recordings'][0]['captures']=[a,b,c];r['volvo_diagnostics']=[c]
        s=build_series(graph_report(r),('TCM 18','D904','°C'),1)
        self.assertEqual((s['count'],s['gaps'],len(s['segments'])),(2,1,2))
        self.assertEqual([p['x'] for p in s['points']],[0,2,4])
        self.assertIn('monotonic',s['axis'])

    def test_older_single_shot_report(self):
        r=report();r.pop('tcm_recordings');r['volvo_diagnostics'][0].pop('tcm_recording_id')
        self.assertEqual(build_series(graph_report(r),('TCM 18','D904','°C'),None)['count'],1)

    def test_simulation_label_and_unknown_source(self):
        r=report();r['source']='simulation';r['volvo_diagnostics'][0]['source']='simulation'
        self.assertEqual(latest(r)['source'],'simulation')
        self.assertIn('SIMULATED DATA',render_review(r))
        r['source']='unknown';self.assertIsNone(latest(r)['celsius'])

    def test_review_has_temperature_and_limitations(self):
        text=render_review(report())
        self.assertIn('63 C / 145.4 F',text)
        self.assertIn('negative/special encodings are unknown',text)

    def test_retained_identity_survives_history_rollover(self):
        from xc90.session import Session, Simulator
        session=Session(Simulator());session.open();self.addCleanup(session.close)
        identity=session.read_volvo_uds(0x18,'Identification')
        for _ in range(31):
            session.read_volvo_uds(0x18,'TCM oil candidate (raw)')
        exported=session.report()
        self.assertNotIn(identity,exported['volvo_diagnostics'])
        self.assertEqual(exported['tcm_identity'],identity)

    def test_new_failed_identity_does_not_use_old_scan(self):
        r=report();r['tcm_identity']=dict(target='18',source='hardware',operation='Identification',
                                        status='stopped; partial results',responses=[])
        self.assertIsNone(latest(r)['celsius'])
        self.assertIn('incomplete',latest(r)['status'])

    def test_card_stale_disconnected_and_simulated(self):
        from tk_test_support import application
        Application = application()
        app=object.__new__(Application)
        app.temperature_sample=dict(celsius=63,fahrenheit=145.4,source='simulation',
                                    status='VIDA-matched value',raw_data_hex='00 3F',time_utc='test')
        app.temperature_value=Mock();app.temperature_detail=Mock();app.temperature_when=0;app.connected=True
        with patch('xc90.ui.time.monotonic',return_value=10): app.display_temperature()
        self.assertIn('SIMULATED',app.temperature_value.set.call_args[0][0])
        self.assertIn('Stale',app.temperature_detail.set.call_args[0][0])
        app.connected=False;app.display_temperature()
        self.assertIn('Disconnected',app.temperature_detail.set.call_args[0][0])


if __name__ == '__main__': unittest.main()
