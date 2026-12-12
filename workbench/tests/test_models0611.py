"""Hardening model and read-only research tests using synthetic fixtures only."""
from itertools import product
from pathlib import Path
import hashlib
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock
from xc90.overview_controller import OverviewController as O
from xc90.voltage import VoltageState
from xc90.offline_controller import OfflineResearchController, library_error
from xc90.vida_db import library,search,ingest
from xc90.definition_engine import audit
from xc90.catalog_intelligence import ReviewCancelled
from test_vida_db030 import bundle
from test_offline_registry061 import ManualThread

class ModelTests(unittest.TestCase):
    def test_mode_connection_and_session_origin(self):
        for index,connected,busy,closing,connecting,source in product((0,1),(False,True),(False,True),(False,True),(False,True),(None,'simulation','hardware')):
            m=O.mode(index,connected,busy,closing,source,'Link text',connecting)
            self.assertEqual(m.interface,'simulator' if index==0 else 'hardware');self.assertEqual(m.source,source);self.assertEqual(m.link_text,'Link text')
            self.assertEqual(m.connection,'closing' if closing else 'connected' if connected else 'connecting' if busy and connecting else 'disconnected')
            if source=='simulation' or source is None and index==0:self.assertEqual(m.banner_kind,'simulator');self.assertIn('fictional',m.banner_text)
            else:self.assertEqual(m.banner_kind,'hardware')
    def test_voltage_advisory_324_cases(self):
        values=(None,0.1,11.99,12.0,12.5,60,61,float('nan'),True)
        for value,source,connected,age in product(values,('hardware','simulation','other'),(True,False),(0,4.99,5.0,5.01,100,-1)):
            s=VoltageState();s.update('adapter',value,source,100,'Adapter supply')
            now=100+age;model=O.voltage(s,'adapter',now,connected);row=s.rows['adapter']
            expected=bool(row['value'] is not None and source=='hardware' and connected and age<=5 and row['value']<12.0)
            self.assertEqual(s.low_supply('adapter',now,connected),expected)
            self.assertEqual('LOW: check supply' in s.display('adapter',now,connected)[1],expected)
            self.assertEqual(model.low_supply_advisory,expected);self.assertEqual(model.observation.value,row['value']);self.assertEqual(model.observation.source.as_dict(),model.display['provenance'])
        self.assertIsNone(O.voltage(VoltageState(),'adapter',0,False).observation.value)
    def test_fixed_library_errors(self):
        for exc,msg in [(ValueError('Enter a search term of 1–200 characters'),'Enter a search term of 1–200 characters'),(ValueError('Select an existing .sqlite3 research library'),'Select an existing .sqlite3 research library'),(ValueError('Not a recognized Workbench research library'),'Not a recognized Workbench research library'),(sqlite3.Error('/private/path'),'Cannot read the local research library. Close other Workbench windows and retry.'),(OSError('/private/path'),'Cannot read the local research library. Check the file and permissions.'),(ValueError('/private/path'),'Offline analysis failed. Check the selected inputs and retry.')]:
            self.assertEqual(library_error(exc),msg);self.assertNotIn('/private/path',msg)
    def test_library_job_and_cooperative_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'r.sqlite3';z=Path(tmp)/'sample.zip';bundle(z);ingest(z,path)
            prior=hashlib.sha256(path.read_bytes()).hexdigest();expected=library(path)
            self.assertIn('IMPORT ',expected);self.assertIn('Transmission temperature',search(path,'temperature'));self.assertIn('OFFLINE DEFINITION AUDIT',audit(path))
            for fn,args in ((search,(path,'temperature')),(audit,(path,)),(library,(path,))):
                cancel=Mock(side_effect=[False,False,True])
                with self.assertRaises(ReviewCancelled):fn(*args,cancel=cancel)
            gate=[True];r=OfflineResearchController(lambda:gate[0]).registry;r.thread_factory=ManualThread;ManualThread.pending.clear()
            self.assertEqual(set(r.kinds),{'fault-coverage','transmission-dashboard','sql-search','definition-audit','sql-library'})
            for p,expected_text in ((path,expected),(Path(tmp)/'missing.sqlite3',library(Path(tmp)/'missing.sqlite3'))):
                r.submit('sql-library',(str(p),),'o');ManualThread.pending.pop(0)();e=r.poll()[0];self.assertEqual(e.result,expected_text);self.assertEqual(e.status.state,'SUCCEEDED')
            r.submit('sql-library',(str(path),),'o');ManualThread.pending.pop(0)();gate[0]=False;e=r.poll()[0];self.assertEqual(e.status.state,'DISCARDED');self.assertIsNone(e.result)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),prior)
