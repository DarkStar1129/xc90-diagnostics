import json, unittest, tempfile, csv, zipfile
from pathlib import Path
from unittest.mock import patch
from vida_research import selection_ids, BODY_CANDIDATES, coverage, package
import sqlcmd_backend as s
from archive_check import inspect

class ExpandedTests(unittest.TestCase):
    def test_selection(self):
        v=selection_ids('2015,3404,1323',True).split(',');self.assertEqual(len(v),19);self.assertEqual(v.count('3404'),1);self.assertTrue(set(map(str,BODY_CANDIDATES))<=set(v));self.assertEqual(selection_ids('',False),'')
        for bad in ('1;SELECT 1','1,','1, 2',','.join(map(str,range(100,150)))):
            with self.assertRaises(ValueError):selection_ids(bad,True)
    def test_new_templates_and_scope(self):
        p=Path(__file__).parent;qs=json.loads((p/'sql_templates.json').read_text());ps=(p/'vida_export.ps1').read_text()
        for name in ('config_details','parameter_layout','fault_flags','linked_frames','counter_schema'):
            q=next(x for x in qs if x['name']==name);self.assertIn(q['sql'],ps);self.assertTrue(q['sql'].startswith('SELECT '))
            if name in ('fault_flags','linked_frames'):self.assertIn('$where',q['sql'])
            if name in ('config_details','parameter_layout'):self.assertIn('$selection',q['sql'])
    def test_skip_history_and_preflight(self):
        def runner(exe,server,db,sql,cols):
            self.assertNotIn('FROM DtcReadout',sql);self.assertNotIn('JOIN DtcReadout',sql);return []
        with tempfile.TemporaryDirectory() as td,patch('sqlcmd_backend.shutil.which',return_value='sqlcmd'):
            p=Path(td);s.export(p,r'.\VIDA',selection_ids('2015',True),True,runner);self.assertFalse((p/'linked_frames.csv').exists());self.assertTrue((p/'config_details.csv').exists());package(p,p/'r.zip',r'.\VIDA','2015',True);self.assertTrue(inspect(p/'r.zip')['verified'])
    def test_coverage(self):
        rows=coverage({'variants':[{'variant_id':'1','ecu_name':'CCM'}],'parameters':[{'variant_id':'1'}]},'1,2');self.assertEqual(rows[0]['parameters'],1);self.assertEqual(rows[1]['parameters'],0);self.assertEqual(rows[1]['name'],'not in exported catalog')
