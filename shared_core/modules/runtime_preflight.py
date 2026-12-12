"""Static runtime/registry inspection. Never loads a DLL, opens USB or connects to SQL."""
import argparse
import json
import ntpath
import os
import platform
import shutil
import sqlite3
import struct
import sys
from pathlib import Path

REGISTRY_KEY = r'SOFTWARE\PassThruSupport.04.04'
MACHINES = {0x014C: 'x86', 0x8664: 'amd64', 0xAA64: 'arm64'}


def pe_architecture(path):
    """Read only bounded DOS/PE headers, not the executable or its dependencies."""
    try:
        with open(path, 'rb') as stream:
            header = stream.read(64)
            if len(header) != 64 or header[:2] != b'MZ':
                return None
            offset = struct.unpack_from('<I', header, 60)[0]
            if not 64 <= offset <= 1024 * 1024:
                return None
            stream.seek(offset)
            pe = stream.read(6)
            if len(pe) != 6 or pe[:4] != b'PE\0\0':
                return None
            return MACHINES.get(struct.unpack_from('<H', pe, 4)[0])
    except (OSError, ValueError, TypeError):
        return None


def local_dll_path(value, expand=os.path.expandvars):
    if not isinstance(value, str):
        return None
    path = expand(value).strip('"')
    drive, tail = ntpath.splitdrive(path)
    # No UNC/device paths, relative paths or alternate streams.
    if (len(drive) != 2 or not drive[0].isascii() or not drive[0].isalpha()
            or drive[1] != ':' or not tail.startswith(('\\', '/'))
            or ':' in tail or '\x00' in path or not path.lower().endswith('.dll')):
        return None
    return path


def redirected_header_risk(path, process_bits, system_root):
    """Conservative warning; never disable WOW64 redirection or resolve aliases."""
    if process_bits != 32:
        return False
    normalized = ntpath.normcase(ntpath.normpath(path))
    # System32 and Sysnative have special meaning to WOW64. If the Windows
    # directory is unknown, err on the side of not inspecting either component.
    if not system_root:
        return any(part in ('system32', 'sysnative') for part in normalized.split('\\'))
    for name in ('System32', 'Sysnative'):
        base = ntpath.normcase(ntpath.normpath(ntpath.join(system_root, name)))
        if normalized == base or normalized.startswith(base + '\\'):
            return True
    # A different Windows directory or unusual alias can still be ambiguous.
    return any(part in ('system32', 'sysnative') for part in normalized.split('\\'))


def registry_inventory(reg, process_bits=None, system_root=None):
    """Registry views remain distinct; never choose or load a registered driver."""
    if process_bits is None:
        process_bits = struct.calcsize('P') * 8
    if system_root is None:
        system_root = os.environ.get('SystemRoot')
    views = []
    for bits, flag in ((32, reg.KEY_WOW64_32KEY), (64, reg.KEY_WOW64_64KEY)):
        for hive, hive_name in ((reg.HKEY_LOCAL_MACHINE, 'HKLM'), (reg.HKEY_CURRENT_USER, 'HKCU')):
            entry = {'hive': hive_name, 'view_bits': bits, 'status': 'ok', 'drivers': [],
                     'error_count': 0, 'enumeration_errors': 0, 'entry_errors': 0,
                     'registered_count': None, 'limit_reached': False}
            opened = False
            try:
                with reg.OpenKey(hive, REGISTRY_KEY, 0, reg.KEY_READ | flag) as key:
                    opened = True
                    count = reg.QueryInfoKey(key)[0]
                    entry['registered_count'] = count
                    entry['limit_reached'] = count > 256
                    for i in range(min(count, 256)):
                        try:
                            name = reg.EnumKey(key, i)
                        except OSError:
                            entry['enumeration_errors'] += 1
                            continue
                        row = {'mongoose_label': 'mongoose' in name.casefold(), 'architecture': None,
                               'header_status': 'unavailable'}
                        try:
                            with reg.OpenKey(key, name, 0, reg.KEY_READ | flag) as sub:
                                path = local_dll_path(reg.QueryValueEx(sub, 'FunctionLibrary')[0])
                            if path and redirected_header_risk(path, process_bits, system_root):
                                row['header_status'] = 'possible_wow64_redirection_unverified'
                            elif path:
                                row['architecture'] = pe_architecture(path)
                                if row['architecture']:
                                    row['header_status'] = 'identified'
                            else:
                                row['header_status'] = 'invalid_or_unsupported_path'
                        except (OSError, TypeError, ValueError):
                            entry['entry_errors'] += 1
                        entry['drivers'].append(row)
            except FileNotFoundError:
                entry['status'] = 'incomplete' if opened else 'not_registered'
                if opened:
                    entry['enumeration_errors'] += 1
            except OSError:
                entry['status'] = 'incomplete' if opened else 'unavailable'
                entry['enumeration_errors'] += 1
            entry['error_count'] = entry['enumeration_errors'] + entry['entry_errors']
            if opened:
                if entry['error_count']:
                    entry['status'] = 'incomplete'
                elif entry['limit_reached']:
                    entry['status'] = 'incomplete_limit'
            views.append(entry)
    return views


def runtime_matches(role, version, bits, tk_available, os_name, build):
    expected = {'workbench': (32,), 'collector': (64,), 'offline': (32, 64)}.get(role, ())
    return (os_name == 'nt' and isinstance(build, int) and build >= 10240
            and tuple(version[:2]) == (3, 14) and bits in expected and tk_available)


def report(role):
    bits = struct.calcsize('P') * 8
    build = sys.getwindowsversion().build if os.name == 'nt' else None
    try:
        import tkinter
        tk_version = str(tkinter.TkVersion)
    except (ImportError, OSError):
        tk_version = None
    views = []
    if os.name == 'nt':
        import winreg
        views = registry_inventory(winreg)
    result = {'format': 'xc90-runtime-preflight-2', 'role': role,
              'os': platform.system(), 'windows_build': build,
              'python': platform.python_version(), 'process_bits': bits,
              'sqlite': sqlite3.sqlite_version, 'tk_import_version': tk_version,
              'runtime_matches_target': runtime_matches(role, sys.version_info, bits, bool(tk_version), os.name, build),
              'registry_views': views, 'hardware_validated': False, 'live_authorized': False,
              'inspection_only': True, 'sqlcmd_on_path': bool(shutil.which('sqlcmd'))}
    if os.name == 'nt':
        home = os.environ.get('VIDA_HOME') or r'C:\VIDA'
        # Presence only; no database queries or discovery outside configured/default directory.
        result['vida_directory_present'] = Path(home).is_dir()
    else:
        result['vida_directory_present'] = None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('workbench', 'collector', 'offline'), required=True)
    parser.add_argument('--output', type=Path, help='New JSON file; never overwrite')
    args = parser.parse_args(argv)
    value = json.dumps(report(args.role), indent=2, sort_keys=True) + '\n'
    if args.output:
        try:
            with args.output.open('x', encoding='utf-8') as stream:
                stream.write(value)
        except OSError:
            parser.exit(1, 'Could not create new runtime report.\n')
    else:
        print(value, end='')
    return 0  # Inspection completed, not hardware acceptance.


if __name__ == '__main__':
    raise SystemExit(main())
