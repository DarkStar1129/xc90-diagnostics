import tempfile, unittest, zipfile, json,hashlib
from pathlib import Path
from xc90.validation_lab import field_ranges,field_groups,dependency_rows
from xc90.profile_filter import profile_rows
from xc90.service_library import ingest
class Validation043(unittest.TestCase):
    def test_geometry(self):
        rows=[dict(bit_offset='0',bits='8'),dict(bit_offset='4',bits='8'),dict(bit_offset='12',bits='4'),dict(bit_offset='-1',bits='2')];r=field_ranges(rows);self.assertEqual([x['overlap'] for x in r],[[1],[0],[]])
        g=field_groups({'alternate_parameters':[dict(variant_id='1',parenttype='REOFF',parent_block_id='4',bits='8',bit_offset='0')]});self.assertIn(('1','REOFF','4'),g)
    def test_exact_profile(self):
        pid='0b00c8af82e48a4f';d={'profile_descriptions':[{'profile_id':pid}], 'document_catalog':[{'document_id':'1'},{'document_id':'2'}],'document_applicability':[{'document_id':'1','profile_id':pid}]};self.assertEqual(profile_rows(d,pid)[1],[{'document_id':'1'}]);self.assertEqual(profile_rows(d,pid.upper())[1],[{'document_id':'1'}])
        with self.assertRaises(ValueError):profile_rows(d,'0'*16)
    def test_dependency_association(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.zip';db=Path(td)/'research.sqlite3';blob=b'<doc>VCC-123-1 <img src="0900c8af12345678.gif"/></doc>';ref='VCC-123-1'
            def bundle(path,kind,reference,raw):
                member=kind+'-00.bin';m={'format':'xc90-service-documents-1','items':[{'kind':kind,'reference':reference,'status':'ok','member':member,'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}]}
                with zipfile.ZipFile(path,'w') as z:z.writestr('manifest.json',json.dumps(m));z.writestr(member,raw)
                return ingest(db,path)['bundle']
            d=bundle(p,'document',ref,blob);self.assertEqual(dependency_rows(db,d,ref)[0]['state'],'Missing')
            g=b'GIF89a\x01\x00\x01\x00';bundle(Path(td)/'g.zip','graphic','0900c8af12345678',g);self.assertIn('Imported',dependency_rows(db,d,ref)[0]['state'])
            bundle(Path(td)/'g2.zip','graphic','0900c8af12345678',g+b'x');self.assertIn('Conflicting',dependency_rows(db,d,ref)[0]['state'])
