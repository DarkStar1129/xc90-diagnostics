import csv,io,json,tempfile,unittest,zipfile
from pathlib import Path
try:
    from xc90 import postdrive as p, export_association as a
except ImportError:
    import postdrive as p,export_association as a

VIN='TEST1234567890123'
def fixture(day=1,code=True,volts=12.6,vin=VIN):
    start='2026-01-%02dT00:00:00+00:00'%day;end='2026-01-%02dT00:01:00+00:00'%day
    def row(pid,value,unit,n):return dict(time_utc=start,source='hardware',address='18DAF110',pid=pid,name=pid,value=value,unit=unit,elapsed_s=0,recording_id=None,sequence=n)
    samples=[row('0C',0,'rpm',1),row('0D',0,'km/h',2),row('42',volts,'V',3)]
    def op(target,name,responses):return dict(target=target,operation=name,source='hardware',status='read complete',time_utc=start,responses=responses)
    def response(target,request,b,status='decoded'):return dict(response_id='18DAF1'+target,request=request,response=b.hex(),status=status,time_utc=start)
    ops=[]
    for target,ids in p.IDENTITIES.items():
        ops.append(op(target,'Identification',[response(target,'22'+did,bytes.fromhex('62'+did)+text.encode().ljust(24,b'\0')) for did,text in ids.items()]))
    for mask,name in [('0C','ECM fault codes'),('2E','ECM broader faults')]:
        ops.append(op('10',name,[response('10','1902'+mask,b'\x59\x02\xfe'+(bytes.fromhex('c120876c') if code else b''))]))
    ops.append(op('18','TCM oil candidate (raw)',[response('18','22D904',bytes.fromhex('62d904003c'),'raw reply captured')]))
    return dict(application='XC90 Workbench',source='hardware',version='synthetic',started_utc=start,exported_utc=end,vins={'18DAF110':vin},samples=samples,volvo_diagnostics=ops,adapter_voltage_samples=[dict(time_utc=start,source='hardware',unit='V',status='sampled',value=volts)])
def raw(d):return json.dumps(d).encode()
def make_csv(d,n=2):
    f=io.StringIO(newline='');w=csv.DictWriter(f,fieldnames=a.FIELDS);w.writeheader();w.writerows(d['samples'][:n]);return f.getvalue().encode()
def capture(path,d):
    with zipfile.ZipFile(path,'w') as z:
        for name,data in [('session.json',{'started':d['started_utc'],'test_context':{'application':'Workbench'}}),('summary.json',{'ended':d['exported_utc']}),('checkpoints/0001.json',{'files':[]})]:z.writestr(name,json.dumps(data))

class Postdrive(unittest.TestCase):
    def test_voltage_identity_and_warm_tcm(self):
        d=fixture(volts=11.8);r=p.summarize(raw(d));self.assertEqual(r['tcm_temperature_c']['last'],60);self.assertFalse(r['live_authorized']);self.assertEqual(len(r['recorded_preflight_blockers']),2)
        d['volvo_diagnostics'][1]['responses'][1]['response']='62f188'+'31'*24;self.assertIsNone(p.summarize(raw(d))['tcm_temperature_c'])
    def test_reappearance_and_missing_reads(self):
        with tempfile.TemporaryDirectory() as td:
            paths=[]
            for i,c in enumerate([True,False,True],1):
                f=Path(td)/('%d.json'%i);f.write_bytes(raw(fixture(i,c)));paths.append(f)
            r=p.compare(paths);self.assertTrue(all(h['reappearance_observed'] for h in r['fault_history']));self.assertEqual(r['fault_history'][0]['states'],['present','not observed','present'])
            d=fixture(2,False);d['volvo_diagnostics'][2]['responses']=[];d['volvo_diagnostics'][3]['responses']=[];paths[1].write_bytes(raw(d));r=p.compare(paths);self.assertFalse(any(h['reappearance_observed'] for h in r['fault_history']));self.assertEqual(r['fault_history'][0]['states'][1],'unknown')
            d['vins']['18DAF110']='TEST1234567890124';paths[1].write_bytes(raw(d));self.assertRaises(ValueError,p.compare,paths)
    def test_latest_invalid_and_simulated(self):
        d=fixture();op=dict(d['volvo_diagnostics'][2],status='failed',responses=[]);d['volvo_diagnostics'].append(op)
        self.assertIsNone(p.summarize(raw(d))['fault_scopes']['ECM/0C']['last']);d['source']='simulation';self.assertRaises(ValueError,p.summarize,raw(d))
    def test_wrong_response_and_mask(self):
        for b in (b'\x59\x02\x01',b'\x59\x02\xfe\x00',bytes.fromhex('5902fec1208700')):self.assertIsNone(p.parse_fault(b,'0C'))
    def test_association_roundtrip_and_refusals(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);d=fixture();cap=root/'capture.zip';capture(cap,d);j=root/'XC90-20260101-000100.json';c=root/'XC90-20260101-000030.csv';j.write_bytes(raw(d));c.write_bytes(make_csv(d));out=root/'out.zip'
            r=a.create(cap,out,folder=root);self.assertEqual(r['csv_samples_matched'],2);self.assertEqual(r['json_only_samples'],1);self.assertEqual(a.inspect(out),r)
            with self.assertRaises(FileExistsError):a.create(cap,out,folder=root)
            other=root/'XC90-20260101-000031.csv';other.write_bytes(c.read_bytes());self.assertRaises(ValueError,a.create,cap,root/'ambiguous.zip',root);other.unlink()
            c.write_bytes(c.read_bytes().replace(b',rpm,',b',V,'));self.assertRaises(ValueError,a.create,cap,root/'bad.zip',None,j,c);self.assertFalse((root/'bad.zip').exists())
            with zipfile.ZipFile(out) as z,zipfile.ZipFile(root/'tamper.zip','w') as dest:
                for n in z.namelist():dest.writestr(n,z.read(n)+(b' ' if n=='workbench.csv' else b''))
            self.assertRaises(ValueError,a.inspect,root/'tamper.zip')
    def test_containment_and_duplicate_csv(self):
        d=fixture();rows={r['sequence']:r for r in d['samples']};c=make_csv(d,1);self.assertRaises(ValueError,a.csv_match,c+c.splitlines(keepends=True)[1],rows)
        self.assertRaises(ValueError,a.json_info,raw(d),{'started':'2026-01-02T00:00:00+00:00','ended':'2026-01-02T00:01:00+00:00'})

class MaintenanceAssociation(unittest.TestCase):
    def test_explicit_link_and_no_mutation_on_review(self):
        import hashlib,sqlite3
        from xc90 import maintenance,postdrive_ui as ui
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);db=root/'research.sqlite3';f=root/'record.json';f.write_bytes(raw(fixture()));r=p.compare([f]);self.assertEqual(ui.history(db),[]);self.assertFalse(db.exists())
            job=maintenance.save_job(db,{'title':'Charging diagnosis','status':'Planned'});self.assertRaises(ValueError,ui.link,db,job,[f],r);ui.link(db,job,[f],r,True)
            self.assertEqual(maintenance.jobs(db)[0]['status'],'Planned');h=hashlib.sha256(db.read_bytes()).hexdigest();self.assertEqual(len(ui.history(db)),1);self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(),h)
            self.assertRaises(sqlite3.IntegrityError,ui.link,db,job,[f],r,True)
