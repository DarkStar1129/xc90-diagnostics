import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from archive_verify import verify_archive
from export_discovery import discover, CSV_HEADER

def sha(b): return hashlib.sha256(b).hexdigest()


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/'capture.zip'
    def build(self, *, corrupt=False, reverse=False, duplicate=False, extra=False, missing=False, unstable=False, gap=False):
        a,b = b'abc',b'def'
        pa,pb = [f'evidence/{sha(x)}/log.txt' for x in (a,b)]
        parts = [pb,pa] if reverse else [pa,pb]
        cp = {'sequence':1,'files':[{'status':'captured','storage':'append-chain','archive_path':None,
             'archive_parts':parts,'sha256':sha(a+b),'captured_bytes':6,'source_size':6,'offset':0,
             'tail_only':False,'changed_during_read':unstable}]}
        with ZipFile(self.path,'w') as z:
            z.writestr('session.json',json.dumps({'archive_format':2,'version':'0.6.4'}))
            z.writestr('environment.json','{}')
            z.writestr('summary.json',json.dumps({'checkpoints':1,'unique_payloads':2,'unique_bytes':6,
                         'capture_warnings':[], 'missing_workbench_exports':['.csv']}))
            z.writestr('checkpoints/0002.json' if gap else 'checkpoints/0001.json',json.dumps(cp))
            z.writestr(pa,b'bad' if corrupt else a)
            if not missing: z.writestr(pb,b)
            if duplicate:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore',UserWarning)
                    z.writestr(pa,a)
            if extra: z.writestr('../escape','x')
    def test_valid_chain(self):
        self.build(); r=verify_archive(self.path)
        self.assertEqual(r['integrity'],'pass'); self.assertEqual(r['missing_workbench_exports'],['.csv'])
        self.assertEqual(r['completeness'],'not established')
    def test_corrupt_payload(self):
        self.build(corrupt=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_wrong_chain_order(self):
        self.build(reverse=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_duplicate(self):
        self.build(duplicate=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_unsafe_member(self):
        self.build(extra=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_missing(self):
        self.build(missing=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_gap(self):
        self.build(gap=True)
        with self.assertRaises(ValueError): verify_archive(self.path)
    def test_unstable_not_silently_passed_as_complete(self):
        self.build(unstable=True)
        self.assertEqual(verify_archive(self.path)['partial_or_unstable_records'],1)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.directory=Path(self.tmp.name).resolve()
        self.now=datetime.now(timezone.utc)
    def put(self,name,contents):
        p=self.directory/name;p.write_text(contents,encoding='utf-8');return p
    def good(self):
        return self.put('XC90-20261208-195928.json',json.dumps({'application':'XC90 Workbench','source':'hardware','transport_diagnostics':{},'exported_utc':'2026-12-09T00:59:28Z'}))
    def run_discovery(self):
        return discover(self.directory,self.now-timedelta(seconds=60),ended=self.now+timedelta(seconds=60))
    def test_good_pair(self):
        j=self.good();c=self.put('XC90-20261208-195942.csv',','.join(CSV_HEADER)+'\n')
        self.assertEqual(set(self.run_discovery()[0]),{j,c})
    def test_wrong_json(self):
        self.put('XC90-20261208-195928.json','{}')
        self.assertEqual(self.run_discovery()[1],{'unrecognized_content':1})
    def test_wrong_csv(self):
        self.put('XC90-20261208-195928.csv','some,other,data\n')
        self.assertEqual(self.run_discovery()[1],{'unrecognized_content':1})
    def test_outside_window(self):
        p=self.good();old=self.now.timestamp()-1000;os.utime(p,(old,old))
        self.assertEqual(self.run_discovery()[1],{'outside_session':1})
    def test_no_recursion(self):
        d=self.directory/'nested';d.mkdir();self.good().rename(d/'XC90-20261208-195928.json')
        self.assertEqual(self.run_discovery()[0],[])
    def test_unrelated_filename(self):
        self.good().rename(self.directory/'private.json');self.assertEqual(self.run_discovery()[0],[])
    def test_symlink(self):
        p=self.good();target=p.rename(self.directory/'private.json')
        try: p.symlink_to(target)
        except (OSError,NotImplementedError): self.skipTest('symlinks unavailable')
        self.assertEqual(self.run_discovery()[1],{'not_regular':1})
    def test_naive_window(self):
        with self.assertRaises(ValueError): discover(self.directory,datetime.now())




class CaptureIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name).resolve();self.exports=self.base/'exports';self.exports.mkdir()
        self.out=self.base/'out';self.out.mkdir();self.archive=self.out/'capture.zip'
    def make(self, roots=None):
        from collector import Collector
        return Collector(self.archive, roots or [('workbench-exports',self.exports)],{},'synthetic',new_only=True,test_context={'application':'Workbench'})
    def write_json(self, name='XC90-20261208-195928.json', source='hardware'):
        p=self.exports/name;p.write_text(json.dumps({'application':'XC90 Workbench','source':source,'transport_diagnostics':{},'exported_utc':'2026-12-09T00:59:28Z'}));return p
    def write_csv(self):
        p=self.exports/'XC90-20261208-195942.csv';p.write_text(','.join(CSV_HEADER)+'\n');return p
    def test_capture_new_exports_and_verify(self):
        from archive_check import inspect
        c=self.make();c.capture('baseline');self.write_json();self.write_csv()
        r=c.capture('final');self.assertEqual(sum(x['status']=='captured' for x in r['files']),2)
        c.finish();report=verify_archive(self.archive);self.assertEqual(report['missing_workbench_exports'],[])
        self.assertTrue(any('Historical SHA-256' in x for x in inspect(self.archive)['notes']))
    def test_old_and_nested_files_not_captured(self):
        old=self.write_json();os.utime(old,(1,1));c=self.make();c.capture('baseline')
        sub=self.exports/'nested';sub.mkdir();(sub/'XC90-20261208-195942.csv').write_text(','.join(CSV_HEADER))
        self.assertEqual(c.capture('final')['files'],[]);c.finish()
        self.assertEqual(verify_archive(self.archive)['missing_workbench_exports'],['.json','.csv'])
    def test_outside_window_reported_and_retried(self):
        c=self.make();c.capture('baseline');p=self.write_json();os.utime(p,(1,1))
        r=c.capture('old');row=r['files'][0]
        self.assertEqual(row['status'],'skipped_outside_session_window')
        self.assertEqual(row['source_mtime_ns'],1000000000)
        self.assertEqual(row['source_size'],p.stat().st_size)
        self.assertFalse(row.get('archive_parts'));self.assertEqual(r['errors'],[])
        self.assertTrue(any('outside session window' in w for w in c.capture_warnings))
        self.write_json();self.assertEqual(c.capture('corrected')['files'][0]['status'],'captured')
        c.finish();self.assertEqual(verify_archive(self.archive)['missing_workbench_exports'],['.csv'])
    def test_future_export_reported(self):
        import time
        c=self.make();c.capture('baseline');p=self.write_json();future=time.time()+3600;os.utime(p,(future,future))
        self.assertEqual(c.capture('future')['files'][0]['status'],'skipped_outside_session_window')
        c.finish();self.assertEqual(verify_archive(self.archive)['missing_workbench_exports'],['.json','.csv'])
    def test_bad_content_retried(self):
        c=self.make();c.capture('baseline');p=self.write_json(source='simulation')
        self.assertEqual(c.capture('invalid')['files'][0]['status'],'skipped')
        self.write_json();self.assertEqual(c.capture('corrected')['files'][0]['status'],'captured')
        c.finish();self.assertEqual(verify_archive(self.archive)['missing_workbench_exports'],['.csv'])
    def test_invalid_csv_rows(self):
        c=self.make();c.capture('baseline');p=self.write_csv();p.write_text(','.join(CSV_HEADER)+'\nshort,row\n')
        self.assertEqual(c.capture('invalid')['files'][0]['status'],'skipped');c.finish()
        self.assertIn('.csv',verify_archive(self.archive)['missing_workbench_exports'])
    def test_GUI_passes_dedicated_folder(self):
        from research_center import build_args
        cmd=build_args('Live capture',{'exports':str(self.exports)})
        self.assertEqual(cmd[cmd.index('--workbench-exports')+1],str(self.exports))
    def test_duplicate_discovery_roots(self):
        c=self.make([('workbench-exports',self.exports),('workbench',self.exports)])
        c.capture('baseline');self.write_json();r=c.capture('final');self.assertEqual(len(r['files']),1);c.finish()
        self.assertEqual(verify_archive(self.archive)['payloads_verified'],1)
    def test_actual_vida_name_recognized(self):
        from archive_check import inspect
        c=self.make([('vida',self.exports)]);c.capture('baseline')
        (self.exports/'XC90 (-16)_2007_123456.log').write_text('Starting new logsession: 2026-12-08 19:53:43\n')
        c.capture('final');c.finish()
        self.assertNotIn('Missing vehicle-specific VIDA log',inspect(self.archive)['errors'])
    def test_historical_corruption_caught_by_existing_checker(self):
        from archive_check import inspect
        c=self.make([('vida',self.exports)]);c.capture('baseline');p=self.exports/'trace.log';p.write_bytes(b'abc');c.capture('first')
        p.write_bytes(b'changed');c.capture('second');c.finish()
        tampered=self.out/'tampered.zip'
        with ZipFile(self.archive) as src, ZipFile(tampered,'w') as dst:
            for name in src.namelist():
                data=src.read(name)
                if name.startswith('evidence/'+sha(b'abc')):data=b'bad'
                dst.writestr(name,data)
        with self.assertRaises(ValueError):inspect(tampered)

if __name__=='__main__': unittest.main()
