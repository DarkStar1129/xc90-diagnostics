#!/usr/bin/env python3
"""Offline, allowlisted, deterministic release builder. Never imports vehicle code."""
import argparse
import ast
import hashlib
import fnmatch
import sys
import json
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
LAYOUT = 'tools/release/layout.json'
ROLES = {'workbench': 'workbench', 'collector': 'data-collector'}
GENERATED = {'SHARED_MODULES.json', 'MANIFEST.sha256'}
LIMIT = 4 * 1024 * 1024
TOTAL_LIMIT = 32 * 1024 * 1024
STAMP = (2000, 1, 1, 0, 0, 0)
# Pin the protected-file inventory as well as its recorded hashes. Changing it
# requires a separately reviewed builder/layout change; this is not a signature.
PROTECTED = {'j2534.py','body_live.py','active_service.py','volvo.py','volvo_uds.py',
             'transport_replay.py','trace_index.py','ecm_service_candidate.py',
             'service_interlock.py','session.py','obd.py','tcm_recording.py',
             'tcm_parameters.py','body.py','service_operations.py'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('Duplicate JSON key')
        result[k] = v
    return result


def json_bytes(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode('utf-8')


def safe_relative(name):
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError('Invalid relative path')
    p = PurePosixPath(name)
    if p.is_absolute() or p.as_posix() != name or any(
            s in ('.', '..') or not re.fullmatch(r'[A-Za-z0-9_.-]+', s)
            or s.endswith('.') or s.split('.')[0].upper() in
            {'CON','PRN','AUX','NUL', *('COM'+str(i) for i in range(1,10)),
             *('LPT'+str(i) for i in range(1,10))} for s in p.parts):
        raise ValueError('Invalid relative path: ' + name)
    if any(s.casefold() in {'private', '.git', '__pycache__', '.venv', 'venv'} for s in p.parts):
        raise ValueError('Private or generated runtime directory is not a release input')
    return p


def safe_path(root, rel, missing=False):
    p = Path(root)
    for node in [p] + [p.joinpath(*safe_relative(rel).parts[:i])
                         for i in range(1, len(safe_relative(rel).parts)+1)]:
        try:
            s = node.lstat()
        except FileNotFoundError:
            if missing and node == p / rel:
                continue
            raise
        if stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400):
            raise ValueError('Symlink or reparse point refused: ' + rel)
        if node != p / rel and not stat.S_ISDIR(s.st_mode):
            raise ValueError('Non-directory parent: ' + rel)
    return p / rel


def read(root, rel):
    p = safe_path(root, rel)
    if not p.is_file():
        raise ValueError('Not a regular release file: ' + rel)
    with p.open('rb') as stream:
        data = stream.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError('Oversized release file: ' + rel)
    return data


def load_layout(root):
    layout = json.loads(read(root, LAYOUT).decode('utf-8'), object_pairs_hook=unique)
    if set(layout) != {'format','shared','divergent','protected_sha256','packages'} or layout['format'] != 'xc90-release-layout-1':
        raise ValueError('Invalid release layout')
    if set(layout['packages']) != set(ROLES) or layout['divergent'] != ['body_variants.py','readout_diff.py','service_bundle.py']:
        raise ValueError('Unexpected roles or divergent modules')
    for role, pkg in layout['packages'].items():
        version = pkg['version']
        if set(pkg) != {'directory','version','archive','prefix','files','excluded'} or pkg['directory'] != ROLES[role] or not re.fullmatch(r'\d+\.\d+\.\d+(?:\.\d+)?',version):
            raise ValueError('Invalid package metadata')
        expected = ('XC90-Workbench-'+version, 'XC90-Workbench-'+version+'-Windows10.zip') if role=='workbench' else ('XC90-Diagnostic-Data-Collector-'+version,'XC90-Diagnostic-Data-Collector-v'+version+'.zip')
        if (pkg['prefix'],pkg['archive']) != expected:
            raise ValueError('Invalid archive naming')
        files = pkg['files']
        if files != sorted(files) or len({s.casefold() for s in files}) != len(files) or not GENERATED <= set(files):
            raise ValueError('Invalid file inventory')
        patterns = pkg['excluded']
        if not isinstance(patterns,list) or len(set(patterns))!=len(patterns):
            raise ValueError('Invalid exclusion list')
        for pattern in patterns:
            if not isinstance(pattern,str) or not re.fullmatch(r'[A-Za-z0-9_.*?/-]+',pattern) or any(part in ('','.','..') for part in pattern.split('/')):
                raise ValueError('Invalid exclusion pattern')
        for name in files:
            p = safe_relative(name)
            if p.suffix.lower() not in {'.py','.json','.md','.txt','.bat','.ps1','.sha256','.csv','.ini','.xml','.html','.svg','.yml','.yaml'}:
                raise ValueError('Unapproved release file type: '+name)
    if not layout['shared'] or set(layout['shared']) & set(layout['divergent']):
        raise ValueError('Invalid shared mapping')
    for name, paths in layout['shared'].items():
        if not re.fullmatch(r'[A-Za-z0-9_]+\.py',name) or set(paths) != {'source','workbench','collector'}:
            raise ValueError('Invalid shared file mapping')
        expected_source = 'shared_core/'+('tests/' if name.startswith('test_') else 'modules/')+name
        expected_wb = name if name in ('runtime_preflight.py','shared_integrity.py') else ('tests/' if name.startswith('test_') else 'xc90/')+name
        if paths != {'source':expected_source,'workbench':expected_wb,'collector':name}:
            raise ValueError('Unexpected shared mapping: '+name)
        for role in ROLES:
            if paths[role] not in layout['packages'][role]['files']:
                raise ValueError('Shared file not in inventory: '+name)
    required = {'workbench/xc90/'+name for name in PROTECTED}
    required |= {'data-collector/trace_index.py', 'shared_core/modules/trace_index.py'}
    included = {pkg['directory']+'/'+p for pkg in layout['packages'].values() for p in pkg['files']}
    included |= {paths['source'] for paths in layout['shared'].values()}
    if set(layout['protected_sha256']) != required or not required <= included:
        raise ValueError('Protected inventory mismatch')
    for rel,h in layout['protected_sha256'].items():
        if not re.fullmatch('[0-9a-f]{64}',h) or digest(read(root,rel)) != h:
            raise ValueError('Protected source hash mismatch: '+rel)
    return layout


def declared_version(data):
    tree = ast.parse(data.decode('utf-8'))
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VERSION' for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('No literal VERSION constant')


def verify_inventory(root, layout):
    """Refuse unexpected files, including source/test files; exclusions explicit."""
    for pkg in layout['packages'].values():
        base = safe_path(root, pkg['directory'])
        known = set(pkg['files'])
        for folder, dirs, files in os.walk(base, followlinks=False):
            for name in dirs + files:
                p = Path(folder)/name
                rel = p.relative_to(base).as_posix()
                st = p.lstat()
                if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0) & getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400):
                    raise ValueError('Symlink or reparse point refused: '+rel)
                if name in files and rel not in known and not any(fnmatch.fnmatchcase(rel,pat) for pat in pkg['excluded']):
                    raise ValueError('Unlisted release file: '+pkg['directory']+'/'+rel)
    canonical = {m['source'] for m in layout['shared'].values()}
    for folder in ('shared_core/modules','shared_core/tests'):
        for p in (Path(root)/folder).iterdir():
            if p.name == '__pycache__' and p.is_dir() and not p.is_symlink():
                continue
            if p.relative_to(root).as_posix() not in canonical:
                raise ValueError('Unlisted canonical file: '+p.name)


