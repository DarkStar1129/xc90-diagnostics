"""XC90 Diagnostic Data Collector 0.7.4.1. Windows target Python 3.14 x64; standard library only."""
import argparse
import csv
from export_discovery import NAME as HARDWARE_EXPORT_NAME, valid_bytes, unsafe as unsafe_export_path
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import platform
import queue
import re
import stat
import struct
import subprocess
import sys
import threading
import time
import zipfile

VERSION = '0.7.4.1'
MB = 1024 * 1024
MAX_FILE = 32 * MB
MAX_TOTAL = 192 * MB
MAX_FILES = 2500
MAX_DIRS = 350
REPARSE = 0x400
TEXT = {'.log', '.txt', '.csv', '.json', '.jsonl', '.xml', '.trc', '.trace', '.htm', '.html'}
IMAGES = {'.png', '.jpg', '.jpeg', '.bmp'}
REPORTS = {'.xps', '.oxps'}
EXPORT_NAME = re.compile(r'^(?:XC90|SIMULATED)-\d{8}-\d{6}.*\.(?:json|csv)$', re.I)
SENSITIVE = re.compile(r'password|credential|cookie|token|secret|keyring|private.?key|license|licence', re.I)
HINT = re.compile(r'xc90|workbench|diagnostic|debug|trace|export|capture|scan|report|mongoose|monprojlr|j2534|log', re.I)
DRIVER_NAME = re.compile(r'^MonProJLR_.*\.txt$', re.I)
LOG = re.compile(r'\.(log|trace|trc)(\.\d+|\.old|\.bak)?$', re.I)


def now():
    return dt.datetime.now().astimezone().isoformat(timespec='seconds')


def file_timestamp(st, field):
    """Represent stat timestamps without platform-dependent C runtime conversions.

    Preserve the exact numeric value for session-window checks; an out-of-range
    calendar representation is explicitly unavailable, not a fabricated date.
    """
    ns = st.st_mtime_ns
    result = {field + '_ns': ns}
    try:
        epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
        result[field] = (epoch + dt.timedelta(microseconds=ns // 1000)).isoformat()
    except (OverflowError, ValueError):
        result[field] = None
        result[field + '_warning'] = 'File timestamp outside supported calendar range'
    return result


def jbytes(obj):
    return json.dumps(obj, ensure_ascii=True, indent=2).encode('utf-8')


def safe_name(name):
    return re.sub(r'[^A-Za-z0-9_.-]', '_', name)[:100] or 'file'


def is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & REPARSE)


def allowed(rel, kind):
    if any(SENSITIVE.search(p) for p in rel.parts):
        return False
    ext = rel.suffix.lower()
    if kind == 'driver-discovery':
        return bool(DRIVER_NAME.match(rel.name))
    if kind == 'workbench-exports':
        return bool(HARDWARE_EXPORT_NAME.fullmatch(rel.name))
    if kind in ('export-discovery','drive-exports'):
        return bool(EXPORT_NAME.fullmatch(rel.name))
    if kind == 'intake':
        return ext in TEXT | IMAGES | REPORTS or bool(LOG.search(rel.name))
    if kind == 'vida':
        return ext in TEXT or bool(LOG.search(rel.name))
    return bool(LOG.search(rel.name)) or (ext in TEXT and bool(HINT.search(str(rel))))


def walk(root, kind, excluded):
    """Yield file paths and recoverable errors; never follow junctions/symlinks."""
    todo = [(root, 0)]
    nd = nf = 0
    while todo:
        directory, depth = todo.pop()
        nd += 1
        if nd > MAX_DIRS:
            yield None, 'directory limit reached: ' + str(root)
            return
        try:
            if is_link(directory.lstat()):
                yield None, 'reparse/symlink skipped: ' + str(directory)
                continue
            with os.scandir(str(directory)) as it:
                for item in it:
                    p = Path(item.path)
                    if any(p == e or e in p.parents for e in excluded):
                        continue
                    if SENSITIVE.search(p.name):
                        continue
                    try:
                        st = item.stat(follow_symlinks=False)
                        if is_link(st):
                            continue
                        if stat.S_ISDIR(st.st_mode):
                            if kind not in ('drive-exports', 'workbench-exports') and (kind not in ('driver-discovery','export-discovery') or depth < 1):
                                todo.append((p, depth + 1))
                        elif stat.S_ISREG(st.st_mode):
                            nf += 1
                            if nf > MAX_FILES:
                                yield None, 'file limit reached: ' + str(root)
                                return
                            if allowed(p.relative_to(root), kind):
                                yield (p, st), None
                    except OSError as e:
                        yield None, '{}: {}'.format(p, e)
        except OSError as e:
            yield None, '{}: {}'.format(directory, e)


def environment():
    result = {'os': platform.platform(), 'python': sys.version,
              'process_bits': struct.calcsize('P') * 8, 'time': now(),
              'j2534_registry': [], 'registry_errors': []}
    if os.name != 'nt':
        result['registry_errors'].append('Not Windows; registry unavailable')
        return result
    import winreg
    for view, flag in [('32-bit', winreg.KEY_WOW64_32KEY), ('64-bit', winreg.KEY_WOW64_64KEY)]:
        for base in [r'SOFTWARE\PassThruSupport.04.04', r'SOFTWARE\PassThruSupport.05.00']:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base, 0, winreg.KEY_READ | flag) as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        name = winreg.EnumKey(key, i)
                        try:
                            with winreg.OpenKey(key, name) as sub:
                                values = {}
                                for field in ['Name', 'Vendor', 'FunctionLibrary', 'ConfigApplication', 'DeviceID', 'CAN', 'ISO15765', 'CAN_PS', 'ISO15765_PS']:
                                    try:
                                        val, _ = winreg.QueryValueEx(sub, field)
                                        if isinstance(val, (str, int, list)):
                                            values[field] = val
                                    except OSError:
                                        pass
                                result['j2534_registry'].append({'view': view, 'base': base, 'name': name, 'values': values})
                        except OSError as e:
                            result['registry_errors'].append(str(e))
            except OSError as e:
                result['registry_errors'].append('{} {}: {}'.format(view, base, e))
    return result


