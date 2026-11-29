import hashlib, json, tempfile, unittest, zipfile
from pathlib import Path
from vida_research import package

class ResearchTests(unittest.TestCase):
    def test_package_only_known_files(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'status.csv').write_text('dataset,status,rows,error\nvariants,ok,0,\n'); (p/'variants.csv').write_text('variant_id,diagnum,ecu_name\n');(p/'password.txt').write_text('not included')
            z=p/'research.zip';m=package(p,z,r'.\VIDA','',False)
            with zipfile.ZipFile(z) as f:
                self.assertEqual(set(f.namelist()),{'status.csv','variants.csv','manifest.json'});self.assertIsNone(f.testzip());self.assertEqual(m['files']['variants.csv'],hashlib.sha256(f.read('variants.csv')).hexdigest())
            with self.assertRaises(FileExistsError):package(p,z,r'.\VIDA','',False)
    def test_missing_status(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);self.assertRaises(ValueError,package,p,p/'x.zip',r'.\VIDA','',True)
    def test_sql_script_review(self):
        # Static guardrail only; does not validate PowerShell execution or actual SQL schema.
        s=Path(__file__).with_name('vida_export.ps1').read_text();self.assertIn('Integrated Security=SSPI',s);self.assertIn('SELECT TOP 100 Id FROM DtcReadout',s)
        import re
        self.assertIsNone(re.search(r'\b(?:INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+TABLE|ALTER\s+TABLE|EXEC(?:UTE)?\s+\w+)\b',s,re.I))

    def test_connection_string_hotfix(self):
        s=Path(__file__).with_name('vida_export.ps1').read_text()
        self.assertIn('Data Source=$Server;Initial Catalog=$db;Integrated Security=SSPI;Connect Timeout=5;',s)
        self.assertNotIn('$cs.DataSource',s)
        self.assertNotIn('SqlConnectionStringBuilder',s)
        self.assertIn("@('master','CarCom','DiagSwdlSession','servicerep_en-US','imagerepository','basedata') -notcontains $db",s)