def prepare(root, layout):
    """Read only allowlisted files, generate expected mirrors and manifests."""
    verify_inventory(root,layout)
    sources = {name:read(root,m['source']) for name,m in layout['shared'].items()}
    contract = json_bytes({'format':'xc90-shared-modules-1','divergent':layout['divergent'],
                           'sha256':{name:digest(raw) for name,raw in sources.items()}})
    # Cross-check layout against the runtime verifier's literal declarations,
    # without importing or executing application source.
    decl = {}
    for node in ast.parse(sources['shared_integrity.py'].decode('utf-8')).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in {'MODULES','DIVERGENT','ROOT_MODULES'}:
            decl[node.targets[0].id] = ast.literal_eval(node.value)
    if set(decl.get('MODULES',())) != set(sources) or list(decl.get('DIVERGENT',())) != layout['divergent'] or set(decl.get('ROOT_MODULES',())) != {'runtime_preflight.py','shared_integrity.py'}:
        raise ValueError('Layout does not match runtime verifier declarations')
    packages = {}
    for role,pkg in layout['packages'].items():
        mapped = {paths[role]:sources[name] for name,paths in layout['shared'].items()}
        files = {}
        for path in pkg['files']:
            if path not in GENERATED:
                files[path] = mapped[path] if path in mapped else read(root,pkg['directory']+'/'+path)
        ver_file = 'xc90/__init__.py' if role=='workbench' else 'collector.py'
        if declared_version(files[ver_file]) != pkg['version']:
            raise ValueError('Version mismatch: '+role)
        files['SHARED_MODULES.json'] = contract
        files['MANIFEST.sha256'] = ''.join(digest(raw)+'  '+path+'\n' for path,raw in sorted(files.items())).encode('utf-8')
        if sum(map(len,files.values()))>TOTAL_LIMIT:
            raise ValueError('Release size limit exceeded')
        packages[role] = files
    return packages


def discrepancies(root, layout, packages):
    differences = []
    for role,pkg in layout['packages'].items():
        for path,raw in packages[role].items():
            rel = pkg['directory']+'/'+path
            try:
                if read(root,rel) != raw:
                    differences.append(rel)
            except FileNotFoundError:
                differences.append(rel)
    return differences


def atomic_write(path, data):
    mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o644
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.release-', delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data); f.flush(); os.fsync(f.fileno())
        except BaseException:
            f.close(); temp.unlink(); raise
    try:
        os.chmod(temp,mode)
        os.replace(temp,path)
    finally:
        if temp.exists(): temp.unlink()


