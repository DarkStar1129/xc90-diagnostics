import csv, io, hashlib, json, tempfile, unittest, zipfile
from pathlib import Path
from contextlib import closing
from xc90 import vida_db as v
from xc90.knowledge import connect, seed


def bundle(path, variant='30774456 AB', address='24', malformed=False, bad_hash=False, extra=False):
    data={'variants':[('12',variant,'TCM')], 'configs':[('12','1',address,'0','29')],
          'carcom_schema':[('T121_Config','commAddress','int')],
          'parameters':[('12','11','0xD904','REID','0','16','Signed','x','C','Transmission temperature','-40','150'),('12','12','0xD904','REID','16','8','Unsigned','x','C','Second field','0','100')],
          'readouts':[('5','3','2026-11-27','0')], 'faults':[('22','5','UEM','0004','raw','Siren, communication','raw','206572')],
          'freeze_frames':[('22','5','Voltage','13.6 V'),('23','5','unknown','raw')]}
    data['status']=[(k,'ok',str(len(rows)),'') for k,rows in data.items()]+[('session_schema','error','0','missing')]
    if malformed: data['status'][0]=('variants','ok','999','')
    files={}
    for k,rows in data.items():
        f=io.StringIO(newline=''); w=csv.writer(f);w.writerow(v.REQUIRED[k]);w.writerows(rows); files[k+'.csv']=f.getvalue().encode('utf-8-sig')
    hashes={k:hashlib.sha256(b).hexdigest() for k,b in files.items()}
    if bad_hash: hashes['variants.csv']='0'*64
    with zipfile.ZipFile(path,'w') as z:
        for k,b in files.items():z.writestr(k,b)
        z.writestr('manifest.json',json.dumps({'format':'xc90-vida-research-1','files':hashes,'history_scope':'synthetic; not vehicle verified'}))
        if extra: z.writestr('../unsafe','bad')

class VidaDBTests(unittest.TestCase):
    def test_import_dedup_and_preserve_existing_library(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); z=p/'x.zip'; db=p/'r.sqlite3'; bundle(z)
            with closing(connect(db)) as con: seed(con); count=con.execute('select count(*) from observations').fetchone()[0]
            added,report=v.ingest(z,db); self.assertTrue(added); self.assertIn('identity/address candidate',report); self.assertIn('Second field',report);self.assertIn('13.6 V',report);self.assertIn('Unlinked freeze-frame rows',report); self.assertIn('session_schema: error',report)
            self.assertFalse(v.ingest(z,db)[0]);self.assertIn('IMPORT ',v.library(db));self.assertIn('Transmission temperature',v.search(db,'temperature'));self.assertIn('0 matching rows',v.search(db,'not-found'))
            with closing(connect(db)) as con: self.assertEqual(con.execute('select count(*) from observations').fetchone()[0],count);self.assertEqual(con.execute('select count(*) from definitions').fetchone()[0],1)
    def test_no_match_wrong_part(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); z=p/'x.zip';bundle(z,variant='99999999 AA');_,m,d=v.load(z)
            with closing(connect(p/'r.sqlite3')) as db:
                seed(db); self.assertFalse(any(r['definitions'] for r in v.match(db,d)))
    def test_address_uncertain(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);z=p/'x.zip';bundle(z,address='18');_,_,d=v.load(z)
            with closing(connect(p/'r.sqlite3')) as db:
                seed(db); matches=v.match(db,d); self.assertTrue(any(r['state']=='ambiguous metadata candidate' for r in matches));self.assertFalse(any(r['state']=='identity/address candidate' for r in matches))
    def test_reject_malformed_and_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'x.zip'
            for kwargs in ({'malformed':True},{'bad_hash':True},{'extra':True}):
                bundle(p,**kwargs)
                with self.assertRaises(ValueError):v.load(p)
    def test_identifier_strict(self):
        self.assertEqual(v.request_id('22D904'),0xd904);self.assertIsNone(v.request_id('2ED904'));self.assertIsNone(v.norm_id('123456'))
