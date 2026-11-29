import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from xc90.service_library import decode_document,read_bundle,ingest,search,get_item,graphic_type

def package(path,blob,hash_override=None,extra=False):
    item=dict(kind='document',reference='VCC-123-1',title='Blower motor',document_id='7',path='local',applicability='XC90 2007 model/year only',status='ok',member='document-00.bin',size=len(blob),sha256=hash_override or hashlib.sha256(blob).hexdigest())
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('manifest.json',json.dumps(dict(format='xc90-service-documents-1',items=[item,dict(kind='graphic',reference='0900c8af12345678',status='error',error='not found')])));z.writestr(item['member'],blob)
        if extra:z.writestr('../bad.txt','bad')
class Service036(unittest.TestCase):
    def test_zip_xml_and_references(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:z.writestr('doc.xml','<doc><p>Inspect blower</p><img src="0900c8af12345678_1.gif"/><ref>VCC-987-1</ref></doc>')
        body,graphics,refs=decode_document(buf.getvalue());self.assertIn('Inspect blower',body);self.assertEqual(graphics,['0900c8af12345678']);self.assertEqual(refs,['VCC-987-1'])
    def test_xml_entities_and_oversize(self):
        for raw in [b'<!DOCTYPE x [<!ENTITY e "bad">]><x>&e;</x>', '<!DOCTYPE x><x>text</x>'.encode('utf-16'),b'x'*(2*1024*1024+1)]:
            with self.assertRaises(ValueError):decode_document(raw)
    def test_import_dedup_and_search(self):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/'library.sqlite3';p=Path(td)/'docs.zip';blob=b'<doc>Test the connector</doc>';package(p,blob);r=ingest(db,p);self.assertEqual(r['failed_queries'],1);self.assertTrue(r['added']);self.assertFalse(ingest(db,p)['added']);rows=search(db,'blower connector');self.assertEqual(len(rows),1);self.assertEqual(get_item(db,r['bundle'],'document','VCC-123-1')[1],blob);self.assertFalse(search(db,'not present'))
    def test_tampered_and_unexpected_members(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.zip';package(p,b'<doc>test</doc>','0'*64)
            with self.assertRaises(ValueError):read_bundle(p)
            package(p,b'<doc>test</doc>',extra=True)
            with self.assertRaises(ValueError):read_bundle(p)
    def test_held_decode_and_graphic_bounds(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.zip';package(p,b'not xml');r=ingest(Path(td)/'db.sqlite3',p);self.assertEqual(r['decode_errors'],1)
        self.assertEqual(graphic_type(b'GIF89a\x01\x00\x01\x00'),'gif')
        with self.assertRaises(ValueError):graphic_type(b'GIF89a\xff\xff\xff\xff')
