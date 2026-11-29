import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from xc90.research import inspect, baseline, load, export_csv, render
from xc90.capture_archive import reconstruct
from xc90.inventory import inventory_row
from xc90.voltage import VoltageState


def line(msg, thread='001'):
    return '23:00:00,000 [DiagConnection  ][%s][VehCom]  %s\n' % (thread,msg)

class ResearchTests(unittest.TestCase):
    def test_baseline(self):
        data=baseline(); self.assertEqual(len(data['parameters']),83)
        self.assertEqual(sum(r['count'] for r in data['parameters']),12406)
        self.assertEqual(data['identities']['18'],['30774456 AB'])
        self.assertIn('31327408 A',data['mismatches'])
        self.assertIn('NOT A CURRENT VEHICLE SCAN',render(data))

    def test_matching_and_session_boundary(self):
        script=line("Running script: 'VCC-298011-1 1.0' title: 'TCM'")
        req=line("VehComm request: Ecu '18', Message '22D904'",'002')
        write=line('PassThruWriteMsgs(1) - ParameterReadThread','002')
        reply=line("VehComm response: '62D90412'",'002')
        data=inspect([script,req,write,line("VehComm response: '7F2278'",'002'),reply,req,write,'Starting new logsession: next\n',reply])
        self.assertEqual(data['parameters'][0]['count'],1)
        self.assertEqual(data['stats']['pending_responses'],1)
        self.assertEqual(data['stats']['orphan_responses'],1)

    def test_wrong_header_and_thread_excluded(self):
        data=inspect([line("Running script: 'VCC-298011-1 1.0' title: 'TCM'"),line("VehComm request: Ecu '18', Message '22D904'",'002'),line('PassThruWriteMsgs(1) - ParameterReadThread','002'),line("VehComm response: '62D90312'",'002')])
        self.assertEqual(data['parameters'],[])

    def test_archive_formats_and_hash_guard(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'capture.zip'; a=line("VehComm request: Ecu '18', Message '22D904'",'002').encode(); b=line("VehComm response: '62D90412'",'002').encode()
            def name(raw): return 'evidence/'+hashlib.sha256(raw).hexdigest()+'/log.txt'
            row={'source':r'C:\VIDA\XC90_2007_1.log','status':'captured','captured_bytes':len(a+b),'sha256':hashlib.sha256(a+b).hexdigest(),'archive_parts':[name(a),name(b)]}
            with zipfile.ZipFile(p,'w') as z:
                z.writestr(name(a),a);z.writestr(name(b),b);z.writestr('checkpoints/0001.json',json.dumps({'files':[row]}))
            self.assertEqual(load(p)['stats']['requests'],1)
            with zipfile.ZipFile(p) as z:
                self.assertEqual(reconstruct(z,row),a+b)
                with self.assertRaises(ValueError): reconstruct(z,dict(row,sha256='0'*64))
            with zipfile.ZipFile(p,'w') as z:
                z.writestr(name(a+b),a+b);z.writestr('checkpoints/0001.json',json.dumps({'files':[dict(row,archive_parts=None,archive_path=name(a+b))]}))
            self.assertEqual(load(p)['stats']['paired_responses'],1)
            with self.assertRaises(ValueError): export_csv(baseline(),p,[p])

    def test_historical_warning_not_presence(self):
        row=inventory_row({'module':'CEM','target':'50','responses':[{'did':'F110','value':'31327408  A','status':'decoded','response':'abc'}]})
        self.assertEqual(row['status'],'Partial identity (1/4)')
        self.assertEqual(row['variant_evidence'],'historical VIDA lookup warning')

    def test_voltage_warning_only_fresh_real_samples(self):
        state=VoltageState();state.update('adapter',11.3,'hardware',1,'Adapter supply')
        self.assertIn('LOW',state.display('adapter',2,True)[1]);self.assertNotIn('LOW',state.display('adapter',20,True)[1])
        state.update('adapter',11.3,'simulation',1,'Adapter supply');self.assertNotIn('LOW',state.display('adapter',2,True)[1])
