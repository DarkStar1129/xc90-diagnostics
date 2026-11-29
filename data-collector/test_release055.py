import unittest,tempfile,json,csv,zipfile,hashlib
from pathlib import Path
from document_extract import collect,check_bundle
from document_dependencies import plan,decode_document
from guided_research import verify_worksheet,search_sql
from research_center import build_args
class Release055(unittest.TestCase):
    def test_dependency_discovery_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'source.zip';blob=b'<doc><img src="0900c8af12345678.gif"/>VCC-123-1 VCC-456-1</doc>'
            def runner(e,s,db,sql,cols):
                if cols==['chunk_index','chunk_hex']:return [('0',blob.hex())]
                self.assertIn("UPPER(pp.profileId)='0B00C8AF82E48A4F'",sql)
                return [('1','VCC-123-1','Example','/test',str(len(blob)))]
            collect('.', ['VCC-123-1'], [],p,runner,'fake',profile_id='0b00c8af82e48a4f')
            r=plan(p);self.assertEqual(r['graphics'],['0900c8af12345678']);self.assertEqual(r['documents'],['VCC-456-1'])
            self.assertIn('--graphics-from',build_args('Extract referenced illustrations',{'source':str(p)}))
            with self.assertRaises(ValueError):decode_document(b'<!DOCTYPE x [<!ENTITY y "x">]><doc>&y;</doc>')
    def test_query_and_scope(self):
        q,_=search_sql('blower','0b00c8af82e48a4f');self.assertIn("UPPER(dp.profileId)='0B00C8AF82E48A4F'",q)
        with self.assertRaises(ValueError):search_sql('blower',"x' OR 1=1")
        templates=json.loads(Path(__file__).with_name('sql_templates.json').read_text());s=next(q['sql'] for q in templates if q['name']=='profile_join_check');self.assertIn('CASE WHEN vp.Id IS NULL THEN 0 ELSE 1 END',s);self.assertIn(s,Path(__file__).with_name('vida_export.ps1').read_text())
    def test_worksheet(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'w.csv';p.write_text('module,variant_id,workshop_id,measurement,unit,vida_value,observed_at,conditions,notes\nCCM,1,379,Voltage,V,13.2,2026-11-29T13:30:00,Idle,\nCCM,1,379,Temperature,C,,,,\nCCM,1,379,Other,V,nan,2026-11-29T13:30:00,Idle,\n')
            r=verify_worksheet(p);self.assertEqual((r['complete'],r['blank'],len(r['invalid'])),(1,1,1))
