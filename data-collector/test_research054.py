import json,re,tempfile,unittest
from pathlib import Path
from sqlcmd_backend import paged_rows
from guided_research import search_sql,worksheet
from vida_research import DATASETS

class Research054(unittest.TestCase):
    def test_pagination_and_cap(self):
        template='SELECT DISTINCT TOP 5 id AS document_id FROM D ORDER BY document_id'
        def runner(e,s,d,sql,cols):
            self.assertEqual(cols,['document_id','xc90_page_row']);a,b=map(int,re.search(r'xc90_page_row>(\d+) AND xc90_page_row<=(\d+)',sql).groups());return [[str(i),str(i)] for i in reversed(range(a+1,min(b,5)+1))]
        self.assertEqual(list(paged_rows(runner,'exe','.','db',template,['document_id'],2)),[[str(i)] for i in range(1,6)])
        with self.assertRaises(ValueError):list(paged_rows(runner,'exe','.','db',template.replace('TOP 5','TOP 4'),['document_id'],2))
        def bad(*args):return [['1','2']]
        with self.assertRaises(ValueError):list(paged_rows(bad,'exe','.','db',template,['document_id'],2))
    def test_new_queries(self):
        p=Path(__file__).parent;qs={q['name']:q for q in json.loads((p/'sql_templates.json').read_text())};ps=(p/'vida_export.ps1').read_text()
        for n in ('alternate_parameters','document_applicability_count','profile_descriptions'):
            self.assertIn(n,DATASETS);self.assertIn(qs[n]['sql'],ps);self.assertTrue(qs[n]['sql'].startswith('SELECT '))
        self.assertIn('ROW_NUMBER()',ps);self.assertNotIn('REOFF',qs['parameters']['sql']);self.assertIn("IN ('REOFF','BLOFF')",qs['alternate_parameters']['sql'])
    def test_safe_search(self):
        term="x'; DROP TABLE D; --";q,cols=search_sql(term);self.assertNotIn(term,q);self.assertIn(term.encode('utf-16-le').hex(),q);self.assertIn('TOP 501',q);self.assertIn("='XC90'",q)
        with self.assertRaises(ValueError):search_sql('x\n')
    def test_guided_exact_identity(self):
        p={'variant_id':'1','parenttype':'REID','name':'Voltage','unit':'V'};d={'variants':[{'variant_id':'1','diagnum':'AB'}],'ecu_info':[{'ecu':'CCM','workshop_id':'379','diagnum':'AB','variant_id':'AB'}],'parameters':[p,dict(p,name='Key status'),dict(p,parenttype='REOFF')]}
        r=worksheet(d,'CCM','379');self.assertEqual(len(r),1);self.assertEqual(r[0]['measurement'],'Voltage');self.assertNotIn('request',r[0]);self.assertEqual(r[0]['vida_value'],'')
        with self.assertRaises(ValueError):worksheet(d,'CCM','380')
