import copy
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from xc90.session import Session, Simulator
from xc90.j2534 import DriverError
from xc90.tcm_recording import settings, captures, latest_raw, render_comparison
from xc90.tcm_parameters import load_parameter_summary
from xc90.review import validate_report, render_review
from tk_test_support import application

OP='TCM parameter snapshot (raw)'
OIL='TCM oil candidate (raw)'

class Clock:
    def __init__(self): self.now=0
    def __call__(self): return self.now

class Stop:
    def __init__(self,clock):self.clock=clock;self.flag=False;self.waits=[]
    def is_set(self):return self.flag
    def set(self):self.flag=True
    def wait(self,seconds):self.waits.append(seconds);self.clock.now+=seconds;return self.flag

class RecorderTests(unittest.TestCase):
    def session(self):
        clock=Clock();s=Session(Simulator(),clock=clock);s.open();self.addCleanup(s.close)
        return s,clock,Stop(clock)

    def test_timed_scan_stops_on_deadline_and_never_bursts(self):
        s,clock,stop=self.session();s.transport.uds_request=Mock(wraps=s.transport.uds_request)
        r=s.record_tcm(OP,5,2,'Ignition II, engine off',stop)
        self.assertEqual(r['status'],'duration reached')
        self.assertEqual((len(r['captures']),r['attempt_count'],r['valid_raw_count']),(3,30,30))
        self.assertEqual(r['actual_duration_s'],5)
        self.assertEqual(stop.waits,[2,2,1])
        self.assertEqual([c['recording_elapsed_s'] for c in r['captures']],[0,2,4])
        self.assertEqual(s.report()['samples'],[])
        self.assertIsNone(s.active_tcm_recording)

    def test_slow_requests_add_to_pause_no_catchup(self):
        s,clock,stop=self.session();original=s.transport.uds_request
        def read(*a,**k):
            clock.now+=1;return original(*a,**k)
        s.transport.uds_request=read;r=s.record_tcm(OIL,7,2,'',stop)
        self.assertEqual([c['recording_elapsed_s'] for c in r['captures']],[0,3,6])
        self.assertEqual(r['actual_duration_s'],7)
        self.assertEqual(r['captures'][-1]['status'],'stopped; partial results')
        self.assertEqual(r['unknown_count'],1)

    def test_deadline_checked_between_parameters(self):
        s,clock,stop=self.session();original=s.transport.uds_request
        def read(*a,**k):
            clock.now+=2;return original(*a,**k)
        s.transport.uds_request=Mock(side_effect=read);r=s.record_tcm(OP,5,2,'',stop)
        self.assertEqual(s.transport.uds_request.call_count,3)
        self.assertEqual(r['actual_duration_s'],6)
        self.assertEqual((r['valid_raw_count'],r['unknown_count']),(2,1))

    def test_stop_before_start_and_during_request_preserves_reason(self):
        s,clock,stop=self.session();stop.set();s.transport.uds_request=Mock()
        r=s.record_tcm(OIL,5,2,'',stop);s.transport.uds_request.assert_not_called()
        self.assertEqual(r['status'],'stopped by user')
        stop.flag=False
        def read(*a,**k):stop.set();return {}
        s.transport.uds_request=Mock(side_effect=read);r=s.record_tcm(OP,5,2,'',stop)
        self.assertEqual(len(r['captures']),1);self.assertEqual(r['attempt_count'],1)
        self.assertEqual(r['status'],'stopped by user')

    def test_failure_retains_partial_capture_and_clears_active_state(self):
        s,clock,stop=self.session()
        s.transport.uds_request=Mock(side_effect=DriverError('unplug'))
        with self.assertRaises(DriverError):s.record_tcm(OP,5,2,'test',stop)
        r=s.report()['tcm_recordings'][-1]
        self.assertEqual(r['status'],'error; partial recording')
        self.assertEqual(r['unknown_count'],1)
        self.assertEqual(r['captures'][0]['responses'][0]['status'],'transport error; unknown')
        self.assertIsNone(s.active_tcm_recording)

    def test_invalid_settings_never_transmit(self):
        s,clock,stop=self.session();s.transport.uds_request=Mock()
        for operation,duration,pause,note in [('Identification',5,2,''),(OIL,0,2,''),(OIL,301,2,''),
                      (OIL,True,2,''),(OIL,5,1,''),(OIL,5,float('nan'),''),(OIL,5,2,'a'*241)]:
            with self.assertRaises(ValueError):s.record_tcm(operation,duration,pause,note,stop)
        s.transport.uds_request.assert_not_called()

    def test_complete_run_survives_recent_operation_rollover(self):
        s,clock,stop=self.session();r=s.record_tcm(OIL,65,2,'',stop)
        self.assertEqual(len(r['captures']),33);self.assertEqual(len(s.volvo_results),30)
        report=json.loads(json.dumps(s.report()))
        self.assertEqual(len(captures(report)),33)
        self.assertEqual([o['operation_sequence'] for o in captures(report)],list(range(1,34)))
        self.assertIn('TIMED TCM RAW RECORDINGS',render_review(report))

    def test_old_runs_dropped_counted_and_summary_deduplicated(self):
        s,clock,stop=self.session()
        for _ in range(6):s.record_tcm(OIL,5,2,'',stop)
        report=s.report();self.assertEqual(len(report['tcm_recordings']),5)
        self.assertEqual(report['dropped_older_tcm_recordings'],1)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'r.json';p.write_text(json.dumps(report));out=load_parameter_summary([p])
            self.assertEqual(out.count('DID D904: 3 attempts'),5)
            self.assertNotIn('CAPTURE:',out)
            self.assertIn('SIMULATED',out)

    def test_bad_import_shapes_rejected(self):
        for run in ({'captures':['bad']},{'captures':[{'responses':'bad'}]}):
            with self.assertRaises(ValueError):validate_report(dict(application='XC90 Workbench',tcm_recordings=[run]))


