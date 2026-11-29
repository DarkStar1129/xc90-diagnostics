import json,csv,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import sqlcmd_backend as s
from vida_research import package,DATASETS
from archive_check import inspect
from research_tools import sharing_summary,pe_bits

class Research046(unittest.TestCase):
    def test_scope_and_backend_parity(self):
        p=Path(__file__).parent;qs=json.loads((p/'sql_templates.json').read_text());ps=(p/'vida_export.ps1').read_text()
        for q in qs:
            if q.get('service') or q.get('history'):
                self.assertIn(q['name'],DATASETS);self.assertIn(q['sql'],ps);self.assertTrue(q['sql'].startswith('SELECT '));self.assertNotIn('XmlContent',q['sql']);self.assertNotIn('imageData',q['sql'])
        for q in qs:
            if q['name'] in ('status_identifiers','fault_counters'):self.assertIn('$where',q['sql'])
            if q['name'] in ('document_catalog','document_profiles'):self.assertIn("='XC90'",q['sql']);self.assertIn("='2007'",q['sql']);self.assertIn('TOP 20000',q['sql'])
    def test_service_opt_in_partial(self):
        def runner(exe,server,db,sql,cols):
            if cols==['Id']:return [['30']]
            if db=='imagerepository':raise ValueError('schema not available')
            return []
        with tempfile.TemporaryDirectory() as td,patch('sqlcmd_backend.shutil.which',return_value='sqlcmd'):
            p=Path(td);s.export(p,r'.\VIDA','2015',False,runner,True);self.assertTrue((p/'document_catalog.csv').exists());self.assertFalse((p/'image_schema.csv').exists());self.assertTrue((p/'fault_counters.csv').exists());z=p/'out.zip';package(p,z,r'.\VIDA','2015',False,'sqlcmd',True);self.assertFalse(inspect(z)['complete']);r=sharing_summary(z);self.assertEqual(r['query_counts']['image_schema']['status'],'error');self.assertNotIn('schema not available',json.dumps(r))
    def test_privacy_summary_omits_private_fields(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'status.csv').write_text('dataset,status,rows,error\nfaults,ok,1,\n');(p/'faults.csv').write_text('secret\nPRIVATEVIN12345\n');z=p/'private.zip';package(p,z,r'.\VIDA','',False);r=sharing_summary(z);self.assertNotIn('PRIVATEVIN',json.dumps(r));self.assertNotIn('private.zip',json.dumps(r));self.assertEqual(r['query_counts']['faults']['rows'],1)
    def test_pe(self):
        import struct
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'a.dll';b=bytearray(134);b[:2]=b'MZ';struct.pack_into('<I',b,60,128);b[128:132]=b'PE\0\0';struct.pack_into('<H',b,132,0x14c);p.write_bytes(b);self.assertEqual(pe_bits(p),32);p.write_bytes(b'bad');self.assertIsNone(pe_bits(p))
