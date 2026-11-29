import unittest,tempfile,copy,json,zipfile,hashlib
from pathlib import Path
from xc90.sql_intelligence import validate_binding,enum_candidate,identity_rows,read_followup,FILES
class Intelligence041(unittest.TestCase):
    def test_binding(self):
        target={'readouts':[{'readout_id':'30','workshop_id':'379','captured_at':'2026-11-28T12:28:03.6770000'}],'faults':[{'readout_id':'30','fault_id':'123'}]}
        f={'readout_check':[{'readout_id':'30','workshop_id':'379','captured_at':'2026-11-28 12:28:03.677'}],'status_identifiers':[{'readout_id':'30','fault_id':'123','identifier':'1','value':'0'}],'fault_counters':[]}
        self.assertTrue(validate_binding(target,f))
        for key,val in [('workshop_id','380'),('captured_at','2026-11-28 12:28:03.678')]:
            bad=copy.deepcopy(f);bad['readout_check'][0][key]=val
            with self.assertRaises(ValueError):validate_binding(target,bad)
        bad=copy.deepcopy(f);bad['status_identifiers'][0]['fault_id']='124'
        with self.assertRaises(ValueError):validate_binding(target,bad)
    def test_enum(self):
        p={'variant_id':'1','block_id':'2','identifier':'0x1234','datatype':'Unsigned','bit_offset':'0','bits':'8','scaling':'x*1'}
        e={k:p[k] for k in ('variant_id','block_id','identifier')};e.update(operator='1',compare_value='0x01',label='Example')
        self.assertEqual(enum_candidate(p,1,[e]),'Example');self.assertIsNone(enum_candidate(p,1,[e,dict(e,label='Other')]));self.assertIsNone(enum_candidate(dict(p,bits='1'),1,[e]));self.assertIsNone(enum_candidate(dict(p,scaling='x&1'),1,[e]));self.assertIsNone(enum_candidate(p,1,[dict(e,operator='2')]))
    def test_identity_mismatch(self):
        d={'variants':[{'variant_id':'529','diagnum':'A B'}],'ecu_info':[{'ecu':'CEM','diagnum':'C D','variant_id':'A B','ecu_address':'80'}],'configs':[{'variant_id':'529','config_id':'1','comm_address':'50'}]}
        self.assertEqual(identity_rows(d)[0]['state'],'VIDA catalog substitution — hold')
    def test_followup_parse_and_hash(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'f.zip';files={n+'.txt':b'' for n in FILES};files['status_identifiers.txt']=('%11d %12d %12d %10d %-100s %-250s\n'%(123,30,1,0,'Test is running now','No')).encode();# exact original width uses first 4 numeric fields 48 chars
            files['status_identifiers.txt']=('        123          30           1           0 '+'Test is running now'.ljust(100)+' '+'No'.ljust(250)+'\n').encode()
            files['fault_counters.txt']=('        123          30 '+'FC1'.ljust(100)+' '+'0'.rjust(11)+' '+'0'.rjust(11)+'\n').encode();files['readout_check.txt']=b'30 379 2026-11-28 12:28:03.677\n'
            m={'format':'xc90-sql-followup-1','sha256':{n:hashlib.sha256(b).hexdigest() for n,b in files.items()},'status':[{'query':n[:-4],'status':'ok','bytes':len(b)} for n,b in files.items()]}
            with zipfile.ZipFile(p,'w') as z:
                for n,b in files.items():z.writestr(n,b)
                z.writestr('manifest.json',json.dumps(m))
            _,f=read_followup(p);self.assertEqual(f['status_identifiers'][0]['name'],'Test is running now');self.assertEqual(f['fault_counters'][0]['counter_name'],'FC1')
            m['sha256']['fault_counters.txt']='0'*64
            with zipfile.ZipFile(p,'w') as z:
                for n,b in files.items():z.writestr(n,b)
                z.writestr('manifest.json',json.dumps(m))
            with self.assertRaises(ValueError):read_followup(p)