def report(value='0029',status='raw reply captured'):
    return dict(application='XC90 Workbench',source='hardware',vins={},volvo_diagnostics=[dict(
        module='TCM',target='18',source='hardware',operation=OIL,status='read complete',capture_note='test',time_utc='clock may be wrong',
        responses=[dict(request='22 d9 04',status=status,response='62D904'+value)])])

class ComparisonTests(unittest.TestCase):
    def test_changed_raw_bytes_not_numeric_temperature_delta(self):
        out=render_comparison(report('0019'),report('0029'))
        self.assertIn('A 00 19 | B 00 29 | CHANGED',out)
        self.assertIn('VIN missing',out);self.assertIn('identity verification incomplete',out)

    def test_latest_failure_does_not_fall_back_to_older_success(self):
        b=report();op=copy.deepcopy(b['volvo_diagnostics'][0]);op['responses'][0]['status']='no response; unknown'
        op['responses'][0]['response']=None;b['volvo_diagnostics'].append(op)
        self.assertIsNone(latest_raw(b)['D904']['bytes'])
        self.assertIn('UNKNOWN / NOT COMPARABLE',render_comparison(report(),b))

    def test_stopped_capture_before_any_request_supersedes_prior_data(self):
        b=report();op=copy.deepcopy(b['volvo_diagnostics'][0]);op['responses']=[];op['status']='stopped; partial results'
        b['volvo_diagnostics'].append(op)
        self.assertIsNone(latest_raw(b)['D904']['bytes'])

    def test_mixed_sources_vins_and_tcm_software_rejected(self):
        a,b=report(),report();b['source']='simulation'
        with self.assertRaises(ValueError):render_comparison(a,b)
        b=report();a['vins']={'ECM':'A'};b['vins']={'ECM':'B'}
        with self.assertRaises(ValueError):render_comparison(a,b)
        a,b=report(),report()
        for r,val in ((a,'softwareA'),(b,'softwareB')):
            r['volvo_diagnostics'].append(dict(module='TCM',target='18',operation='Identification',responses=[dict(did='F188',value=val,status='decoded')]))
        with self.assertRaises(ValueError):render_comparison(a,b)

    def test_sequence_order_survives_wrong_wall_clock_and_duplicate_ring(self):
        a=report('0019');first=a['volvo_diagnostics'][0];first['operation_sequence']=1
        last=copy.deepcopy(first);last['operation_sequence']=2;last['time_utc']='earlier wall clock';last['responses'][0]['response']='62D9040029'
        a['volvo_diagnostics']=[last];a['tcm_recordings']=[dict(captures=[first,last])]
        self.assertEqual(len(captures(a)),2);self.assertEqual(latest_raw(a)['D904']['bytes'],'00 29')

    def test_invalid_payload_not_trusted_despite_success_status(self):
        a=report();a['volvo_diagnostics'][0]['responses'][0]['response']='62D90429'
        self.assertIsNone(latest_raw(a)['D904']['bytes'])

    def test_duplicate_failed_response_does_not_preserve_old_bytes(self):
        a=report();r=copy.deepcopy(a['volvo_diagnostics'][0]['responses'][0]);r['status']='unknown'
        a['volvo_diagnostics'][0]['responses'].append(r)
        self.assertIsNone(latest_raw(a)['D904']['bytes'])

class ReminderTests(unittest.TestCase):
    def test_tcm_run_gets_persistent_unsaved_label_and_export_clears(self):
        Application = application()
        app=Application.__new__(Application);app.session=Mock(recording_count=0,tcm_recording_count=2)
        app.saved_recording_count=0;app.saved_tcm_recording_count=0;app.recording_save_status=Mock()
        app.update_recording_save_status();self.assertIn('TCM: 2 run(s) not yet exported',app.recording_save_status.set.call_args[0][0])
        app.saved_tcm_recording_count=2;app.update_recording_save_status()
        self.assertIn('TCM runs exported through #2',app.recording_save_status.set.call_args[0][0])

    def test_compare_dialog_preserves_both_source_paths(self):
        Application = application()
        app=Application.__new__(Application);app.busy=False;app.show_review=Mock()
        with patch('xc90.ui.filedialog.askopenfilename',side_effect=['a.json','b.json']),patch('xc90.ui.load_report',side_effect=[report(),report()]):
            app.tcm_compare_open()
        self.assertEqual(app.show_review.call_args[0][2],('a.json','b.json'))

if __name__=='__main__':unittest.main()
