import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
try:
    from xc90 import fault_coverage as f
    from xc90.capture_archive import vehicle_log
except ImportError:
    import fault_coverage as f
    from capture_archive import vehicle_log

VIN='YV4CZ982671000001'

def line(component,msg,thread='001',level='Info'):
    return f'12:00:01,000 [{component}][{thread}][{level}] {msg}'

def request(target,q,thread='001'):
    return line('DiagConnection',f"VehComm request: Ecu '{target}', Message '{q}'",thread,'VehCom')

def reply(payload,thread='001'):
    return line('DiagConnection',f"VehComm response: '{payload}'",thread,'VehCom')

def header():
    return ['Starting new logsession: synthetic',line('VehicleInformati','Perform complete readout'),line('VehicleInformati','VIN: '+VIN)]

def end(): return line('VehicleInformati','Complete readout time: synthetic')

def identity_payload(p): return (b'\x62\xf1\x10'+p.encode().ljust(24,b'\0')).hex().upper()

def body(code): return 'EE1B'+code+'010203040506'+'FF'*9

def data(lines):
    session=f.parse_log('\n'.join(lines))[0]
    return session,session['readouts'][0]

class FaultCoverage(unittest.TestCase):
    def test_body_multi_record(self):
        r=f.body_records(bytes.fromhex(body('0004')+body('00A5')))
        self.assertEqual([x['code'] for x in r],['0004','00A5'])
        self.assertEqual(r[0]['raw_status_counters'],'010203040506')
    def test_body_empty_and_malformed(self):
        self.assertEqual(f.body_records(bytes.fromhex('EE1B')),[])
        for v in (body('0004')[:-2],body('0000'),body('0004')+body('0004'),body('0004')[:-2]+'00'):
            with self.assertRaises(ValueError): f.body_records(bytes.fromhex(v))
    def test_uds_code_and_mask(self):
        self.assertEqual(f.uds_records(bytes.fromhex('5902FEC120876C')),[{'code':'U012087','status_hex':'6C'}])
        for v in ('5902','5902FEC1','7F1931'):
            with self.assertRaises(ValueError): f.uds_records(bytes.fromhex(v))
    def test_low_identity(self):
        self.assertEqual(f.identity('B9F0',bytes.fromhex('F9F0001234567820414112345679202041')),'12345679 A')
        self.assertIsNone(f.identity('B9F0',bytes.fromhex('F9F0001234567820414112345A79202041')))
    def test_lookup_and_missing_conflict(self):
        lines=header()+[request('50','22F110'),reply(identity_payload('12345678  A')),line('CarComRepository','general_GetEcuId, EcuId: 12345678 A, Result: 17',level='Event'),end()]
        sess,r=data(lines); row=f.summarize(sess,r)['variant_candidates'][0]
        self.assertEqual(row['variant_ids'],[17]);self.assertEqual(row['state'],'exact logged lookup candidate')
        lines.insert(-1,line('DiagnosticVehCom',"No diagnumber match in CarComDB diagnumber '12345678 A'",level='Warning'))
        sess,r=data(lines);self.assertIn('conflict',f.summarize(sess,r)['variant_candidates'][0]['state'])
    def test_catalog_only_and_conflict(self):
        sess,r=data(header()+[request('50','22F110'),reply(identity_payload('12345678 A')),end()]); catalog=[{'diagnum':'12345678  A','variant_id':'17','ecu_name':'Central electronic module (ggd)'}]
        self.assertIn('exact catalog candidate',f.summarize(sess,r,catalog)['variant_candidates'][0]['state'])
        catalog.append(dict(catalog[0],variant_id='18'));self.assertIn('conflict',f.summarize(sess,r,catalog)['variant_candidates'][0]['state'])
    def test_thread_and_pending_isolation(self):
        sess,r=data(header()+[request('47','AE1B'),reply(body('0004'),'002'),reply('7EAE78'),reply(body('00A5')),end()]);self.assertEqual(f.summarize(sess,r)['semantic_fault_reads'][0]['records'][0]['code'],'UEM-00A5')
    def test_newest_failed_read_unknown(self):
        sess,r=data(header()+[request('47','AE1B'),reply(body('0004')),request('47','AE1B'),reply('7EAE31'),end()]);self.assertIsNone(f.summarize(sess,r)['semantic_fault_reads'][0]['records'])
    def test_no_cross_session_or_outside_readout(self):
        lines=header()+[request('47','AE1B'),end(),reply(body('0004')),line('ScriptOutputConv',"Dtc Found, Ecu: 'UEM', DTC: '0004', SymptomId: '10'"),'Starting new logsession: other',line('VehicleInformati','Perform complete readout'),reply(body('00A5')),end()]
        s=f.parse_log('\n'.join(lines));self.assertEqual(len(s),2);self.assertFalse(s[0]['readouts'][0]['faults']);self.assertFalse(s[1]['readouts'][0]['reads'])
    def test_incomplete_readout_and_reported_faults(self):
        sess,r=data(header()+[line('ScriptOutputConv',"Dtc Found, Ecu: 'UEM', DTC: '0004', SymptomId: '10'")]);summary=f.summarize(sess,r)
        self.assertFalse(summary['complete_readout_marker']);self.assertEqual(summary['vida_reported_faults'][0]['code'],'UEM-0004')
    def test_comparison_gate_and_raw_redecode(self):
        sess,r=data(header()+[request('10','19020C'),reply('5902FEC120876C'),line('ScriptOutputConv',"Dtc Found, Ecu: 'ECM', DTC: 'U012087', SymptomId: '10'"),end()]);summary=f.summarize(sess,r)
        op={'target':'10','operation':'ECM fault codes','status':'read complete','source':'hardware','responses':[{'request':'19 02 0c','response':'59 02 fe c1 20 87 6c','response_id':'18DAF110','status':'decoded','codes':[{'code':'fabricated'}]}]}
        report={'application':'XC90 Workbench','source':'hardware','vins':{'18DAF110':VIN},'volvo_diagnostics':[op]}
        c=f.compare_workbench(sess,summary,report);self.assertEqual(c['shared_reported_codes'],['ECM-U012087']);self.assertNotIn(VIN,json.dumps(c))
        report['volvo_diagnostics'].append(dict(op,status='failed'));c=f.compare_workbench(sess,summary,report);self.assertEqual(c['shared_reported_codes'],[]);self.assertEqual(c['exact_request_comparison'][0]['state'],'not comparable')
        report['vins']={'18DAF110':'YV4CZ982671000002'};self.assertIn('withheld',f.compare_workbench(sess,summary,report)['association'])
    def test_archive_filename_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'capture.zip';raw='\n'.join(header()+[end()]).encode();h=hashlib.sha256(raw).hexdigest();entry='evidence/'+h+'/log'
            row={'source':r'C:\VIDA\XC90 (-16)_2007_000001.log','status':'captured','archive_path':entry,'captured_bytes':len(raw),'sha256':h}
            with zipfile.ZipFile(path,'w') as z:z.writestr(entry,raw);z.writestr('checkpoints/0001.json',json.dumps({'files':[row]}))
            self.assertEqual(vehicle_log(path)[0],raw);self.assertTrue(f.review(path)['complete_readout_marker'])
            with zipfile.ZipFile(path,'a') as z:z.writestr('checkpoints/0002.json',json.dumps({'files':[dict(row,source='XC90_2007_000002.log')]}))
            with self.assertRaises(ValueError): vehicle_log(path)
    def test_multiple_sessions_require_selection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'log.txt';p.write_text('\n'.join(header()+[end()]+header()+[end()]),encoding='utf-8')
            with self.assertRaises(ValueError): f.review(p)
            self.assertEqual(f.review(p,session_index=2)['session_index'],2)

if __name__=='__main__':unittest.main()
