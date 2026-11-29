import json, tempfile, unittest, zipfile
from pathlib import Path
from document_extract import collect,fetch_blob,check_bundle

class Documents047(unittest.TestCase):
    def test_chunk_order_and_validation(self):
        data=b'a'*4096+b'xyz'
        def query(sql,cols):
            self.assertTrue(sql.startswith('SELECT '));self.assertIn('DATALENGTH',sql);return [('1',data[4096:].hex()),('0',data[:4096].hex())]
        self.assertEqual(fetch_blob(query,'Document d','d.XmlContent','1=1',len(data)),data)
        for rows in [[('0','0000')],[('0','61'),('0','61')],[]]:
            with self.assertRaises(ValueError):fetch_blob(lambda *a:rows,'Document d','d.XmlContent','1=1',1)
    def test_explicit_scope_and_partial_bundle(self):
        data=b'<doc>Service reference</doc>'
        def runner(exe,server,db,sql,cols):
            self.assertTrue(sql.startswith('SELECT '));self.assertNotIn('DELETE',sql)
            if cols==['chunk_index','chunk_hex']:return [('0',data.hex())]
            if db=='imagerepository':return []
            self.assertIn("='XC90'",sql);self.assertIn("='2007'",sql)
            return [('1','VCC-123-1','Example','/test',str(len(data)))]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'docs.zip';m=collect(r'.\VIDA',['VCC-123-1'],['0900c8af12345678'],p,runner,'sqlcmd')
            self.assertEqual([x['status'] for x in m['items']],['ok','error'])
            with zipfile.ZipFile(p) as z:self.assertEqual(z.read('document-00.bin'),data);self.assertIsNone(z.testzip())
            self.assertEqual(check_bundle(p)['failed_items'],1)
            self.assertFalse(check_bundle(p)['complete'])
            with self.assertRaises(ValueError):collect('remote',['VCC-1'],[],p,runner,'sqlcmd')
            with self.assertRaises(ValueError):collect('.', ["VCC-1';DROP"],[],p,runner,'sqlcmd')
            with self.assertRaises(FileExistsError):collect('.', ['VCC-123-1'],[],p,runner,'sqlcmd')
    def test_ambiguous_selection(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'ambiguous.zip';m=collect('.', ['VCC-1'],[],p,lambda *a:[('1',),('2',)],'sqlcmd');self.assertEqual(m['items'][0]['status'],'error');self.assertIn('exactly one',m['items'][0]['error'])
