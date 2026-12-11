import tempfile,unittest
from pathlib import Path
from research_center import build_args,TASKS

class Center050(unittest.TestCase):
    def test_sql_permissions_and_local_only(self):
        cmd=build_args('VIDA SQL research',{});self.assertIn('--body-candidates',cmd);self.assertIn('--service-catalog',cmd);self.assertNotIn('--allow-bundled-script',cmd)
        self.assertIn('--allow-bundled-script',build_args('VIDA SQL research',{'backend':'powershell','bypass':True}));self.assertNotIn('--allow-bundled-script',build_args('VIDA SQL research',{'backend':'sqlcmd','bypass':True}))
        for v in ({'server':'remote\\VIDA'},{'ids':'1; DROP TABLE X'},{'backend':'unknown'}):
            with self.assertRaises(ValueError):build_args('VIDA SQL research',v)
    def test_files_as_single_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'file with spaces & punctuation.zip';p.touch();q=Path(d)/'two.zip';q.touch();a=build_args('Coverage review',{'archives':str(p)+'|'+str(q)});self.assertEqual(a[3:5],[str(p.resolve(strict=True)),str(q.resolve(strict=True))]);self.assertIn('--aggregate',a)
            with self.assertRaises(FileExistsError):build_args('Trace index',{'source':str(p),'output':str(q)})
            with self.assertRaises(ValueError):build_args('Coverage review',{'archives':''})
    def test_explicit_document_selection(self):
        self.assertEqual(build_args('Service documents',{'vcc':'VCC-123-1,VCC-456-2'}).count('--vcc'),2)
        with self.assertRaises(ValueError):build_args('Service documents',{'vcc':'bad'})
        with self.assertRaises(ValueError):build_args('Service documents',{})
    def test_capture_limits(self):
        self.assertIn('--include-history',build_args('Live capture',{'history':True}))
        for v in ({'interval':'1'},{'minutes':'181'}):
            with self.assertRaises(ValueError):build_args('Live capture',v)
    def test_all_modes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';p.touch();v={'source':str(p),'catalog':str(p),'folder':d,'external':str(p),'after':str(p),'archives':str(p),'vcc':'VCC-123-1','workshop':'379','before_id':'1','after_id':'2','output':str(Path(d)/'new.zip')}
            for mode in TASKS:
                cmd=build_args(mode,v);self.assertTrue(Path(cmd[2]).is_file());self.assertEqual(cmd[1],'-u')

    def test_catalog_intelligence_arguments(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'source.zip';p.touch();v={'source':str(p),'catalog':str(p),'sql_readout':'1'}
            cmd=build_args('SQL-backed diagnostic intelligence',v)
            self.assertEqual(cmd[cmd.index('--sql-readout')+1],'1')
            self.assertEqual(cmd[cmd.index('--catalog')+1],str(p.resolve(strict=True)))
            for update in ({'catalog':''},{'sql_readout':'1;2'},{'readout':'0'}):
                with self.assertRaises(ValueError):build_args('SQL-backed diagnostic intelligence',dict(v,**update))