def default_roots(env):
    roots = []
    drive = os.environ.get('SystemDrive', 'C:') + '\\'
    if os.name == 'nt':
        roots.append(('driver-discovery', Path(drive) / 'DrewTech' / 'Logs'))
        for p in [Path(drive) / 'VIDA' / 'System' / 'Log', Path(drive) / 'VIDA' / 'Log']:
            roots.append(('vida', p))
        for var in ['ProgramData', 'LOCALAPPDATA', 'APPDATA', 'ProgramFiles(x86)', 'ProgramFiles']:
            if os.environ.get(var):
                for vendor in ['Drew Technologies, Inc', 'Drew Technologies', 'MongoosePro JLR']:
                    roots.append(('driver', Path(os.environ[var]) / vendor))
        for entry in env['j2534_registry']:
            dll = entry['values'].get('FunctionLibrary')
            if isinstance(dll, str) and 'mongoose' in (entry['name'] + dll).lower():
                p = Path(os.path.expandvars(dll.strip('"')))
                if p.is_absolute() and p.suffix.lower() == '.dll':
                    roots.append(('driver', p.parent))
        # Shallow, filename-restricted search in likely manual/driver output locations.
        for var in ('TEMP', 'TMP', 'PUBLIC', 'USERPROFILE'):
            if os.environ.get(var):
                base = Path(os.environ[var])
                for candidate in ([base / x for x in ('Desktop', 'Documents', 'Downloads')] if var in ('PUBLIC', 'USERPROFILE') else [base]):
                    roots.append(('driver-discovery', candidate))
                    if var in ('PUBLIC','USERPROFILE'): roots.append(('export-discovery',candidate))
        roots.append(('driver-discovery', Path(__file__).resolve().parent))
        # Only root-level XC90 export filenames on the collector's own drive.
        roots.append(('drive-exports', Path(Path(__file__).resolve().anchor)))
    return roots


