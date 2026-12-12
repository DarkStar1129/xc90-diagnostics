#!/usr/bin/env python3
"""Staged offline regression runner. Core never creates a Tcl/Tk interpreter.
Windows real-widget runs require one explicitly selected test per invocation.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import nullcontext

ROOT = Path(__file__).resolve().parent
GUI_MODULES = {'test_app0611', 'test_shell062', 'test_tk_design', 'test_center_sidebar074'}
GUI_TIMEOUT = 90
CORE_TIMEOUT = 300


def role(root=ROOT):
    if (root / 'xc90').is_dir() and (root / 'tests').is_dir():
        return 'workbench'
    if (root / 'collector.py').is_file():
        return 'collector'
    raise ValueError('Run the standalone copy from an extracted application package')


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def discover():
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / 'tests' if role() == 'workbench' else ROOT))
    cases = list(flatten(suite))
    if loader.errors or not cases or len({c.id() for c in cases}) != len(cases):
        raise RuntimeError('Test discovery failed or returned duplicate test IDs: ' + repr(loader.errors))
    return cases


def is_gui(case):
    return case.id().split('.')[0] in GUI_MODULES


def durable(stream):
    stream.flush()
    try:
        os.fsync(stream.fileno())
    except (OSError, AttributeError, ValueError):
        pass  # Console/pipe has no disk file; parent also flushes its durable log.


def resources():
    """Point-in-time observations only, not a peak or a leak threshold."""
    if sys.platform != 'win32':
        return {'available': False, 'reason': 'Windows only'}
    try:
        import ctypes as c
        from ctypes import wintypes as w
        class PMC(c.Structure):
            _fields_ = [('cb', w.DWORD), ('PageFaultCount', w.DWORD)] + [
                (n, c.c_size_t) for n in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage',
                'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage',
                'PagefileUsage', 'PeakPagefileUsage')]
        kernel = c.WinDLL('kernel32', use_last_error=True)
        user = c.WinDLL('user32', use_last_error=True)
        psapi = c.WinDLL('psapi', use_last_error=True)
        kernel.GetCurrentProcess.restype = w.HANDLE
        user.GetGuiResources.argtypes = (w.HANDLE, w.DWORD)
        user.GetGuiResources.restype = w.DWORD
        psapi.GetProcessMemoryInfo.argtypes = (w.HANDLE, c.POINTER(PMC), w.DWORD)
        psapi.GetProcessMemoryInfo.restype = w.BOOL
        handle = kernel.GetCurrentProcess()
        pmc = PMC(); pmc.cb = c.sizeof(pmc)
        if not psapi.GetProcessMemoryInfo(handle, c.byref(pmc), pmc.cb):
            raise OSError(c.get_last_error(), 'GetProcessMemoryInfo')
        def gui(flag):
            c.set_last_error(0)
            count = user.GetGuiResources(handle, flag)
            if count == 0 and c.get_last_error():
                raise OSError(c.get_last_error(), 'GetGuiResources')
            return count
        return {'available': True, 'gdi_handles': gui(0), 'user_handles': gui(1),
                'working_set_bytes': pmc.WorkingSetSize, 'peak_working_set_bytes': pmc.PeakWorkingSetSize}
    except (OSError, AttributeError, ImportError) as exc:
        return {'available': False, 'reason': type(exc).__name__}


class Result(unittest.TextTestResult):
    def startTest(self, test):
        self.stream.writeln('\nSTART ' + test.id())
        durable(self.stream)
        super().startTest(test)

    def stopTest(self, test):
        super().stopTest(test)
        self.stream.writeln('END ' + test.id())
        durable(self.stream)


def no_native_tk():
    # Allow import-only UI tests but forbid creation of any native Tcl/Tk interpreter.
    try:
        import _tkinter
    except ImportError:
        return nullcontext()
    return patch.object(_tkinter, 'create', side_effect=AssertionError('Native Tcl/Tk creation forbidden in core stage'))


def child(stage, test_id=None):
    os.environ['XC90_REQUIRE_TK'] = '1'
    if stage == 'gui':
        os.environ['XC90_STAGED_GUI'] = '1'
    else:
        os.environ.pop('XC90_STAGED_GUI', None)
    guard = no_native_tk() if stage == 'core' else nullcontext()
    with guard:
        cases = discover()
        selected = [c for c in cases if (not is_gui(c) if stage == 'core' else is_gui(c) and c.id() == test_id)]
        if not selected or (stage == 'gui' and len(selected) != 1):
            raise ValueError('No unique selected test')
        print('STAGE', stage, 'SELECTED', len(selected), flush=True)
        if stage == 'gui':
            print('RESOURCE_BEFORE', json.dumps(resources()), flush=True)
        result = unittest.TextTestRunner(verbosity=2, resultclass=Result, failfast=True).run(unittest.TestSuite(selected))
        if stage == 'gui':
            print('RESOURCE_AFTER', json.dumps(resources()), flush=True)
        print('STAGE_RESULT', json.dumps({'stage': stage, 'selected': len(selected), 'ran': result.testsRun,
              'errors': len(result.errors), 'failures': len(result.failures), 'skipped': len(result.skipped)}), flush=True)
        return 0 if result.wasSuccessful() and not result.skipped and result.testsRun == len(selected) else 1


def run_child(stage, test_id, stream):
    label = test_id or 'all core tests'
    print('START_PROCESS', stage, label, file=stream, flush=True); durable(stream)
    print('Running:', label, flush=True)
    env = os.environ.copy()
    for k in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'XC90_STAGED_GUI'):
        env.pop(k, None)
    # Isolate application preferences and keep all real vehicle/capture work out of tests.
    with tempfile.TemporaryDirectory(prefix='xc90-test-home-') as home:
        env.update(HOME=home, USERPROFILE=home, LOCALAPPDATA=home, APPDATA=home,
                   PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1', PYTHONDONTWRITEBYTECODE='1',
                   XC90_STAGED_CHILD='1')
        cmd = [sys.executable, '-E', '-s', '-B', '-u', '-X', 'utf8', str(ROOT / 'staged_tests.py'), '--child', stage]
        if test_id:
            cmd.extend(['--gui-test', test_id])
        start = stream.tell()
        try:
            completed = subprocess.run(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                       timeout=GUI_TIMEOUT if stage == 'gui' else CORE_TIMEOUT)
            rc = completed.returncode
        except subprocess.TimeoutExpired:
            rc = 124
            print('TIMEOUT: child terminated; no subsequent tests started', file=stream, flush=True)
        stream.flush()
        stream.seek(start)
        output = stream.read()
        stream.seek(0, os.SEEK_END)
        if any(marker in output for marker in ('Exception in Tkinter callback', '("after" script)', 'invalid command name')):
            print('Unexpected Tk callback diagnostic detected', file=stream, flush=True)
            rc = rc or 1
        print('END_PROCESS', stage, label, 'EXIT_CODE=' + str(rc), file=stream, flush=True); durable(stream)
        print('Exit code:', rc, flush=True)
        return rc


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--core', action='store_true', help='Default: no graphical windows')
    modes.add_argument('--list-gui', action='store_true', help='List exact real-widget test IDs without launching windows')
    modes.add_argument('--gui-test', metavar='ID', help='Run one isolated GUI test; vehicle disconnected')
    modes.add_argument('--all-gui', action='store_true', help='Linux development only: isolated sequential GUI tests')
    parser.add_argument('--log', type=Path, help='New log file (never overwrite evidence)')
    parser.add_argument('--child', choices=('core', 'gui'), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        if os.environ.get('XC90_STAGED_CHILD') != '1':
            parser.error('Internal child mode is not a user entry point')
        return child(args.child, args.gui_test)
    if args.all_gui and sys.platform == 'win32':
        parser.error('Windows GUI tests must be selected and run one at a time')
    # Discovery itself must not create an interpreter.
    with no_native_tk():
        cases = discover()
    ids = [c.id() for c in cases if is_gui(c)]
    if args.list_gui:
        print('\n'.join(ids)); print('Core:', len(cases)-len(ids), 'GUI:', len(ids)); return 0
    if args.gui_test and args.gui_test not in ids:
        parser.error('Unknown GUI test ID; use --list-gui')
    log = args.log or Path.cwd()/('xc90-'+role()+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.log')
    with log.open('x+', encoding='utf-8', newline='\n') as stream:
        print('Log:', log.resolve(), flush=True)
        print('XC90 staged regression', role(), sys.version.split()[0], 'core=', len(cases)-len(ids), 'gui=',len(ids), file=stream, flush=True)
        durable(stream)
        selected = ids if args.all_gui else [args.gui_test] if args.gui_test else [None]
        for test_id in selected:
            rc = run_child('gui' if test_id else 'core', test_id, stream)
            if rc:
                return 1
        print('All requested stages passed (not necessarily full acceptance)', file=stream, flush=True); durable(stream)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
