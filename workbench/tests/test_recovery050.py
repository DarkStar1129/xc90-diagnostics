"""Synthetic-only persistence and cross-connection acceptance regression."""
from contextlib import closing
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from xc90 import active_service as a, ecm_service_candidate as e
from xc90 import service_interlock as r, service_recovery as review
from xc90.j2534 import J2534
from test_ecm_candidate049 import ECMDLL, FRAME, Clock, VIN
from test_active_service045 import ServiceDLL


class Recovery(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.root=Path(td.name);self.db=self.root/'registry.sqlite3';self.ext=self.root/'before.txt';self.ext.write_text('Synthetic fault evidence')
        r.initialize(self.db,reviewed=True)
        self.vin_hash=hashlib.sha256(VIN.encode('ascii')).hexdigest()
        self.addCleanup(patch.stopall)
        patch.object(e,'RELEASE_APPROVED',True).start()
        patch.object(J2534,'service_capabilities',frozenset({'generic_emissions_clear',e.CAPABILITY})).start()

    def transport(self,case='good',generic=False):
        f=ServiceDLL(case) if generic else ECMDLL(case)
        t=J2534('fake',dll=f,clock=Clock(),service_registry=self.db);t.open();self.addCleanup(t.close)
        return t,f

    def attempt(self,case='good',generic=False,name='audit.jsonl'):
        t,f=self.transport(case,generic);api=a if generic else e
        p=api.prepare(t,VIN,self.ext,self.root/name,True)
        result=api.execute(p,t,api.CONFIRM)
        return t,f,result

    def assert_blocked(self,api,t,name='later.jsonl'):
        before=t.request_count
        with self.assertRaises(ValueError):api.prepare(t,VIN,self.ext,self.root/name,True)
        self.assertEqual(t.request_count,before)

    def test_uncertain_ecm_survives_new_transport_and_audit_removal(self):
        t,f,_=self.attempt('silent');t.close()
        (self.root/'audit.jsonl').unlink()  # persistent reservation survives a missing external audit
        new,g=self.transport();self.assert_blocked(e,new);self.assert_blocked(a,new)
        self.assertEqual(r.status(self.db)['counts'],[{'operation':'ecm','state':'unresolved','count':1}])

    def test_generic_uncertain_blocks_ecm_after_reconnect(self):
        t,f,result=self.attempt('silent',True);self.assertIsNone(result['after']);self.assertTrue(t._service_quarantined)
        t.close();new,g=self.transport();self.assert_blocked(e,new);self.assert_blocked(a,new)

    def test_successful_ecm_blocks_generic_same_connection_only(self):
        t,f,result=self.attempt();self.assertTrue(result['ack']);self.assertTrue(t._any_service_write_attempted)
        self.assert_blocked(a,t);self.assert_blocked(e,t)
        t.close();new,g=self.transport();self.assertIsNotNone(a.prepare(new,VIN,self.ext,self.root/'next.jsonl',True))
        self.assertEqual(r.status(self.db)['counts'][0]['state'],'verified')

    def test_successful_generic_blocks_ecm_same_connection(self):
        t,f,result=self.attempt(generic=True);self.assertTrue(t._any_service_write_attempted)
        self.assert_blocked(e,t);self.assert_blocked(a,t)
        self.assertEqual(r.status(self.db)['counts'][0]['state'],'verified')

    def test_interrupted_native_write_persists(self):
        t,f=self.transport('interrupt');p=e.prepare(t,VIN,self.ext,self.root/'audit.jsonl',True)
        with self.assertRaises(KeyboardInterrupt):e.execute(p,t,e.CONFIRM)
        self.assertEqual(review.review([p.log])['unresolved_count'],1)
        t.close();new,g=self.transport();self.assert_blocked(e,new)

    def test_crash_between_reservation_and_armed(self):
        t,f=self.transport();p=e.prepare(t,VIN,self.ext,self.root/'audit.jsonl',True)
        with patch.object(e,'append',side_effect=OSError('synthetic failure')):
            with self.assertRaises(OSError):e.execute(p,t,e.CONFIRM)
        self.assertFalse(any(x[4:]==FRAME for x in f.sent));t.close()
        new,g=self.transport();self.assert_blocked(e,new)

    def test_two_preparations_second_reservation_refused(self):
        t,f=self.transport('silent');u,g=self.transport()
        p=e.prepare(t,VIN,self.ext,self.root/'one.jsonl',True);q=e.prepare(u,VIN,self.ext,self.root/'two.jsonl',True)
        e.execute(p,t,e.CONFIRM)
        with self.assertRaises(ValueError):e.execute(q,u,e.CONFIRM)
        self.assertFalse(any(x[4:]==FRAME for x in g.sent))

    def test_process_persistence_and_atomic_conflict(self):
        script="from xc90.service_interlock import reserve,check; import sys; reserve(sys.argv[1],sys.argv[2],'ecm','a'*64,check(sys.argv[1],sys.argv[2]))"
        args=[sys.executable,'-c',script,str(self.db),self.vin_hash]
        x=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE);y=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        x.communicate(timeout=10);y.communicate(timeout=10)
        self.assertEqual(sorted([x.returncode,y.returncode]),[0,1]);self.assertRaises(ValueError,r.check,self.db,self.vin_hash)
        self.assertTrue(r.valid_hash(r.check(self.db,'b'*64)))

    def test_missing_corrupt_and_schema_changed_refuse(self):
        t,f=self.transport();self.db.unlink();self.assert_blocked(e,t);self.assertFalse(self.db.exists())
        self.db.write_bytes(b'broken');self.assert_blocked(a,t)
        self.db.unlink();r.initialize(self.db,reviewed=True)
        with closing(sqlite3.connect(str(self.db))) as db, db:db.execute('DROP INDEX one_unresolved');db.execute('CREATE INDEX one_unresolved ON operations(vehicle)')
        self.assert_blocked(e,t)

    def test_legacy_unfinished_refuses_initialization(self):
        t,f=self.transport();p=e.prepare(t,VIN,self.ext,self.root/'audit.jsonl',True)
        dest=self.root/'legacy.sqlite3'
        with self.assertRaises(ValueError):r.initialize(dest,[p.log],True)
        self.assertFalse(dest.exists())
        with self.assertRaises(FileExistsError):r.initialize(self.db,reviewed=True)

    def test_finished_audit_must_match_reserved_preparation(self):
        t,f,result=self.attempt();log=self.root/'audit.jsonl'
        token=r.reserve(self.db,self.vin_hash,'ecm','0'*64,r.check(self.db,self.vin_hash))
        with self.assertRaises(ValueError):r.finalize(self.db,token,log)
        self.assertRaises(ValueError,r.check,self.db,self.vin_hash)

    def test_direct_generic_private_call_requires_armed_context(self):
        t,f=self.transport(generic=True)
        with self.assertRaises(Exception):t._clear_emissions_once()
        self.assertFalse(any(x[4:]==b'\x04' for x in f.sent))

    def test_failed_audit_finalization_leaves_interlock(self):
        t,f=self.transport();p=e.prepare(t,VIN,self.ext,self.root/'audit.jsonl',True);original=e.append
        def append(path,event,data,create=False):
            if event=='finished':raise OSError('synthetic finalization failure')
            return original(path,event,data,create)
        with patch.object(e,'append',side_effect=append):result=e.execute(p,t,e.CONFIRM)
        self.assertIn('finalization failed',result['status']);self.assertTrue(t._service_quarantined)
        self.assertRaises(ValueError,r.check,self.db,self.vin_hash)

    def test_not_sent_finalization_releases_registry(self):
        t,f=self.transport();p=e.prepare(t,VIN,self.ext,self.root/'audit.jsonl',True);stop=threading.Event();original=t._exchange
        def exchange(payload,*args,**kw):
            if payload==FRAME:stop.set()
            return original(payload,*args,**kw)
        with patch.object(t,'_exchange',side_effect=exchange):result=e.execute(p,t,e.CONFIRM,stop)
        self.assertEqual(result['status'],'not sent');self.assertTrue(r.valid_hash(r.check(self.db,self.vin_hash)))
        self.assertEqual(r.status(self.db)['counts'][0]['state'],'not sent')

    def test_stale_preparation_refused_after_verified_other_operation(self):
        t,f=self.transport('remain');u,g=self.transport('remain')
        p=e.prepare(t,VIN,self.ext,self.root/'first.jsonl',True)
        q=e.prepare(u,VIN,self.ext,self.root/'second.jsonl',True)
        self.assertTrue(e.execute(p,t,e.CONFIRM)['ack'])
        with self.assertRaises(ValueError):e.execute(q,u,e.CONFIRM)
        self.assertFalse(any(x[4:]==FRAME for x in g.sent))
