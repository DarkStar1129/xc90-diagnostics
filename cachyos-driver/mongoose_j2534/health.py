"""Adapter-only health checks. No CAN channels, no writes, no automatic recovery."""
import argparse
from dataclasses import asdict
import hashlib
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import statistics
import subprocess
import sys
import sysconfig
import time

from . import Driver, J2534Error, __version__
from .abi import SIGNATURES, validate_layout
from .core import DEFAULT_LIBRARY

EXPECTED = ('18e1', '0104')
UPSTREAM = 'd146b1ee52cb4dbd1c53301b9a4817f7364f2050'
GUIDANCE = {
    'no_device': 'Check USB connection, lsusb and adapter power requirements; do not force-bind another ID.',
    'no_tty': 'Check cdc_acm and kernel journal; do not broaden USB rules.',
    'ambiguous': 'Select a matching tty explicitly; disconnect other adapters if needed.',
    'access': 'Check local seat ACL and udev rules; do not run the SDK as root or chmod the port.',
    'library': 'Check package installation and trusted library path; rebuild against the pinned revision.',
    'udev': 'Check the matching udev rule, reload rules and replug before probing.',
    'root': 'Run as your normal desktop user; verify local seat permissions instead of using sudo.',
    'busy': 'Close VIDA, bridges and other serial clients before any active check.',
    'changed': 'USB identity changed; stop and inspect the cable/port. Do not automatically reconnect.',
    'timeout': 'Stop testing; native call exceeded its deadline. Unplug the adapter after the worker exits.',
    'worker_failed': 'Native worker failed or crashed. Inspect logs and unplug before further testing.',
}
STATUS_GUIDANCE = {1:'Operation unsupported by this driver.', 7:'Inspect native error and adapter power; no automatic retry.',
                   8:'Check USB connection and adapter power.', 9:'Adapter did not respond within native timeout; stop testing.',
                   14:'Close other adapter clients; do not override device locks.', 24:'Select one unambiguous adapter.',
                   26:'Device handle invalid; stop and inspect lifecycle.'}

def utc(): return datetime.now(timezone.utc).isoformat()

def read(path):
    try: return path.read_text().strip()
    except OSError: return None

def command(args, timeout=3):
    try:
        p = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired): return None

def udev_properties(node):
    raw = command(['udevadm','info','--query=property','--name',node])
    if raw is None: return None
    props = dict(line.split('=',1) for line in raw.splitlines() if '=' in line)
    return {k: props.get(k) for k in ('ID_MM_DEVICE_IGNORE','TAGS','CURRENT_TAGS','ID_USB_DRIVER')}

def inventory(sysroot=Path('/sys'), devroot=Path('/dev'), *, inspect_udev=True):
    devices, others = [], []
    for usb in sorted((sysroot/'bus/usb/devices').glob('*')):
        vid, pid = read(usb/'idVendor'), read(usb/'idProduct')
        if vid != EXPECTED[0]: continue
        item = {'usb_path':usb.name,'usb_id':f'{vid}:{pid}', 'revision':read(usb/'bcdDevice'),
                'speed_mbps':read(usb/'speed'), 'busnum':read(usb/'busnum'), 'devnum':read(usb/'devnum'),
                'product':read(usb/'product'), 'ports':[]}
        if pid != EXPECTED[1]: others.append(item); continue
        real = usb.resolve()
        for tty in sorted((sysroot/'class/tty').glob('ttyACM*')):
            link = tty/'device'
            if not link.exists(): continue
            parent = link.resolve()
            if real != parent and real not in parent.parents: continue
            node = devroot/tty.name
            try:
                st = node.stat(); char = stat.S_ISCHR(st.st_mode); rdev = st.st_rdev
                owner = [st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)]
            except OSError: char, rdev, owner = False, None, None
            item['ports'].append({'node':str(node), 'character_device':char, 'rdev':rdev, 'owner':owner,
                'access':char and os.access(node,os.R_OK|os.W_OK),
                'driver':(parent/'driver').resolve().name if (parent/'driver').exists() else None,
                'udev':udev_properties(str(node)) if char and inspect_udev else None})
        devices.append(item)
    return {'devices':devices,'unsupported_vendor_devices':others}

def select(snapshot, node=None):
    ports = [(d,p) for d in snapshot['devices'] for p in d['ports'] if node is None or p['node']==node]
    if not snapshot['devices']: return None, 'no_device'
    if not ports: return None, 'no_tty'
    if len(ports)!=1 or (node is None and len(snapshot['devices'])!=1): return None,'ambiguous'
    d,p = ports[0]
    if not p['character_device'] or not p['access']: return None,'access'
    return (d,p), None

