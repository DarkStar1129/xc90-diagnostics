import csv, sqlite3, tempfile, unittest
from pathlib import Path
from contextlib import closing
from xc90 import maintenance as m, db_protection as p
from xc90.knowledge import connect,seed

class Maintenance037(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.db=self.root/'research.sqlite3';self.r=dict(title='Blower repair',system='CCM',status='Planned',due_date='2027-01-01',due_mileage='130000',parts='Motor <test>',notes='Check connector',cost='0',mileage='0')
    def tearDown(self):self.t.cleanup()
    def test_create_edit_and_due(self):
        id=m.save_job(self.db,self.r);r=m.jobs(self.db)[0];self.assertEqual(r['cost_cents'],0);self.assertEqual(r['mileage'],0);self.assertEqual(m.due(r,'2026-11-29'),'Mileage unknown');self.assertEqual(m.due(r,'2026-11-29',130000),'Due');self.assertEqual(m.due(r,'2027-01-01'),'Due');self.r['status']='Completed';m.save_job(self.db,self.r,id);self.assertEqual(m.due(m.jobs(self.db)[0],'2027-01-01'),'Completed')
    def test_invalid_values(self):
        for k,v in [('mileage','-1'),('cost','NaN'),('cost','1.234'),('due_date','2027-02-30'),('status','bad')]:
            with self.assertRaises(ValueError):m.save_job(self.db,dict(self.r,**{k:v}))
    def test_import_atomic_duplicate_and_report(self):
        f=self.root/'jobs.csv';m.template(f)
        with f.open('a',encoding='utf-8',newline='') as out:w=csv.DictWriter(out,fieldnames=m.FIELDS);w.writerow(self.r);w.writerow(self.r)
        self.assertEqual(m.import_csv(self.db,f),(1,1));self.assertEqual(m.import_csv(self.db,f),(0,2));out=self.root/'report.html';m.report(self.db,out,'2026-11-29');self.assertIn('&lt;test&gt;',out.read_text());self.assertNotIn('Motor <test>',out.read_text())
        with f.open('a',encoding='utf-8',newline='') as out:csv.DictWriter(out,fieldnames=m.FIELDS).writerow(dict(self.r,mileage='oops'))
        with self.assertRaises(ValueError):m.import_csv(self.db,f)
        self.assertEqual(len(m.jobs(self.db)),1)
    def test_link_existing_and_role(self):
        with closing(connect(self.db)) as db:seed(db)
        id=m.save_job(self.db,self.r);kind,key,label=m.evidence_options(self.db)[0];m.add_link(self.db,id,'Before',kind,key);m.add_link(self.db,id,'Before',kind,key);self.assertEqual(len(m.links(self.db,id)),1)
        with self.assertRaises(ValueError):m.add_link(self.db,id,'After',kind,'bad')
        m.remove_link(self.db,id,'Before',kind,key);self.assertEqual(m.links(self.db,id),[])
    def test_backup_wal_and_no_overwrite(self):
        m.save_job(self.db,self.r);dest=self.root/'backup.sqlite3';recover=self.root/'recovered.sqlite3'
        with closing(connect(self.db)) as db:
            db.execute('PRAGMA journal_mode=WAL');db.execute('UPDATE maintenance_jobs SET title=?',('WAL committed',));db.commit();p.copy_verified(self.db,dest)
            self.assertEqual(m.jobs(dest)[0]['title'],'WAL committed');self.assertEqual(p.verify(dest)['integrity'],'ok')
        p.copy_verified(dest,recover);self.assertEqual(m.jobs(recover)[0]['title'],'WAL committed')
        with self.assertRaises(FileExistsError):p.copy_verified(dest,self.db)
        with self.assertRaises(FileExistsError):p.copy_verified(dest,dest)
    def test_reject_invalid_database(self):
        f=self.root/'bad.sqlite3';f.write_bytes(b'bad');dest=self.root/'copy.sqlite3'
        with self.assertRaises(sqlite3.DatabaseError):p.copy_verified(f,dest)
        self.assertFalse(dest.exists())
        g=self.root/'other.sqlite3'
        with closing(sqlite3.connect(g)) as db:db.execute('CREATE TABLE x(y)');db.commit()
        with self.assertRaises(ValueError):p.verify(g)
