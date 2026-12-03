"""Offline checks of health logic, no simulated J2534 adapter."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from mongoose_j2534 import health as h

NODE='/dev/ttyACM0'
def sample():
    return {'devices':[{'usb_path':'1-1','usb_id':'18e1:0104','revision':'0100','busnum':'1','devnum':'2',
                        'ports':[{'node':NODE,'character_device':True,'access':True,'rdev':123,'driver':'cdc_acm','udev':{'ID_MM_DEVICE_IGNORE':'1'}}]}], 'unsupported_vendor_devices':[]}

class HealthTests(unittest.TestCase):
    def test_empty(self): self.assertEqual(h.select({'devices':[]})[1],'no_device')
    def test_wrong_node(self): self.assertEqual(h.select(sample(),'/dev/ttyACM9')[1],'no_tty')
    def test_select(self): self.assertIsNone(h.select(sample(),NODE)[1])
    def test_ambiguous(self):
        data=sample(); second=copy.deepcopy(data['devices'][0]); second['ports'][0]['node']='/dev/ttyACM1'; data['devices'].append(second)
        self.assertEqual(h.select(data)[1],'ambiguous'); self.assertIsNone(h.select(data,NODE)[1])
    def test_no_access(self):
        data=sample(); data['devices'][0]['ports'][0]['access']=False; self.assertEqual(h.select(data)[1],'access')
    def test_regular_file_rejected(self):
        data=sample(); data['devices'][0]['ports'][0]['character_device']=False; self.assertEqual(h.select(data)[1],'access')
    def test_missing_udev(self):
        data=sample(); data['devices'][0]['ports'][0]['udev']=None
        self.assertEqual(h.assess({'usb':data,'library':{'ok':True}})[1]['code'],'udev')
    def test_wrong_driver(self):
        data=sample(); data['devices'][0]['ports'][0]['driver']='other'
        self.assertEqual(h.assess({'usb':data,'library':{'ok':True}})[1]['code'],'no_tty')
    def test_library_fail(self): self.assertEqual(h.assess({'usb':sample(),'library':{'ok':False}})[1]['code'],'library')
    def test_busy(self):
        with patch.object(h,'visible_holders',return_value=[123]):
            self.assertEqual(h.assess({'usb':sample(),'library':{'ok':True}})[1]['code'],'busy')
    def test_reenumeration(self):
        data=sample(); sig=h.signature(data); data['devices'][0]['devnum']='3'; self.assertNotEqual(sig,h.signature(data))
    def test_permission_change(self):
        data=sample(); sig=h.signature(data); data['devices'][0]['ports'][0]['access']=False; self.assertNotEqual(sig,h.signature(data))
    def test_timing(self):
        cycles=[{'steps':[{'operation':'open','ok':True,'ms':i},{'operation':'version','ok':False,'ms':9}]} for i in (1,3,5)]
        self.assertEqual(h.summarize(cycles),{'open':{'samples':3,'min_ms':1,'median_ms':3,'max_ms':5}})
    def test_missing_library_actual_child(self):
        result=h.isolated('/nonexistent/libmongoose_j2534.so',deadline=5)
        self.assertFalse(result['ok']); self.assertEqual(result['steps'][0]['operation'],'library')
    def test_timeout(self):
        with patch.object(h.subprocess,'run',side_effect=subprocess.TimeoutExpired('test',1)):
            self.assertEqual(h.isolated('/x')['problem']['code'],'timeout')
    def test_crash(self):
        with patch.object(h.subprocess,'run',return_value=subprocess.CompletedProcess([], -11,'','')):
            self.assertEqual(h.isolated('/x')['problem']['code'],'worker_failed')
    def test_bench_stops_after_failed_worker(self):
        r={'usb':sample(),'library':{'ok':True}}
        with patch.object(h.os,'geteuid',return_value=1000),patch.object(h,'visible_holders',return_value=[]),patch.object(h,'inventory',return_value=sample()),patch.object(h,'isolated',return_value={'ok':False}) as run:
            self.assertFalse(h.bench(r,'/x',NODE,5,5)); self.assertEqual(run.call_count,1)
    def test_bench_stops_on_usb_change(self):
        r={'usb':sample(),'library':{'ok':True}}; changed=sample(); changed['devices'][0]['devnum']='9'
        with patch.object(h.os,'geteuid',return_value=1000),patch.object(h,'visible_holders',return_value=[]),patch.object(h,'inventory',return_value=changed),patch.object(h,'isolated') as run:
            self.assertFalse(h.bench(r,'/x',NODE,5,5)); run.assert_not_called(); self.assertEqual(r['problem']['code'],'changed')
    def test_bench_root_refused(self):
        with patch.object(h.os,'geteuid',return_value=0),patch.object(h,'visible_holders',return_value=[]):
            r={'usb':sample(),'library':{'ok':True}}; self.assertFalse(h.bench(r,'/x',NODE,1,5)); self.assertEqual(r['problem']['code'],'root')
    def cli(self,*args): return subprocess.run([sys.executable,'-m','mongoose_j2534.health',*args],capture_output=True,text=True)
    def test_ack_required(self): self.assertEqual(self.cli('bench','--node',NODE).returncode,2)
    def test_worker_ack_required(self): self.assertEqual(self.cli('_worker','--node',NODE).returncode,2)
    def test_bounds(self): self.assertEqual(self.cli('bench','--node',NODE,'--adapter-only','--cycles','6').returncode,2)
    def test_report_missing_library(self):
        p=self.cli('--library','/nonexistent/libmongoose_j2534.so','report'); self.assertEqual(p.returncode,1); report=json.loads(p.stdout); self.assertFalse(report['can_channel_opened']); self.assertEqual(report['problem']['code'],'library')
    def test_worker_ignores_package_in_cwd(self):
        # A mongoose_j2534 package in the caller's working directory must not replace the SDK in the worker.
        with tempfile.TemporaryDirectory() as tmp:
            planted=Path(tmp)/'mongoose_j2534'; planted.mkdir()
            (planted/'__init__.py').write_text('')
            (planted/'health.py').write_text('import json\nprint(json.dumps({"ok":True,"planted":True}))\n')
            old=Path.cwd()
            try:
                import os; os.chdir(tmp)
                result=h.isolated('/nonexistent/libmongoose_j2534.so',deadline=10)
            finally: os.chdir(old)
        self.assertNotIn('planted',result); self.assertFalse(result['ok'])
        self.assertEqual(result['steps'][0]['operation'],'library')
    def test_worker_ignores_package_on_pythonpath(self):
        with tempfile.TemporaryDirectory() as tmp:
            planted=Path(tmp)/'mongoose_j2534'; planted.mkdir()
            (planted/'__init__.py').write_text('')
            (planted/'health.py').write_text('import json\nprint(json.dumps({"ok":True,"planted":True}))\n')
            with patch.dict(h.os.environ,{'PYTHONPATH':tmp}):
                result=h.isolated('/nonexistent/libmongoose_j2534.so',deadline=10)
        self.assertNotIn('planted',result); self.assertEqual(result['steps'][0]['operation'],'library')
    def test_worker_command_is_isolated(self):
        args=h.worker_command('/x.so','/dev/ttyACM0')
        self.assertEqual(args[1:3],['-I','-c']); self.assertEqual(args[4],h.PACKAGE_ROOT)
        args=h.worker_command('/x.so','/dev/ttyACM0',['1-1'])
        self.assertEqual(args[-5:],['--node','/dev/ttyACM0','--adapter-only','--expect-identity','["1-1"]'])
    def test_loader_environment_names_only(self):
        with patch.dict(h.os.environ,{'LD_PRELOAD':'/secret/path/lib.so'},clear=False):
            env=h.loader_environment()
        self.assertIn('LD_PRELOAD',env['set']); self.assertNotIn('/secret',json.dumps(env))
    def test_library_hash_reported(self):
        with tempfile.NamedTemporaryFile() as f:
            f.write(b'abc'); f.flush()
            self.assertEqual(h.file_sha256(f.name),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
    def test_acceptance_installed_clean(self):
        r=h.acceptance(env={},package_root=h.installed_sdk_root(),isolated_parent=True)
        self.assertEqual((r['eligible'],r['reasons']),(True,[]))
    def test_acceptance_flags_development_sdk(self):
        r=h.acceptance(env={},package_root='/home/me/src/cachyos-driver',isolated_parent=True)
        self.assertFalse(r['eligible']); self.assertIn('not the installed package copy',r['reasons'][0])
    def test_acceptance_flags_python_overrides_in_parent(self):
        r=h.acceptance(env={'PYTHONPATH':'/x'},package_root=h.installed_sdk_root(),isolated_parent=False)
        self.assertFalse(r['eligible']); self.assertIn('PYTHONPATH',r['reasons'][0])
        r=h.acceptance(env={'PYTHONPATH':'/x'},package_root=h.installed_sdk_root(),isolated_parent=True)
        self.assertTrue(r['eligible'])  # an isolated parent ignored it
    def test_acceptance_never_trusts_loader_overrides(self):
        for var in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):
            with self.subTest(var=var):
                r=h.acceptance(env={var:'/secret/x.so'},package_root=h.installed_sdk_root(),isolated_parent=True)
                self.assertFalse(r['eligible']); self.assertIn(var,r['reasons'][0]); self.assertNotIn('/secret',json.dumps(r))
    def test_report_contains_acceptance(self):
        p=self.cli('--library','/nonexistent/libmongoose_j2534.so','report'); report=json.loads(p.stdout)
        a=report['acceptance']  # development run from the source tree: never an acceptance pass
        self.assertEqual((a['passed'],a['outcome'],a['provenance']['mode']),(False,'development_only','development'))
        self.assertFalse(a['environment']['eligible']); self.assertFalse(a['provenance']['eligible'])
    # GPT-MJ-04 / MJ-11: the worker opens only the adapter the parent selected.
    def stub_driver(self):
        calls=[]
        class Stub:
            is_open=False
            def __init__(self, library): self.library=library
            def open(self, selector): calls.append(('open',selector)); Stub.is_open=True
            def read_version(self): calls.append(('version',)); return __import__('mongoose_j2534').Version('1.1.16.0','x','04.04')
            def read_battery_mv(self): calls.append(('vbatt',)); return 0
            def close(self): calls.append(('close',)); Stub.is_open=False
        return Stub, calls
    def run_worker(self, inventories, expected):
        Stub, calls=self.stub_driver(); snapshots=iter(inventories)
        with patch.object(h,'Driver',Stub), patch.object(h,'file_sha256',return_value='0'*64), \
             patch.object(h.os,'geteuid',return_value=1000), patch.object(h,'visible_holders',return_value=[]), \
             patch.object(h,'inventory',side_effect=lambda *a, **k: next(snapshots)):
            return h.worker('/x.so',NODE,expected), calls
    def changed(self, **port):
        data=sample(); data['devices'][0]['ports'][0].update(port); return data
    def test_worker_requires_expected_identity(self):
        out,calls=self.run_worker([sample()]*3, None)
        self.assertFalse(out['ok']); self.assertNotIn('open',[c[0] for c in calls])
    def test_worker_opens_only_the_expected_adapter(self):
        expected=h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0]))
        out,calls=self.run_worker([sample()]*3, expected)
        self.assertTrue(out['ok'],out); self.assertEqual([c[0] for c in calls],['open','version','vbatt','close'])
    def test_worker_refuses_reenumerated_adapter(self):
        expected=h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0]))
        reenum=sample(); reenum['devices'][0]['devnum']='7'  # same node and rdev, new USB device number
        for snapshots in ([reenum]*3, [sample(), reenum, reenum]):  # at revalidation, or just before open
            with self.subTest(at=len([x for x in snapshots if x is reenum])):
                out,calls=self.run_worker(snapshots, expected)
                self.assertFalse(out['ok']); self.assertEqual(out['problem']['code'],'changed')
                self.assertEqual(calls,[])
    def test_worker_detects_change_after_open_and_closes(self):
        expected=h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0]))
        out,calls=self.run_worker([sample(), sample(), self.changed(rdev=999)], expected)
        self.assertFalse(out['ok']); self.assertEqual(out['problem']['code'],'changed')
        self.assertEqual([c[0] for c in calls],['open','close'])  # no further adapter commands
    def test_identity_covers_ownership_and_access(self):
        base=h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0]))
        for port in ({'owner':[0,0,0o600]},{'access':False},{'rdev':124},{'driver':'other'}):
            with self.subTest(port=port):
                d=self.changed(**port); self.assertNotEqual(h.identity_key((d['devices'][0],d['devices'][0]['ports'][0])),base)
    def test_worker_refuses_second_adapter_on_node(self):
        expected=h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0]))
        other=sample(); other['devices'][0]['usb_path']='3-2'  # a different adapter now owns the node
        out,calls=self.run_worker([other]*3, expected)
        self.assertEqual(out['problem']['code'],'changed'); self.assertEqual(calls,[])
    def test_bench_passes_identity_to_worker(self):
        r={'usb':sample(),'library':{'ok':True}}
        with patch.object(h.os,'geteuid',return_value=1000),patch.object(h,'visible_holders',return_value=[]),patch.object(h,'inventory',return_value=sample()),patch.object(h,'isolated',return_value={'ok':True,'steps':[]}) as run:
            self.assertTrue(h.bench(r,'/x',NODE,1,5))
        self.assertEqual(run.call_args.args[3],h.identity_key((sample()['devices'][0],sample()['devices'][0]['ports'][0])))
    def test_worker_cli_without_identity_never_opens(self):
        p=self.cli('_worker','--node',NODE,'--adapter-only'); out=json.loads(p.stdout)
        self.assertFalse(out['ok']); self.assertNotIn('open',[s['operation'] for s in out['steps']])
    def test_inventory_regular_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); usb=root/'sys/bus/usb/devices/1-1'; usb.mkdir(parents=True); (usb/'idVendor').write_text('18e1'); (usb/'idProduct').write_text('0104'); interface=usb/'1-1:1.0'; interface.mkdir(); tty=root/'sys/class/tty/ttyACM0'; tty.mkdir(parents=True); (tty/'device').symlink_to(interface); dev=root/'dev'; dev.mkdir(); (dev/'ttyACM0').touch()
            found=h.inventory(root/'sys',dev,inspect_udev=False); self.assertFalse(found['devices'][0]['ports'][0]['character_device'])

if __name__=='__main__': unittest.main()