def identity(pair):
    """What must not change between selection and use. devnum changes on every USB re-enumeration, so a
    replug, a reset or a different adapter on the same port or the same /dev/ttyACMn is detected even when
    the node name and rdev are reused. owner/mode and access catch permission changes. The serial is not
    part of it, to keep it out of argv and reports."""
    d,p=pair
    return (d['usb_path'],d['usb_id'],d['busnum'],d['devnum'],d['revision'],p['node'],p['rdev'],p['driver'],
            p.get('owner'),p['access'])

def identity_key(pair):
    """JSON-normal form, as passed to and compared in the worker."""
    return json.loads(json.dumps(identity(pair)))

def current_identity(node, expected):
    """Re-read sysfs now; return None if the selected adapter is still exactly the expected one."""
    pair, issue=select(inventory(inspect_udev=False),node)
    if issue: return issue
    if identity_key(pair)!=expected: return 'USB identity, node or ownership changed since selection'
    return None

def signature(snapshot):
    return sorted((identity((d,p))+(p['access'],) for d in snapshot['devices'] for p in d['ports']),key=repr), sorted((d['usb_path'],d['usb_id'],d['devnum']) for d in snapshot['devices'])

def visible_holders(node, procroot=Path('/proc')):
    """Best effort only: inaccessible processes and racing opens are not ruled out."""
    try: target=Path(node).stat().st_rdev
    except OSError: return []
    found=[]
    for proc in procroot.iterdir():
        if not proc.name.isdecimal(): continue
        try:
            for fd in (proc/'fd').iterdir():
                try: st=fd.stat()
                except OSError: continue
                if stat.S_ISCHR(st.st_mode) and st.st_rdev==target:
                    found.append(int(proc.name)); break
        except OSError: continue
    return sorted(found)


def problem(code): return {'code':code,'guidance':GUIDANCE.get(code,'Inspect report before continuing.')}

def worker(library, node=None, expected=None):
    """Run only inside the isolated child. Never opens a CAN channel. With a node, expected is the parent's
    identity_key for it; the worker refuses to open anything else and never switches to another adapter."""
    out={'ok':False,'steps':[]}; driver=None
    def step(name, fn):
        start=time.monotonic()
        try:
            value=fn(); out['steps'].append({'operation':name,'ok':True,'ms':round((time.monotonic()-start)*1000,2),'value':value}); return True
        except Exception as exc:
            error={'operation':name,'ok':False,'ms':round((time.monotonic()-start)*1000,2),'error':str(exc)[:500]}
            if isinstance(exc,J2534Error): error.update(status=exc.status,status_name=exc.status_name,guidance=STATUS_GUIDANCE.get(exc.status,'Inspect native error; stop testing.'))
            out['steps'].append(error); return False
    def load():
        nonlocal driver
        driver=Driver(library)
        return {'path':driver.library,'sha256':file_sha256(driver.library),'exports':len(SIGNATURES)}
    ok=step('library',load)
    if ok and node is not None:
        if os.geteuid()==0:
            out['problem']=problem('root'); return out
        if not isinstance(expected,list):
            out['steps'].append({'operation':'preflight','ok':False,'error':'Expected adapter identity required'}); return out
        # Revalidate inside the worker: same adapter, same node, same binding, rules and ownership.
        pair, issue=select(inventory(),node)
        if issue or pair[1]['driver']!='cdc_acm' or (pair[1]['udev'] or {}).get('ID_MM_DEVICE_IGNORE')!='1':
            out['steps'].append({'operation':'preflight','ok':False,'error':issue or 'Unexpected driver or missing ModemManager ignore rule'}); return out
        if identity_key(pair)!=expected:
            out.update(problem=problem('changed')); out['steps'].append({'operation':'identity','ok':False,'error':'Adapter differs from the one selected by the parent'}); return out
        holders=visible_holders(node)
        if holders:
            out.update(problem=problem('busy'),visible_holders=holders); return out
        # Last check immediately before open. A change between this check and the open(2) inside the native
        # library cannot be excluded from userspace; upstream re-checks VID/PID and takes flock+TIOCEXCL, and
        # the check after open below detects a re-enumeration that happened in between.
        changed=current_identity(node,expected)
        if changed:
            out.update(problem=problem('changed')); out['steps'].append({'operation':'identity','ok':False,'error':changed}); return out
        ok=step('open',lambda: (driver.open('tty:'+node),None)[1])
        try:
            if ok:
                changed=current_identity(node,expected)
                if changed:
                    out.update(problem=problem('changed')); ok=False
                    out['steps'].append({'operation':'identity_after_open','ok':False,'error':changed})
            if ok: ok=step('version',lambda:asdict(driver.read_version()))
            if ok: ok=step('battery_mv',driver.read_battery_mv)
        finally:
            if driver.is_open:
                closed=step('close',driver.close); ok=ok and closed
    out['ok']=ok
    return out

