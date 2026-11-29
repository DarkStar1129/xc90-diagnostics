import json
import tempfile
import unittest
import zipfile
from pathlib import Path
import collector as c
from capture_archive import reconstruct,latest_rows

class SessionTests(unittest.TestCase):
    def test_skip_baseline_then_collect_changed_and_new(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); logs=p/'logs'; logs.mkdir(); intake=p/'intake';intake.mkdir(); out=p/'out';out.mkdir()
            old=logs/'MonProJLR_old.txt'; old.write_bytes(b'historical'); cumulative=logs/'XC90_2007_1.log';cumulative.write_bytes(b'old')
            inst=c.Collector(out/'s.zip',[('driver',logs),('intake',intake)],{},'cold',new_only=True,test_context={'engine':'off'})
            first=inst.capture('baseline');self.assertEqual(inst.total,0);self.assertEqual(len(first['files']),2)
            cumulative.write_bytes(b'old\nnew');new=logs/'MonProJLR_new.txt';new.write_bytes(b'new driver')
            (intake/'fault.xps').write_bytes(b'report');inst.test_context['engine']='idle'
            row=inst.capture('parameter',{'module':'ECM','name':'RPM','value':'800','unit':'rpm'});inst.finish()
            self.assertEqual(row['test_context']['engine'],'idle');self.assertEqual(row['annotation']['value'],'800')
            with zipfile.ZipFile(out/'s.zip') as z:
                rows=latest_rows(z); self.assertNotIn(str(old),rows);self.assertEqual(reconstruct(z,rows[str(cumulative)]),b'old\nnew');self.assertEqual(len(rows),3)
                self.assertEqual(json.loads(z.read('summary.json'))['baseline_excluded_files'],2)
    def test_export_filter(self):
        self.assertTrue(c.allowed(Path('XC90-20261127-233049.json'),'export-discovery'))
        self.assertFalse(c.allowed(Path('private.json'),'export-discovery'))
        self.assertTrue(c.allowed(Path('UEM-0004.xps'),'intake'))
        self.assertFalse(c.allowed(Path('UEM-0004.xps'),'export-discovery'))
