import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from xc90.acceptance_summary import classify_request, summarize

def row(**overrides):
    result = dict(expected_responders=['a'], matching_responders=['a'], write_result=0,
                  write_count=1, phase='complete', read_status_counts={'0x09': 1}, elapsed_ms=100)
    result.update(overrides)
    return result


class TransportTests(unittest.TestCase):
    def test_timeout_with_response(self):
        self.assertEqual(classify_request(row()), 'all_responders_observed')
    def test_partial(self):
        self.assertEqual(classify_request(row(expected_responders=['a','b'])), 'partial_response')
    def test_no_match(self):
        self.assertEqual(classify_request(row(matching_responders=['b'])), 'no_matching_response')
    def test_write_failure(self):
        self.assertEqual(classify_request(row(write_result=7)), 'write_error')
    def test_no_expected(self):
        self.assertEqual(classify_request(row(expected_responders=[])), 'indeterminate')
    def test_incomplete_phase(self):
        self.assertEqual(classify_request(row(phase='reading')), 'indeterminate')
    def test_missing_write(self):
        self.assertEqual(classify_request(row(write_result=None)), 'indeterminate')
    def test_invalid_count(self):
        self.assertEqual(classify_request(row(write_count=0)), 'indeterminate')
    def test_summary_scope(self):
        report = summarize({'application':'XC90 Workbench','source':'hardware',
            'transport_diagnostics':{'requests':[row()], 'dropped_older_requests':2},
            'adapter_voltage_samples':[{'source':'hardware','unit':'V','status':'sampled','value':11.7},
                                       {'source':'replay','unit':'V','status':'sampled','value':4}]})
        self.assertFalse(report['complete_record_window'])
        self.assertFalse(report['hardware_validation_granted'])
        self.assertFalse(report['write_authorization_assessed'])
        self.assertEqual(report['complete_with_timeout_status'], 1)
        self.assertEqual(report['voltage']['minimum_v'], 11.7)




class IntegratedTests(unittest.TestCase):
    def test_cli_and_review(self):
        import subprocess,sys
        from xc90.review import render_review
        obj={'application':'XC90 Workbench','source':'hardware','version':'0.1.52','vins':{'x':'PRIVATE-SYNTHETIC'},'transport_diagnostics':{'requests':[row()], 'dropped_older_requests':0}}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'report.json';raw=json.dumps(obj);path.write_text(raw)
            command=[sys.executable,str(Path(__file__).resolve().parents[1]/'main.py'),'--acceptance-summary',str(path)]
            result=subprocess.run(command,capture_output=True,text=True,check=True)
            self.assertNotIn('PRIVATE-SYNTHETIC',result.stdout)
            self.assertEqual(json.loads(result.stdout)['complete_with_timeout_status'],1)
            self.assertEqual(path.read_text(),raw)
            self.assertNotEqual(subprocess.run(command+['--list-drivers'],capture_output=True).returncode,0)
        self.assertIn('Completed requests with timeout status: 1',render_review(obj))
    def test_legacy_missing_requests(self):
        r=summarize({'application':'XC90 Workbench','source':'simulation'})
        self.assertEqual(r['request_count'],0);self.assertFalse(r['complete_record_window'])
    def test_boolean_write_count_rejected(self):
        self.assertEqual(classify_request(row(write_count=True)),'indeterminate')
    def test_malformed_status_does_not_inflate(self):
        r=summarize({'application':'XC90 Workbench','transport_diagnostics':{'requests':[row(read_status_counts={'0x09':'bad'})]}})
        self.assertEqual(r['complete_with_timeout_status'],0)