def read_snapshot(path, limit):
    """Bounded binary read, never opens source with write access."""
    with path.open('rb') as f:
        start = os.fstat(f.fileno())
        size = start.st_size
        if size > limit and not (LOG.search(path.name) or path.suffix.lower() == '.txt'):
            raise ValueError('oversized structured file; export separately')
        offset = max(0, size - limit)
        f.seek(offset)
        data = f.read(size - offset)
        end = os.fstat(f.fileno())
    return data, {'source_size': size, 'offset': offset, 'captured_bytes': len(data),
                  'tail_only': offset > 0, 'changed_during_read': (start.st_size, start.st_mtime_ns) != (end.st_size, end.st_mtime_ns) or len(data) != size - offset,
                  **file_timestamp(start, 'source_mtime')}


class Collector:
    def __init__(self, archive, roots, env, conditions, age_hours=24, file_limit=MAX_FILE, total_limit=MAX_TOTAL, new_only=False, test_context=None):
        self.archive = Path(archive)
        self.roots = []
        seen = set()
        for kind, root in roots:
            root = Path(os.path.abspath(str(root)))
            if (kind,root) not in seen:
                self.roots.append((kind, root))
                seen.add((kind,root))
        self.excluded = {self.archive.parent}
        self.file_limit, self.total_limit = file_limit, total_limit
        self.cutoff = time.time() - age_hours * 3600
        self.last = {}
        self.hashes = {}
        self.previous = {}
        self.total = 0
        self.seq = 0
        self.errors = 0
        self.started = now()
        self.started_epoch = dt.datetime.fromisoformat(self.started).timestamp()
        self.conditions = conditions
        self.new_only = new_only
        self.test_context = dict(test_context or {})
        self.initial_files = {}
        self.baseline_excluded = 0
        self.capture_warnings = set()
        self.captured_kinds = set()
        self.export_suffixes = set()
        self.carcom_lookups = set()
        with zipfile.ZipFile(str(self.archive), 'x', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr('session.json', jbytes({'version': VERSION, 'started': self.started, 'conditions': conditions,
                         'initial_age_hours': age_hours, 'new_or_changed_only': new_only, 'test_context': self.test_context, 'file_limit_bytes': file_limit, 'total_limit_bytes': total_limit,
                         'roots': [{'kind': k, 'path': str(p)} for k, p in self.roots], 'collection_mode': 'verified append deltas and full snapshots', 'archive_format': 2}))
            z.writestr('environment.json', jbytes(env))

    def capture(self, label, annotation=None):
        self.seq += 1
        rows, errors, missing = [], [], []
        ts = now()
        visited = set()
        driver_stats = {}
        prior_driver_stats = getattr(self,"driver_stats",{})
        with zipfile.ZipFile(str(self.archive), 'a', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            for kind, root in self.roots:
                if kind == 'workbench-exports' and root.is_dir():
                    try:
                        if any(unsafe_export_path(p.lstat()) for p in (root, *root.parents)):
                            raise ValueError('linked export folder not supported')
                    except (OSError, ValueError) as exc:
                        errors.append('Export folder unavailable: ' + str(exc))
                        continue
                if not root.is_dir():
                    missing.append(str(root))
                    continue
                for item, error in walk(root, kind, self.excluded):
                    if error:
                        errors.append(error)
                        continue
                    path, st = item
                    if path in visited:
                        continue
                    visited.add(path)
                    signature = (st.st_size, st.st_mtime_ns, st.st_ino)
                    if DRIVER_NAME.match(path.name):
                        try:
                            with path.open("rb") as handle:st=os.fstat(handle.fileno())
                            signature=(st.st_size,st.st_mtime_ns,st.st_ino)
                            driver_stats[path]=signature
                        except OSError:
                            # Do not report cached metadata as live observation.
                            pass
                    old = self.last.get(path)
                    if self.seq == 1 and self.new_only:
                        # Record pre-existing paths without storing unchanged historical bytes.
                        self.initial_files[path] = {'size': st.st_size, **file_timestamp(st, 'mtime')}
                        if self.initial_files[path]['mtime'] is None:
                            self.capture_warnings.add(str(path)+': file timestamp outside supported calendar range')
                        self.last[path] = signature
                        self.baseline_excluded += 1
                        rows.append({'source':str(path),'kind':kind,'status':'baseline_excluded','initial_file':self.initial_files[path]})
                        continue
                    if old == signature:
                        continue
                    if kind == 'workbench-exports' and not self.started_epoch <= st.st_mtime <= time.time():
                        warning = 'Workbench export timestamp outside session window; not captured'
                        self.capture_warnings.add(str(path)+': '+warning)
                        rows.append({'source':str(path),'kind':kind,'status':'skipped_outside_session_window',
                                     'source_size':st.st_size, **file_timestamp(st, 'source_mtime'),
                                     'capture_warning':warning})
                        # Retry at later checkpoints, e.g. a future timestamp may become eligible.
                        continue
                    if old is None and st.st_mtime < self.cutoff and kind != 'intake':
                        self.last[path] = signature
                        continue
                    row = {'source': str(path), 'kind': kind, 'initial_file': self.initial_files.get(path)}
                    try:
                        data, info = read_snapshot(path, self.file_limit)
                        row.update(info)
                        if info['source_mtime'] is None:
                            self.capture_warnings.add(str(path)+': file timestamp outside supported calendar range')
                        if kind == 'workbench-exports':
                            if info['changed_during_read'] or info['tail_only']:
                                raise ValueError('export changed during read; retry at next checkpoint')
                            if info['source_mtime'] is None or not self.started_epoch <= info['source_mtime_ns'] / 1_000_000_000 <= time.time():
                                raise ValueError('export timestamp outside session')
                            try:
                                recognized = valid_bytes(data, path.suffix)
                            except (ValueError, UnicodeError, csv.Error, RecursionError):
                                recognized = False
                            if not recognized:
                                raise ValueError('unrecognized Workbench export; retry if still being written')
                        digest = hashlib.sha256(data).hexdigest()
                        row['sha256'] = digest
                        # Full source hash is checked before trusting an append. Rotation,
                        # overwrite, truncated tails and unstable reads start a new chain.
                        old_data = self.previous.get(path)
                        parts = []
                        payload = data
                        if (old_data and not info['tail_only'] and not info['changed_during_read']
                                and len(data) >= old_data['size'] and st.st_ino == old_data['inode']
                                and hashlib.sha256(data[:old_data['size']]).hexdigest() == old_data['sha256']
                                and len(old_data['parts']) < 512):
                            parts = list(old_data['parts'])
                            payload = data[old_data['size']:]
                        if payload or not parts:
                            chunk_hash = hashlib.sha256(payload).hexdigest()
                            if chunk_hash not in self.hashes:
                                if self.total + len(payload) > self.total_limit:
                                    raise ValueError('session byte limit reached; start another session')
                                arc = 'evidence/{}/{}'.format(chunk_hash, safe_name(path.name))
                                z.writestr(arc, payload)
                                self.hashes[chunk_hash] = arc
                                self.total += len(payload)
                            parts.append(self.hashes[chunk_hash])
                        row['archive_parts'] = parts
                        row['archive_path'] = parts[0] if len(parts) == 1 else None
                        row['storage'] = 'append-chain' if len(parts) > 1 else 'snapshot'
                        if not info['tail_only'] and not info['changed_during_read']:
                            self.previous[path] = {'size': len(data), 'sha256': digest, 'parts': parts, 'inode': st.st_ino}
                        else:
                            self.previous.pop(path, None)
                        row['status'] = 'captured'
                        self.captured_kinds.add(kind)
                        if HARDWARE_EXPORT_NAME.fullmatch(path.name) and not info['tail_only'] and not info['changed_during_read']:
                            try:
                                if valid_bytes(data, path.suffix): self.export_suffixes.add(path.suffix.lower())
                            except (ValueError, UnicodeError, csv.Error, RecursionError):
                                pass
                        if old_data and row['storage']=='snapshot' and digest!=old_data['sha256']:
                            row['capture_warning']='Possible rotation/overwrite; previous snapshot retained'
                            self.capture_warnings.add(str(path)+': possible rotation/overwrite')
                        if info['tail_only'] or info['changed_during_read']:
                            self.capture_warnings.add(str(path)+': partial or unstable snapshot')
                        if kind=='vida' and re.fullmatch(r'XC90(?: \(-16\))?_\d{4}_\d+\.log',path.name,re.I):
                            text=data.decode('utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
                            if 'Starting new logsession:' not in text: self.capture_warnings.add(str(path)+': headerless vehicle log; may be incomplete')
                            for part,vid in re.findall(r'general_GetEcuId, EcuId: ([0-9 A-Z]+), Result: (\d+)',text):
                                if len(self.carcom_lookups)<5000: self.carcom_lookups.add((' '.join(part.split()),int(vid)))
                        if not info['changed_during_read']:
                            self.last[path] = signature
                    except (OSError, ValueError) as e:
                        row['status'] = 'skipped'
                        row['error'] = str(e)
                        # Retry locked files and budget/oversize failures at future checkpoints.
                        errors.append('{}: {}'.format(path, e))
                    rows.append(row)
            from driver_preflight import evaluate
            driver_health=evaluate(driver_stats,self.file_limit,previous=prior_driver_stats)
            self.driver_stats=driver_stats
            self.errors += len(errors)
            report = {'sequence': self.seq, 'time': ts, 'label': label, 'files': rows,
                      'missing_roots': missing, 'errors': errors, 'unique_bytes': self.total,
                      'test_context': dict(self.test_context), 'annotation': annotation, 'driver_health':driver_health}
            z.writestr('checkpoints/{:04d}.json'.format(self.seq), jbytes(report))
        count = sum(r['status'] == 'captured' for r in rows)
        print('[{}] {}: {} captured, {} errors, {} MiB total'.format(ts, label, count, len(errors), round(self.total / MB, 2)), flush=True)
        if driver_health['active_bytes'] is not None:print('Driver log: %.2f MiB | %s'%(driver_health['active_bytes']/MB,driver_health['state']),flush=True)
        if driver_health['warning']:print('ADVISORY: '+driver_health['warning'],flush=True)
        skipped=sum(r['status']=='skipped_outside_session_window' for r in rows)
        if skipped: print('ADVISORY: %d Workbench export(s) outside session window; see checkpoint report.' % skipped,flush=True)
        return report

    def finish(self):
        with zipfile.ZipFile(str(self.archive), 'a', zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            z.writestr('summary.json', jbytes({'started': self.started, 'ended': now(), 'checkpoints': self.seq,
                         'baseline_excluded_files': self.baseline_excluded, 'unique_payloads': len(self.hashes), 'unique_bytes': self.total, 'errors': self.errors,
                         'capture_warnings': sorted(self.capture_warnings), 'export_suffixes': sorted(self.export_suffixes),
                         'missing_workbench_exports': sorted({'.json','.csv'}-self.export_suffixes) if self.test_context.get('application','').lower()=='workbench' else [],
                         'carcom_lookup_candidates': [{'diagnum':p,'variant_id':v} for p,v in sorted(self.carcom_lookups)]}))
        with zipfile.ZipFile(str(self.archive)) as z:
            bad = z.testzip()
        if bad:
            raise IOError('Archive CRC check failed: ' + bad)


def screenshot(intake, label):
    """Explicit primary-screen capture, delayed so operator can switch to VIDA."""
    target = intake / ('screen-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '-' + safe_name(label) + '.png')
    env = dict(os.environ, XC90_SCREEN=str(target))
    command = ("Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; "
               "$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; "
               "$im=New-Object Drawing.Bitmap($b.Width,$b.Height); "
               "$g=[Drawing.Graphics]::FromImage($im); "
               "try {$g.CopyFromScreen($b.Location,[Drawing.Point]::Empty,$b.Size); "
               "$im.Save($env:XC90_SCREEN,[Drawing.Imaging.ImageFormat]::Png)} finally {$g.Dispose();$im.Dispose()}")
    print('Switch to VIDA now; primary screen capture in 5 seconds.', flush=True)
    time.sleep(5)
    exe = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'WindowsPowerShell' / 'v1.0' / 'powershell.exe'
    subprocess.run([str(exe), '-NoProfile', '-NonInteractive', '-Command', command], env=env, check=True, timeout=25)
    if not target.is_file() or not target.stat().st_size:
        raise IOError('Screenshot was not created')
    return target


def prompt_path(label):
    value = input(label).strip().strip('"')
    return Path(os.path.expandvars(value)).expanduser() if value else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbench', action='append', default=[], help='Workbench log/export directory (repeatable)')
    parser.add_argument('--workbench-exports', action='append', default=[], help='Dedicated Workbench export directory (nonrecursive; repeatable)')
    parser.add_argument('--driver-log', action='append', default=[], help='Mongoose log directory (repeatable)')
    parser.add_argument('--vida-log', action='append', default=[], help='Additional VIDA log directory')
    parser.add_argument('--interval', type=int, default=30, help='Automatic checkpoint interval, seconds (minimum 10)')
    parser.add_argument('--minutes', type=int, default=60, help='Automatic stop after N minutes (1-180)')
    parser.add_argument('--include-history', action='store_true', help='Include recently modified existing logs instead of only new/changed files')
    parser.add_argument('--age-hours', type=int, default=24, help='Initial history window (0-168 hours)')
    parser.add_argument('--gui-events', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not 10 <= args.interval <= 600 or not 1 <= args.minutes <= 180 or not 0 <= args.age_hours <= 168:
        parser.error('interval 10-600, minutes 1-180, age-hours 0-168 required')
    if os.name != 'nt':
        parser.error('Use on the Windows diagnostic laptop. Tests can run on Linux.')
    base = Path(__file__).resolve().parent
    intake, out = base / 'Intake', base / 'Sessions'
    intake.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True)
    env = environment()
    roots = default_roots(env)
    print('XC90 Data Collector {} | no vehicle commands | no network\n'.format(VERSION))
    print('Use VIDA or Workbench one at a time. Park securely; no driving.\nRaw logs may contain VIN, adapter IDs, personal paths or security-related data. Review before sharing.\n')
    if not args.workbench:
        p = prompt_path('Workbench folder or exports/logs folder (Enter to skip): ')
        if p:
            args.workbench.append(str(p))
    if not args.driver_log:
        p = prompt_path('Additional Mongoose debug-log folder (Enter if unknown): ')
        if p:
            args.driver_log.append(str(p))
    roots = [('workbench-exports', Path(p)) for p in args.workbench_exports] + roots
    roots += [('workbench', Path(p)) for p in args.workbench] + [('driver', Path(p)) for p in args.driver_log] + [('vida', Path(p)) for p in args.vida_log]
    roots.append(('intake', intake))
    # Reject filesystem roots and broad profile folders, plus output descendants.
    forbidden = {Path(os.path.abspath(p)) for p in [os.environ.get('USERPROFILE', str(base)), os.environ.get('SystemRoot', r'C:\Windows'), os.environ.get('ProgramData', r'C:\ProgramData'), os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')]}
    for _, root in roots:
        p = Path(os.path.abspath(str(root)))
        if (p == p.parent and _ != 'drive-exports') or p in forbidden or p == out or out in p.parents:
            parser.error('Select a narrow diagnostic folder, not {}'.format(p))
    print('\nExisting candidate folders:')
    for kind, p in roots:
        if p.is_dir():
            print('  {}: {}'.format(kind, p))
    print('Additional manually saved logs, screenshots and exports: {}'.format(intake))
    app = input('Application (VIDA / Workbench / other): ').strip()[:40] or 'unknown'
    engine = input('Engine state (off / idle / unknown): ').strip().lower()
    if engine not in ('off','idle','unknown'): engine='unknown'
    hood = input('Hood (open / closed / unknown): ').strip()[:30] or 'unknown'
    doors = input('Doors (open / closed / unknown): ').strip()[:80] or 'unknown'
    hatch = input('Rear hatch (open / closed / unknown): ').strip()[:30] or 'unknown'
    conditions = input('\nInitial conditions (ignition, engine, doors/hatch, charger, blower): ').strip() or 'not recorded'
    archive = out / ('XC90-Capture-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.zip')
    collector = Collector(archive, roots, env, conditions, args.age_hours, new_only=not args.include_history, test_context={'application':app,'engine':engine,'hood':hood,'doors':doors,'hatch':hatch,'notes':conditions})
    commands = queue.Queue()
    def reader():
        while True:
            try:
                command = input().strip()
            except (EOFError, KeyboardInterrupt):
                commands.put('q')
                return
            commands.put(command)
            if command.lower() == 'q':
                return
    print('\nStart diagnostic software AFTER the baseline checkpoint. Existing unchanged files are skipped unless --include-history.\nCommands: m <label> = checkpoint; s <label> = screenshot; c <off|idle|unknown> <notes> = change state; p <module>|<name>|<value>|<unit> = parameter observation; q = stop; h = help.\nAutomatic capture every {} seconds; stop after {} minutes.\n'.format(args.interval, args.minutes))
    try:
        collector.capture('baseline')
        if args.gui_events:
            print('XC90_GUI_BASELINE '+json.dumps(str(archive)),flush=True)
        threading.Thread(target=reader, daemon=True).start()
        start = time.monotonic()
        next_poll = start + args.interval
        deadline = start + args.minutes * 60
        while time.monotonic() < deadline:
            timeout = max(0, min(next_poll, deadline) - time.monotonic())
            try:
                command = commands.get(timeout=timeout)
            except queue.Empty:
                command = None
            if command is None:
                if time.monotonic() >= deadline:
                    break
                collector.capture('automatic')
                next_poll = time.monotonic() + args.interval
            elif command.lower() == 'q':
                break
            elif command.lower().startswith('m '):
                collector.capture(command[2:].strip()[:1000] or 'manual checkpoint')
                next_poll = time.monotonic() + args.interval
            elif command.lower().startswith('c '):
                state, _, notes = command[2:].strip().partition(' ')
                if state.lower() not in ('off','idle','unknown'):
                    print('Use c off, c idle, or c unknown followed by optional notes.')
                    continue
                collector.test_context.update(engine=state.lower(), notes=notes[:1000])
                collector.capture('condition change')
                next_poll = time.monotonic() + args.interval
            elif command.lower().startswith('p '):
                fields = [x.strip()[:200] for x in command[2:].split('|')]
                if len(fields)!=4 or not all(fields[:3]):
                    print('Use p MODULE|displayed parameter|value|unit (unit may be blank)')
                    continue
                collector.capture('displayed parameter observation', dict(zip(('module','name','value','unit'),fields)))
                next_poll = time.monotonic() + args.interval
            elif command.lower().startswith('s '):
                label = command[2:].strip()[:100]
                try:
                    screenshot(intake, label)
                except (OSError, subprocess.SubprocessError) as exc:
                    print('Screenshot failed; save manually to Intake: {}'.format(exc))
                collector.capture('screen: ' + label)
                next_poll = time.monotonic() + args.interval
            elif command.lower() == 'h':
                print('m <label>; s <label>; c off|idle|unknown <notes>; p MODULE|name|value|unit; q. Save manual files to {}'.format(intake))
            else:
                print('Unknown command. Use h for help.')
            if args.gui_events and command is not None:
                print('XC90_GUI_READY',flush=True)
    except KeyboardInterrupt:
        print('\nStopping...')
    finally:
        collector.capture('final')
        collector.finish()
        print('\nZIP CRC verified: {}\nReview contents before sharing. Errors and missing locations are recorded in checkpoints.'.format(archive))
        if collector.test_context.get('application','').lower() == 'workbench':
            missing = sorted({'.json','.csv'} - collector.export_suffixes)
            if missing: print('WARNING: missing recognized Workbench exports: ' + ', '.join(missing) + '; retain and associate manually.', flush=True)
        print('Use Check capture / SQL archive for historical hash verification.', flush=True)


if __name__ == '__main__':
    main()