PACKAGE_ROOT=str(Path(__file__).resolve().parent.parent)
# Isolated mode (-I) ignores PYTHONPATH/PYTHONHOME/PYTHONSTARTUP, the user site directory and the current
# directory; the bootstrap then adds only the directory this SDK was imported from. The worker therefore
# runs the same SDK copy as the parent plus the interpreter's own standard library and site-packages.
WORKER_BOOTSTRAP=('import sys; sys.path.insert(0, sys.argv.pop(1)); '
                  'from mongoose_j2534.health import main; raise SystemExit(main(sys.argv[1:]))')
# Inherited, deliberately not removed (sanitizers and debuggers use them), but recorded: they change which
# native code the worker loads.
LOADER_VARIABLES=('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT','PYTHONPATH','PYTHONHOME')

def worker_command(library, node=None, expected=None):
    args=[sys.executable,'-I','-c',WORKER_BOOTSTRAP,PACKAGE_ROOT,'--library',library,'_worker']
    if node is not None: args.extend(['--node',node,'--adapter-only','--expect-identity',json.dumps(expected)])
    return args

def loader_environment():
    """Names only (values can hold private paths). PYTHON* variables are ignored by the worker."""
    return {'set':[k for k in LOADER_VARIABLES if os.environ.get(k)],
            'note':'LD_* variables are inherited by the worker and change native library loading.'}

PYTHON_IMPORT_VARIABLES=('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP','PYTHONUSERBASE')

def installed_sdk_root():
    """Where the package installs the SDK: the system purelib directory under /usr (see PKGBUILD)."""
    return str(Path(sysconfig.get_path('purelib', vars={'base':'/usr','platbase':'/usr'})).resolve())

def acceptance(env=None, package_root=PACKAGE_ROOT, isolated_parent=None):
    """Whether this run can count as acceptance evidence. Development runs still work; they are labelled."""
    env=os.environ if env is None else env
    isolated_parent=bool(sys.flags.isolated) if isolated_parent is None else isolated_parent
    reasons=[]
    if package_root!=installed_sdk_root():
        reasons.append('SDK is not the installed package copy: '+package_root)
    honoured=[k for k in PYTHON_IMPORT_VARIABLES if env.get(k)] if not isolated_parent else []
    if honoured: reasons.append('parent process honoured Python import overrides: '+', '.join(honoured))
    loaders=[k for k in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT') if env.get(k)]
    if loaders: reasons.append('native loader overrides are set (not trusted for acceptance): '+', '.join(loaders))
    return {'eligible':not reasons,'reasons':reasons,'sdk_root':package_root,'parent_isolated':isolated_parent}

def file_sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda: f.read(1<<16), b''): h.update(block)
    return h.hexdigest()

def isolated(library, node=None, deadline=45, expected=None):
    args=worker_command(library, node, expected)
    start=time.monotonic()
    try:
        p=subprocess.run(args,capture_output=True,text=True,errors='replace',timeout=deadline)
    except subprocess.TimeoutExpired: return {'ok':False,'problem':problem('timeout'),'elapsed_ms':round((time.monotonic()-start)*1000,2),'cleanup_confirmed':False}
    except OSError: return {'ok':False,'problem':problem('worker_failed'),'cleanup_confirmed':False}
    try:
        result=json.loads(p.stdout)
        if not isinstance(result,dict) or not isinstance(result.get('ok'),bool) or p.returncode not in (0,1) or (p.returncode==0)!=result['ok']: raise ValueError()
    except (ValueError,TypeError): return {'ok':False,'problem':problem('worker_failed'),'returncode':p.returncode,'cleanup_confirmed':False}
    result['elapsed_ms']=round((time.monotonic()-start)*1000,2)
    if node is not None: result['cleanup_confirmed']=any(s['operation']=='close' and s['ok'] for s in result.get('steps',[]))
    return result

def base_report(library):
    return {'schema':1,'sdk_version':__version__,'utc':utc(),'upstream_commit':UPSTREAM,
            'kernel':platform.release(),'architecture':platform.machine(),'python':platform.python_version(),
            'package':command(['pacman','-Q','mongoose-j2534-cachyos']),
            'tools':{n:shutil.which(n) is not None for n in ('mongoose-diag','mongoose-sdk','udevadm','lsusb','ip')},
            'abi':validate_layout(),'library':isolated(library,deadline=10), 'usb':inventory(),
            'loader_environment':loader_environment(),'acceptance':acceptance(),
            'vehicle_communication_tested':False,'can_channel_opened':False}

