import json,unittest,tempfile
from pathlib import Path
from xc90.integrated import can_inventory,module_matches,preference,export_profile,PROFILE

class Integrated039(unittest.TestCase):
    def test_module_filter(self):
        rows=[{'modules':['ECM']},{'modules':['TCM','ECM']},{'modules':[]},{'modules':['CCM']}]
        self.assertEqual(module_matches(rows,'ECM'),rows[:2]);self.assertEqual(module_matches(rows,'CCM'),rows[3:]);
        with self.assertRaises(ValueError):module_matches(rows,'invalid')
    def test_profile(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profile.json';export_profile(p);self.assertEqual(json.loads(p.read_text()),PROFILE);self.assertEqual(len(PROFILE['modules']),18)
            with self.assertRaises(FileExistsError):export_profile(p)
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'research.sqlite3';self.assertEqual(preference(p),'Light');preference(p,'Dark');self.assertEqual(preference(p),'Dark')
            with self.assertRaises(ValueError):preference(p,'invalid')
    def test_can(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'candump.log';p.write_text('(1.000000) vcan0 123#0102\n(1.100000) vcan0 18DA10F1#AB\n(0.9) vcan0 123#00\n(2.0) vcan0 800#00\n(2.1) vcan0 123##100\n(2.2) vcan0 123#A\n')
            r=can_inventory(p);self.assertEqual(r['records'],6);self.assertEqual(r['rejected'],3);self.assertEqual(r['clock_reversals'],1);self.assertEqual(r['identifiers'][0]['frames'],2);self.assertEqual(r['identifiers'][0]['bytes'],3);self.assertNotIn('payload',r['identifiers'][0])