def synchronize(root, layout, packages, discard_mirror_edits=False):
    differences = discrepancies(root,layout,packages)
    generated = {pkg['directory']+'/'+p for pkg in layout['packages'].values() for p in GENERATED}
    generated |= {ROLES[role]+'/'+m[role] for m in layout['shared'].values() for role in ROLES}
    if set(differences)-generated or set(differences)&set(layout['protected_sha256']):
        raise ValueError('Refusing to overwrite non-generated or protected source')
    # Preflight all paths before writing anything. Each file replacement is atomic;
    # the whole sync is not a transaction, so check again after any interruption.
    targets=[]
    if not discard_mirror_edits:
        for role,pkg in layout['packages'].items():
            contract=pkg['directory']+'/SHARED_MODULES.json'
            try:
                previous=json.loads(read(root,contract).decode('utf-8'),object_pairs_hook=unique)
                if not isinstance(previous,dict) or previous.get('format')!='xc90-shared-modules-1' or not isinstance(previous.get('sha256'),dict):
                    raise ValueError('Invalid contract')
            except (OSError,ValueError,UnicodeError) as exc:
                raise ValueError('Invalid generated contract '+contract+'; restore it from git or run sync --discard-mirror-edits after review') from exc
            for name,mapping in layout['shared'].items():
                rel=pkg['directory']+'/'+mapping[role]
                if rel not in differences: continue
                try: actual=digest(read(root,rel))
                except FileNotFoundError:
                    if name in previous['sha256']:
                        raise ValueError('Missing generated mirror: '+rel+'; use --discard-mirror-edits to restore')
                    continue
                if actual!=previous['sha256'].get(name):
                    raise ValueError('Hand-edited generated mirror: '+rel+'; use --discard-mirror-edits only after review')
    for rel in differences:
        role=next(r for r,d in ROLES.items() if rel.startswith(d+'/'))
        path=safe_path(root,rel,missing=True)
        targets.append((path,packages[role][rel.split('/',1)[1]]))
    for path,data in targets:
        atomic_write(path,data)
    if discrepancies(root,layout,packages):
        raise ValueError('Post-sync verification failed')
    return differences


def write_zip(path, prefix, files):
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(files.items()):
            info=zipfile.ZipInfo(prefix+'/'+name,STAMP)
            info.create_system=3; info.external_attr=0o100644<<16
            info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(path) as z:
        expected=[prefix+'/'+name for name in sorted(files)]
        if z.namelist()!=expected or z.testzip() is not None or any(z.read(prefix+'/'+p)!=raw for p,raw in files.items()):
            raise ValueError('ZIP verification failed')


def build(root, layout, packages, output):
    verify_inventory(root,layout)
    if discrepancies(root,layout,packages):
        raise ValueError('Source/manifest drift: review and explicitly sync first')
    output=Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError('Output directory must not exist')
    if not output.parent.is_dir():
        raise ValueError('Output parent must exist')
    # Build in a new sibling directory, then publish both together.
    import shutil
    temp=Path(tempfile.mkdtemp(prefix='.xc90-build-',dir=output.parent))
    try:
        result={}
        for role,pkg in layout['packages'].items():
            target=temp/pkg['archive']; write_zip(target,pkg['prefix'],packages[role])
            result[pkg['archive']]=digest(target.read_bytes())
        (temp/'SHA256SUMS.txt').write_bytes(''.join(h+'  '+p+'\n' for p,h in sorted(result.items())).encode('utf-8'))
        if output.exists() or output.is_symlink(): raise ValueError('Output appeared during build')
        temp.rename(output)
        return result
    finally:
        if temp.exists(): shutil.rmtree(temp)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('check','sync','build'))
    parser.add_argument('--root',type=Path,default=ROOT,help='Development root (default: builder parent)')
    parser.add_argument('--output',type=Path,help='New output directory for build')
    parser.add_argument('--discard-mirror-edits',action='store_true',help='Explicitly replace hand-edited generated copies during sync')
    args=parser.parse_args(argv)
    try:
        layout=load_layout(args.root); packages=prepare(args.root,layout)
        if args.command=='check':
            diff=discrepancies(args.root,layout,packages)
            if diff: raise ValueError('Drift: '+', '.join(diff))
            print(json.dumps({'ok':True,'shared':len(layout['shared']),'protected':len(layout['protected_sha256']),'files':{r:len(f) for r,f in packages.items()}},sort_keys=True))
        elif args.command=='sync':
            print(json.dumps({'synced':synchronize(args.root,layout,packages,args.discard_mirror_edits)}))
        else:
            if args.output is None: raise ValueError('--output is required')
            print(json.dumps(build(args.root,layout,packages,args.output),sort_keys=True))
    except (OSError,ValueError,TypeError,KeyError,SyntaxError,zipfile.BadZipFile) as exc:
        print('Release refused: '+str(exc),file=sys.stderr);return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
