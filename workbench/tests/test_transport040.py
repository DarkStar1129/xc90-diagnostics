import unittest,tempfile,json
from pathlib import Path
from xc90.transport_health import analyze
from xc90.unified_session import recording_info
class Transport040(unittest.TestCase):
    def test_partial_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.json';p.write_text(json.dumps({'application':'XC90 Workbench','source':'hardware','transport_diagnostics':{'requests':[{'matching_responders':['A'],'expected_responders':['A'],'read_status_counts':{'0x09':1},'elapsed_ms':110},{'elapsed_ms':200}]}}))
            r=analyze(p);self.assertEqual(r['reply_and_timeout_status'],1);self.assertEqual(r['without_matching_reply'],1);self.assertEqual(r['elapsed']['median_ms'],155)
    def test_recording_association(self):
        c={'started':'2026-01-01T00:00:00+00:00','ended':'2026-01-01T00:01:00+00:00'}
        d={'application':'XC90 Workbench','source':'hardware','started_utc':c['started'],'exported_utc':c['ended']}
        self.assertTrue(recording_info(json.dumps(d).encode(),c)['time_contained']);d['source']='simulation'
        with self.assertRaises(ValueError):recording_info(json.dumps(d).encode(),c)
