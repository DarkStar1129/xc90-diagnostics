import unittest,tempfile,json,csv,zipfile
from pathlib import Path
from unittest.mock import patch
import sqlcmd_backend as s
import collector as c
from vida_research import package

class Collector041Tests(unittest.TestCase):
    def test_wire_encoding(self):
        text='A|B\n°C'
        line='XC90ROW|'+text.encode('utf-16-le').hex()+'|~|END'
        self.assertEqual(s.parse_rows('xc90_wire\n-----\n'+line,2),[[text,'']])
        for bad in (line[:-4],'XC90ROW|GGGG|~|END','garbage'):
            with self.assertRaises(ValueError): s.parse_rows(bad,2)
        self.assertIn('SELECT',s.wire_query('SELECT 1 AS a',['a']))
    def test_backend_mock_and_package(self):
        def runner(exe,server,db,sql,columns):
            if columns==['Id']: return [['30']]
            if 'freeze_frames' in sql: raise ValueError('not expected')
            return [['1']*len(columns)]
        with tempfile.TemporaryDirectory() as td,patch('sqlcmd_backend.shutil.which',return_value='sqlcmd.exe'):
            p=Path(td);s.export(p,r'.\VIDA','2015,1323',False,runner)
            with (p/'status.csv').open(encoding='utf-8-sig') as f: self.assertEqual(len(list(csv.DictReader(f))),25)
            m=package(p,p/'research.zip',r'.\VIDA','2015,1323',False,'sqlcmd')
            self.assertEqual(m['backend'],'sqlcmd');self.assertIn('ecu_info.csv',m['files']);self.assertIn('enum_values.csv',m['files'])
            with self.assertRaises(ValueError): s.export(p,'remote','2015',False,runner)
    def test_capture_warning_and_drive_filter(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); logs=p/'logs';logs.mkdir();out=p/'out';out.mkdir();(logs/'XC90_2007_1.log').write_text('general_GetEcuId, EcuId: 30774456 AB, Result: 1323')
            (p/'XC90-20261128-124100.csv').write_text('time_utc,source,address,pid,name,value,unit,elapsed_s,recording_id,sequence\n'); (p/'personal.csv').write_text('private');sub=p/'sub';sub.mkdir();(sub/'XC90-20261128-124100.csv').write_text('ignored')
            inst=c.Collector(out/'session.zip',[('vida',logs),('drive-exports',p)],{},'cold',test_context={'application':'Workbench'})
            inst.capture('baseline');inst.finish()
            with zipfile.ZipFile(out/'session.zip') as z:
                summary=json.loads(z.read('summary.json'));self.assertEqual(summary['carcom_lookup_candidates'],[dict(diagnum='30774456 AB',variant_id=1323)]);self.assertTrue(summary['capture_warnings']);self.assertEqual(summary['missing_workbench_exports'],['.json']);self.assertEqual(summary['unique_payloads'],2)
