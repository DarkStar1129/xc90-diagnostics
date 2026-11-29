import unittest
from contextlib import closing
from pathlib import Path
import tempfile
from xc90.definition_engine import scale,decode,freeze_warning,replay,PROFILES
from xc90.knowledge import connect,seed
from xc90.vida_db import match

class DefinitionTests(unittest.TestCase):
    def field(self,**kw):
        d=dict(identifier='D904',bit_offset='0',bits='16',datatype='Signed',scaling='x*1',minrange='-100',maxrange='200');d.update(kw);return d
    def test_scaling(self):
        self.assertEqual(scale('x/1000',13520),13.52)
        self.assertEqual(scale('x&0x0f',0xab),11)
        self.assertAlmostEqual(scale('x*4/255',255),4)
        for f in ('__import__("os")','x.__class__','x**100','x/0','x&0x03ff*0.035-17.92','1e999','True','[x]'):
            with self.subTest(formula=f),self.assertRaises(ValueError): scale(f,1)
    def test_payload_and_signed(self):
        self.assertEqual(decode(self.field(),'22D904','62D904FFFE')['value'],-2)
        self.assertEqual(decode(self.field(),'22D904','62D904001D')['value'],29)
        for response in ('62D903001D','62D90400','7F2278'):
            with self.assertRaises(ValueError): decode(self.field(),'22D904',response)
    def test_float_packed_mask(self):
        self.assertEqual(decode(self.field(bits='32',datatype='4-byte float'),'22D904','62D9043FC00000')['value'],1.5)
        self.assertEqual(decode(self.field(bits='4',bit_offset='4',datatype='Unsigned'),'22D904','62D904AF')['value'],15)
        with self.assertRaises(ValueError): decode(self.field(bits='4',bit_offset='4',scaling='x&0x0f'),'22D904','62D904AF')
        with self.assertRaises(ValueError): decode(self.field(bits='32',datatype='4-byte float'),'22D904','62D9047FC00000')
    def test_warning_and_replay(self):
        self.assertIn('outside database range',decode(self.field(maxrange='10'),'22D904','62D904001D')['warning'])
        self.assertIn('implausibly',freeze_warning(dict(name='Distance',value='11955675 km')))
        self.assertEqual(freeze_warning(dict(name='Distance',value='206512 km')),'')
        for profile in PROFILES:
            d=replay(profile);self.assertTrue(d['samples']);self.assertEqual(sorted(r['time_utc'] for r in d['samples']),[r['time_utc'] for r in d['samples']])
    def test_varchar_hex_addresses(self):
        with tempfile.TemporaryDirectory() as td, closing(connect(Path(td)/'r.sqlite3')) as db:
            seed(db)
            d={'variants':[dict(diagnum='30774456 AB',variant_id='1323')], 'configs':[dict(variant_id='1323',comm_address='18')], 'carcom_schema':[dict(TABLE_NAME='T121_Config',COLUMN_NAME='commAddress',DATA_TYPE='varchar')], 'parameters':[dict(self.field(),variant_id='1323',parenttype='REID')]}
            self.assertTrue(any(m['state']=='identity/address candidate' for m in match(db,d)))
            d['carcom_schema'][0]['DATA_TYPE']='int'; self.assertFalse(any(m['state']=='identity/address candidate' for m in match(db,d)))
    def test_optional_export_tables(self):
        import csv,io,zipfile,hashlib,json
        from xc90.vida_db import REQUIRED,load,ingest
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); path=p/'extra.zip'; data={'ecu_info':[('1','2','CCM','12345678 AA','123','45','41','0')], 'enum_values':[('45','12','0x1234','5','1','Example only')], 'fault_details':[('2','3','4','True','1','False')]}
            data['status']=[(k,'ok',str(len(v)),'') for k,v in data.items()]; hashes={}
            with zipfile.ZipFile(path,'w') as z:
                for name,rows in data.items():
                    f=io.StringIO(newline='');w=csv.writer(f);w.writerow(REQUIRED[name]);w.writerows(rows);b=f.getvalue().encode();key=name+'.csv';hashes[key]=hashlib.sha256(b).hexdigest();z.writestr(key,b)
                z.writestr('manifest.json',json.dumps(dict(format='xc90-vida-research-1',files=hashes)))
            self.assertEqual(load(path)[2]['enum_values'][0]['label'],'Example only');self.assertIn('diagnostic 12345678 AA',ingest(path,p/'r.sqlite3')[1])