def assess(report,node=None):
    pair, issue=select(report['usb'],node)
    if not report['library']['ok']: return pair,problem('library')
    if issue: return pair,problem(issue)
    if pair[1]['driver']!='cdc_acm': return pair,problem('no_tty')
    if (pair[1]['udev'] or {}).get('ID_MM_DEVICE_IGNORE')!='1': return pair,problem('udev')
    report['visible_holders']=visible_holders(pair[1]['node'])
    report['holder_check_note']='Best effort; inaccessible processes and racing opens may be missed.'
    if report['visible_holders']: return pair,problem('busy')
    return pair,None

def summarize(cycles):
    timings={}
    for cycle in cycles:
        for s in cycle.get('steps',[]):
            if s['ok']: timings.setdefault(s['operation'],[]).append(s['ms'])
    return {k:{'samples':len(v),'min_ms':min(v),'median_ms':statistics.median(v),'max_ms':max(v)} for k,v in timings.items()}

def bench(report,library,node,cycles,deadline):
    pair,issue=assess(report,node)
    report['cycles']=[]
    if os.geteuid()==0: report['problem']=problem('root'); return False
    if issue: report['problem']=issue; return False
    initial=identity_key(pair)
    for i in range(cycles):
        now,issue=select(inventory(),node)
        if issue or identity_key(now)!=initial: report['problem']=problem('changed'); break
        result=isolated(library,node,deadline,initial); report['cycles'].append(result)
        if not result['ok']:
            if (result.get('problem') or {}).get('code')=='changed': report['problem']=problem('changed')
            break
        now,issue=select(inventory(),node)
        if issue or identity_key(now)!=initial: report['problem']=problem('changed'); break
        if i+1<cycles: time.sleep(1)
    report['timings']=summarize(report['cycles'])
    return len(report['cycles'])==cycles and all(c['ok'] for c in report['cycles']) and 'problem' not in report

def watch(seconds,interval):
    first=inventory(inspect_udev=False); previous=signature(first); events=[]; start=time.monotonic(); samples=1
    while time.monotonic()-start<seconds:
        time.sleep(min(interval,max(0,seconds-(time.monotonic()-start))))
        current=inventory(inspect_udev=False); sig=signature(current); samples+=1
        if sig!=previous:
            events.append({'elapsed_s':round(time.monotonic()-start,2),'snapshot':current}); previous=sig
    return {'schema':1,'sdk_version':__version__,'mode':'watch','utc':utc(),'initial':first,'changes':events,'samples':samples,
            'duration_s':round(time.monotonic()-start,2),'vehicle_communication_tested':False,'can_channel_opened':False,
            'ok':bool(first['devices']) and not events, 'note':'Polling can miss brief disconnects. No change is not proof of adapter health.'}

def bounded(low,high):
    def convert(s):
        n=int(s)
        if not low<=n<=high: raise argparse.ArgumentTypeError(f'Expected {low}..{high}')
        return n
    return convert

def node_arg(s):
    if not re.fullmatch(r'/dev/ttyACM[0-9]+',s): raise argparse.ArgumentTypeError('Use exact /dev/ttyACM<number> from report')
    return s

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--library',default=DEFAULT_LIBRARY)
    sub=p.add_subparsers(dest='mode',required=True)
    sub.add_parser('report',help='USB, permissions, udev, package, ABI and isolated export checks')
    b=sub.add_parser('bench',help='Explicit adapter-only open/version/voltage/close checks'); b.add_argument('--node',type=node_arg,required=True); b.add_argument('--adapter-only',action='store_true',required=True); b.add_argument('--cycles',type=bounded(1,5),default=1); b.add_argument('--deadline',type=bounded(5,120),default=45)
    w=sub.add_parser('watch',help='Poll USB metadata; never open adapter'); w.add_argument('--seconds',type=bounded(1,300),default=30); w.add_argument('--interval',type=bounded(1,10),default=1)
    child=sub.add_parser('_worker',help=argparse.SUPPRESS); child.add_argument('--node',type=node_arg); child.add_argument('--adapter-only',action='store_true'); child.add_argument('--expect-identity',type=json.loads)
    args=p.parse_args(argv)
    if args.mode=='_worker':
        if args.node and not args.adapter_only: p.error('Adapter-only acknowledgement required')
        result=worker(args.library,args.node,args.expect_identity)
    elif args.mode=='watch': result=watch(args.seconds,args.interval)
    else:
        result=base_report(args.library); result['mode']=args.mode
        if args.mode=='report':
            _,issue=assess(result); result['ok']=issue is None
            if issue: result['problem']=issue
        else: result['ok']=bench(result,args.library,args.node,args.cycles,args.deadline)
    print(json.dumps(result,indent=2)); return 0 if result['ok'] else 1

if __name__=='__main__': sys.exit(main())
