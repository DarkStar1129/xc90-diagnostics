import unittest,tempfile
from pathlib import Path
from capture_gui import context_lines,startup_lines,command,list_archives,verify_archive
import center_state as s
from research_center import build_args

class Center051(unittest.TestCase):
    def test_startup_order(self):
        v={'application':'Workbench','engine':'off','notes':'charger connected'}
        expected=['Workbench','off','unknown','unknown','unknown','charger connected']
        self.assertEqual(startup_lines([],v),['','']+expected)
        self.assertEqual(startup_lines(['--workbench','x'],v),['']+expected)
        self.assertEqual(startup_lines(['--driver-log','x'],v),['']+expected)
        self.assertEqual(startup_lines(['--driver-log','x','--workbench','y'],v),expected)
        with self.assertRaises(ValueError):context_lines({'notes':'test\nq'})
    def test_commands(self):
        self.assertEqual(command('stop'),'q');self.assertEqual(command('conditions','test','idle'),'c idle test');self.assertEqual(command('parameter','ECM|RPM|0|rpm'),'p ECM|RPM|0|rpm')
        for a in [('checkpoint','bad\nq'),('parameter','bad'),('conditions','notes','bad')]:
            with self.assertRaises(ValueError):command(*a)
    def test_presets(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'settings.json';v=s.load(p);s.preset(v,'Expanded',{'ids':'2015','body':True,'bypass':True,'output':'private','server':'.\\VIDA'});s.save(p,v);r=s.load(p);self.assertNotIn('bypass',r['presets']['Expanded']);self.assertNotIn('output',r['presets']['Expanded']);self.assertNotIn('--allow-bundled-script',build_args('VIDA SQL research',r['presets']['Expanded']))
            s.record(r,'VIDA SQL research',1);self.assertEqual(r['history'][0]['exit_code'],1)
    def test_archive_browser(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'XC90-Capture-20260101.zip').touch();(p/'XC90-Capture-20260102.zip').touch();(p/'other.zip').touch();self.assertEqual([x.name for x in list_archives(p)],['XC90-Capture-20260102.zip','XC90-Capture-20260101.zip'])
    def test_bad_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.zip';p.write_text('bad')
            with self.assertRaises(Exception):verify_archive(p)
