import tempfile,unittest,zipfile,json,csv
from pathlib import Path
from archive_check import inspect
from vida_research import package
from collector import Collector
class ArchiveTests(unittest.TestCase):
    def test_sql_partial(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'status.csv').write_text('dataset,status,rows,error\nparameters,error,0,query failed\n');package(p,p/'r.zip',r'.\VIDA','',False)
            r=inspect(p/'r.zip');self.assertTrue(r['verified']);self.assertFalse(r['complete']);self.assertIn('parameters: error',r['notes'][0])
    def test_sql_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'r.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('status.csv','dataset,status,rows,error\n');z.writestr('manifest.json',json.dumps({'format':'xc90-vida-research-1','files':{'status.csv':'bad'}}))
            with self.assertRaises(ValueError):inspect(p)
    def test_capture_missing_exports(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);logs=p/'logs';logs.mkdir();out=p/'out';out.mkdir();(logs/'MonProJLR_test.txt').write_text('trace');c=Collector(out/'capture.zip',[('driver',logs)],{},'cold',test_context={'application':'Workbench'});c.capture('baseline');c.finish();r=inspect(out/'capture.zip');self.assertTrue(r['verified']);self.assertIn('Missing Workbench .json export; attach separately',r['errors'])
