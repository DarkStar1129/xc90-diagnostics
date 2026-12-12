import unittest
from xc90.view_models import Observation, Provenance
from xc90.diagnostics_controller import DiagnosticsController as D
from xc90.overview_controller import OverviewController as O
from xc90.transmission_controller import TransmissionController as T
from xc90.voltage import VoltageState

class ControllersTests(unittest.TestCase):
    def test_models(self):
        self.assertEqual(Observation(0,'V',Provenance('synthetic')).display()['text'],'0 V')
        with self.assertRaises(ValueError):Observation(True,'V',Provenance('synthetic'))
        with self.assertRaises(ValueError):Observation(1,'V',Provenance('historical',verification='withheld'))
        self.assertIn('UNVERIFIED',Observation(1,'V',Provenance('historical')).display()['badges'])
    def test_voltage_and_mode(self):
        s=VoltageState();s.update('adapter',11.8,'hardware',1,'Adapter supply')
        self.assertTrue(O.voltage(s,'adapter',2,True).low_supply_advisory)
        self.assertFalse(O.voltage(s,'adapter',8,True).low_supply_advisory)
        self.assertFalse(O.voltage(s,'adapter',2,False).low_supply_advisory)
        self.assertIn('fictional',O.mode(0).banner_text)
        self.assertEqual(O.voltage(s,'adapter',2,True).display['text'],'11.80 V')
    def test_reading_and_fault_equivalence(self):
        e=dict(address='7E8',pid='42',name='Voltage',value=None,unit='V',time_utc='2026-12-11T18:00:00Z')
        self.assertEqual(D.reading(e,10).values[3],'No response');e['value']=0
        self.assertEqual(D.reading(e,10).values[3],'0.00');self.assertEqual(D.age(0,0x42,100)[1],'Stale')
        result={'codes':{'x':dict(address='7E8',kind='stored',codes=[],status='no reply')}}
        self.assertEqual(D.faults(result)[0].values[2],'Unknown')
        result['codes']['x']['status']='response received';self.assertEqual(D.faults(result)[0].values[2],'None reported')
    def test_timeline_sequence_gap(self):
        r={'sweeps':[dict(sequence=i,elapsed_s=float(i),values=[dict(did='D904',value=40+i)]) for i in (1,3)]}
        segments,gaps=T.series(r,'D904');self.assertEqual(len(segments),2);self.assertEqual(gaps,(3.0,))
    def test_architecture(self):
        import ast
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/'xc90'
        names=['view_models','control_state','overview_controller','diagnostics_controller','transmission_controller','offline_registry','offline_controller']
        forbidden={'tkinter','tk_design','ui','active_service','service_operations','service_interlock','ecm_service_candidate','j2534','session','body_live','transport_replay'}
        for name in names:
            for n in ast.walk(ast.parse((root/(name+'.py')).read_text())):
                if isinstance(n,ast.Import):self.assertFalse({a.name.split('.')[0] for a in n.names}&forbidden)
                if isinstance(n,ast.ImportFrom):self.assertNotIn((n.module or '').split('.')[0],forbidden)
        self.assertEqual((root/'ui.py').read_text().count('self.run("Experimental emissions clear"'),1)
