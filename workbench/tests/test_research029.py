import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from xc90.research import load,baseline,inspect
from xc90.knowledge import connect,store,seed,render_library

class Research029Tests(unittest.TestCase):
    def test_bundled_sessions(self):
        d=baseline(True);self.assertEqual(len(d['parameters']),67);self.assertEqual(sum(x['count'] for x in d['parameters']),4881)
        self.assertNotIn('AUD', [r[0] for r in d['dtcs']]); self.assertEqual({r['module'] for r in d['parameters']},{'DEM','REM','SAS','UEM','SRS','PSM','PDM'})
    def test_session_selection_and_offsets(self):
        def session(stamp,reply):
            return 'Starting new logsession: '+stamp+'\n'+''.join('23:00:00,000 [DiagConnection  ][%s][VehCom]  %s\n'%(t,m) for t,m in [('001',"Running script: 'VCC-247821-1 1.1' title: 'DEM'"),('002',"VehComm request: Ecu '1A', Message '22D953'"),('002','PassThruWriteMsgs(1) - ParameterReadThread'),('002',"VehComm response: '62D953%s'"%reply)])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.log'; a=session('2026-11-27 22:00:00','01'); p.write_text(a)
            first=load(p); p.write_text(a+'\n-----\n'+session('2026-11-27 23:00:00','02'))
            last=load(p); self.assertEqual(last['parameters'][0]['most_common'],'62D95302');self.assertGreater(last['parameters'][0]['first_line'],5)
            earlier=load(p,'2026-11-27 22:00:00');self.assertEqual(first['session_sha256'],earlier['session_sha256']);self.assertEqual(earlier['parameters'][0]['most_common'],'62D95301')
            with self.assertRaises(ValueError): load(p,'missing')
    def test_library_idempotence_and_distinct_keys(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'research.sqlite3'
            with closing(connect(path)) as db:
                self.assertEqual(seed(db),4);self.assertEqual(seed(db),0)
                self.assertFalse(store(db,baseline(True)))
                self.assertIn('211 distinct',render_library(db))
                self.assertEqual(db.execute('SELECT count(*) FROM definitions').fetchone()[0],1)
                data=dict(baseline(True),conditions='different provenance'); self.assertFalse(store(db,data)); self.assertEqual(db.execute('SELECT count(*) FROM capture_notes').fetchone()[0],5)
            with closing(connect(path)) as db: self.assertEqual(db.execute('SELECT count(*) FROM sessions').fetchone()[0],4)
    def test_unknown_database_not_modified(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'other.sqlite3'
            with closing(sqlite3.connect(str(p))) as db: db.execute('CREATE TABLE unrelated (a)');db.commit()
            with self.assertRaises(ValueError): connect(p)
