"""FU-1 integration: acceptance gating in the health worker/bench and in mongoose-sdk exports/probe.

The native Driver is replaced by a recorder that only notes whether it was constructed and which adapter-
management calls happened; it simulates no adapter behaviour. Provenance runs against synthetic fixtures.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from mongoose_j2534 import health as h
from mongoose_j2534 import provenance as pv
from mongoose_j2534 import Version
import mongoose_j2534.__main__ as cli
from test_provenance import Fixture

NODE = '/dev/ttyACM0'
# The README busy-port drill holder, verbatim (test_packaging checks the README contains it).
HOLDER = 'import os, signal, sys; os.open(sys.argv[1], os.O_PATH | os.O_CLOEXEC); signal.pause()'


def sample():
    return {'devices': [{'usb_path': '1-1', 'usb_id': '18e1:0104', 'revision': '0100', 'busnum': '1', 'devnum': '2',
                         'ports': [{'node': NODE, 'character_device': True, 'access': True, 'rdev': 123,
                                    'driver': 'cdc_acm', 'udev': {'ID_MM_DEVICE_IGNORE': '1'}}]}],
            'unsupported_vendor_devices': []}


class Recorder:
    """Stands in for Driver: records construction and calls; performs no I/O."""
    calls = []

    def __init__(self, library):
        Recorder.calls.append(('construct', library))
        self.library, self.is_open = library, False

    def open(self, selector):
        Recorder.calls.append(('open', selector)); self.is_open = True; return self

    def __enter__(self): return self

    def __exit__(self, *exc): self.close(); return False

    def read_version(self):
        Recorder.calls.append(('version',)); return Version('1.1.16.0', 'x', '04.04')

    def read_battery_mv(self):
        Recorder.calls.append(('vbatt',)); return 0

    def close(self):
        if self.is_open: Recorder.calls.append(('close',))
        self.is_open = False


def ops():
    return [c[0] for c in Recorder.calls]


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fx = Fixture(self.tmp.name)
        Recorder.calls = []

    def factory(self, **overrides):
        def make(package, recorded, library, expected_fingerprint=None):
            return self.fx.check(digest=recorded, expected_fingerprint=expected_fingerprint, **overrides)
        return make

    def parent(self, **overrides):
        check = self.fx.check(**overrides)
        self.assertTrue(check.preload(), check.reasons)
        return check

    def run_health(self, *argv, usb=None, holders=(), worker_run=None, after_worker=None, **overrides):
        """mongoose-health main() end to end. The worker subprocess is replaced by an in-process call of the
        real worker entry point with the same argv, so argv handoff and parent-side validation are real."""
        usb = sample() if usb is None else usb
        def fake_run(args, **kwargs):
            if worker_run is not None:
                worker_run(args)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = h.main(args[5:])
            if after_worker is not None:
                after_worker(args)
            return subprocess.CompletedProcess(args, code, out.getvalue(), '')
        out = io.StringIO()
        with patch.object(h, 'acceptance_check', self.factory(**overrides)), patch.object(h, 'Driver', Recorder), \
             patch.object(h, 'file_sha256', return_value='0' * 64), patch.object(h.os, 'geteuid', return_value=1000), \
             patch.object(h, 'visible_holders', return_value=list(holders)), \
             patch.object(h, 'inventory', return_value=usb), patch.object(h, 'command', return_value=None), \
             patch.object(h.subprocess, 'run', side_effect=fake_run), patch.object(h.time, 'sleep'), \
             contextlib.redirect_stdout(out):
            code = h.main(list(argv))
        report = json.loads(out.getvalue())
        self.assert_consistent(code, report, acceptance_mode='--package' in argv)
        return code, report

    def acc(self, *argv):
        return ('--package', str(self.fx.pkg), '--package-sha256', self.fx.digest) + argv

    def assert_consistent(self, code, report, acceptance_mode):
        """GPT-FU1-03: the four results never contradict each other, and exit status agrees with JSON."""
        a = report['acceptance']
        self.assertEqual(a['passed'], a['outcome'] in h.SUCCESS_OUTCOMES.values())
        if a['passed']:
            self.assertTrue(a['environment']['eligible'] and a['provenance']['eligible'] and a['operation']['completed'])
            self.assertEqual(a['provenance']['mode'], 'acceptance')
        if a['provenance']['mode'] == 'development':
            self.assertFalse(a['passed']); self.assertFalse(a['provenance']['eligible'])
            self.assertEqual(a['outcome'], 'development_only')
        self.assertEqual(code == 0, report['ok'])
        if acceptance_mode:
            self.assertEqual(report['ok'], a['passed'])

    @contextlib.contextmanager
    def seams(self, inventories=None, **overrides):
        snapshots = iter(inventories or [sample()] * 6)
        with patch.object(h, 'acceptance_check', self.factory(**overrides)), patch.object(h, 'Driver', Recorder), \
             patch.object(h, 'file_sha256', return_value='0' * 64), patch.object(h.os, 'geteuid', return_value=1000), \
             patch.object(h, 'visible_holders', return_value=[]), \
             patch.object(h, 'inventory', side_effect=lambda *a, **k: next(snapshots)):
            yield

    def expected(self):
        return h.identity_key((sample()['devices'][0], sample()['devices'][0]['ports'][0]))

    def run_cli(self, *args, **overrides):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(h, 'acceptance_check', self.factory(**overrides)), patch.object(cli, 'Driver', Recorder), \
             contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(['--package', str(self.fx.pkg), '--package-sha256', self.fx.digest, *args])
        return code, json.loads(out.getvalue() or err.getvalue())

    def maps_failing_on(self, call):
        """Mappings are consistent except on the given call (1 = postload, 2 = before_open, 3 = after_close)."""
        calls, good, bad = [], self.fx.maps(), self.fx.maps(include=False)
        def maps():
            calls.append(1)
            return bad() if len(calls) == call else good()
        return maps

    # -- health worker
    def test_worker_valid_bench_cycle(self):
        with self.seams():
            out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest)
        self.assertTrue(out['ok'], out)
        self.assertEqual(ops(), ['construct', 'open', 'version', 'vbatt', 'close'])
        self.assertTrue(out['provenance']['eligible'])
        self.assertEqual([c['stage'] for c in out['provenance']['checkpoints']], list(pv.STAGES))

    def test_failed_preload_prevents_driver_construction(self):
        for overrides in ({'environment': {'eligible': False, 'reasons': ['LD_PRELOAD']}},
                          {'ownership': self.fx.owners(version='0.2.2-1')}):
            with self.subTest(overrides=list(overrides)):
                Recorder.calls = []
                with self.seams(**overrides):
                    out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest)
                self.assertFalse(out['ok']); self.assertEqual(ops(), [])
                self.assertEqual(out['problem']['code'], 'provenance')
        Recorder.calls = []
        with self.seams():
            out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), '0' * 64)
        self.assertFalse(out['ok']); self.assertEqual(ops(), [])  # wrong recorded digest: no native load

    def test_failed_postload_prevents_adapter_open(self):
        for call, stage in ((1, 'provenance_postload'), (2, 'provenance_before_open')):
            with self.subTest(stage=stage):
                Recorder.calls = []
                with self.seams(maps=self.maps_failing_on(call)):
                    out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest)
                self.assertFalse(out['ok']); self.assertEqual(ops(), ['construct'])
                self.assertIn(stage, [s['operation'] for s in out['steps']])

    def test_failure_after_close_is_a_failure(self):
        calls, good = [], self.fx.maps()
        def maps():
            calls.append(1)
            return good() if len(calls) < 3 else self.fx.maps(include=False)()  # 3rd call = after_close
        with self.seams(maps=maps):
            out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest)
        self.assertEqual(ops(), ['construct', 'open', 'version', 'vbatt', 'close'])
        self.assertFalse(out['ok']); self.assertFalse(out['provenance']['eligible'])
        self.assertIn('provenance_after_close', [s['operation'] for s in out['steps']])

    # -- SDK CLI
    def test_sdk_exports_and_probe_valid(self):
        code, report = self.run_cli('exports')
        self.assertEqual(code, 0, report); self.assertTrue(report['provenance']['eligible'])
        Recorder.calls = []
        code, report = self.run_cli('probe', '--device', 'tty:' + NODE, '--adapter-only')
        self.assertEqual(code, 0, report)
        self.assertEqual(ops(), ['construct', 'open', 'version', 'vbatt', 'close'])
        self.assertEqual([c['stage'] for c in report['provenance']['checkpoints']], list(pv.STAGES))

    def test_sdk_failed_preload_prevents_load(self):
        code, report = self.run_cli('exports', environment={'eligible': False, 'reasons': ['x']})
        self.assertEqual((code, ops()), (1, []))
        self.assertIn('native library not loaded', report['error'])
        self.assertFalse(report['provenance']['eligible'])

    def test_sdk_failed_postload_prevents_open(self):
        for call in (1, 2):  # postload alone, then before_open alone, must each prevent the open
            with self.subTest(call=call):
                Recorder.calls = []
                code, report = self.run_cli('probe', '--device', 'tty:' + NODE, '--adapter-only',
                                            maps=self.maps_failing_on(call))
                self.assertEqual((code, ops()), (1, ['construct']))
                self.assertIn('adapter not opened', report['error'])

    def test_sdk_failure_after_close(self):
        calls, good = [], self.fx.maps()
        def maps():
            calls.append(1)
            return good() if len(calls) < 3 else self.fx.maps(include=False)()
        code, report = self.run_cli('probe', '--device', 'tty:' + NODE, '--adapter-only', maps=maps)
        self.assertEqual(code, 1)
        self.assertEqual(ops(), ['construct', 'open', 'version', 'vbatt', 'close'])
        self.assertIn('not acceptance evidence', report['error'])

    def test_package_options_must_be_paired(self):
        for main in (cli.main, h.main):
            with self.subTest(main=main.__module__), self.assertRaises(SystemExit) as ctx, \
                 contextlib.redirect_stderr(io.StringIO()):
                main(['--package', str(self.fx.pkg), 'abi' if main is cli.main else 'report'])
            self.assertEqual(ctx.exception.code, 2)

    def test_worker_and_sdk_agree(self):
        lib = self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0'
        for name, mutate in (('valid', lambda: None), ('tampered SDK', lambda: (self.fx.root / 'usr/bin/mongoose-sdk').write_bytes(b'x')),
                             ('wrong library', lambda: lib.write_bytes(b'y'))):
            with self.subTest(case=name):
                mutate()
                with self.seams():
                    worker = h.worker('/usr/lib/libmongoose_j2534.so', None, None, str(self.fx.pkg), self.fx.digest)
                code, sdk = self.run_cli('exports')
                self.assertEqual(worker['provenance']['eligible'], sdk['provenance']['eligible'])
                self.assertEqual(worker['provenance']['eligible'], name == 'valid')
                self.assertEqual(code == 0, name == 'valid')

    # -- parent validation of workers
    def isolated_with(self, stdout, returncode=0, node=None):
        done = subprocess.CompletedProcess([], returncode, stdout, '')
        with patch.object(h.subprocess, 'run', return_value=done):
            return h.isolated('/usr/lib/libmongoose_j2534.so', node, 5, None, str(self.fx.pkg), self.fx.digest,
                              self.parent())

    def test_malformed_worker_reports_fail_closed(self):
        check = self.fx.check()
        check.preload(); check.postload()
        good = check.report()
        for prov in (None, 'x', {}, {**good, 'recorded_package_sha256': '1' * 64}, {**good, 'eligible': False},
                     {**good, 'checkpoints': []}, {**good, 'library': None}):
            with self.subTest(prov=str(prov)[:40]):
                result = self.isolated_with(json.dumps({'ok': True, 'steps': [], 'provenance': prov}))
                self.assertFalse(result['ok']); self.assertTrue(result['provenance_problems'])
        result = self.isolated_with(json.dumps({'ok': True, 'steps': [], 'provenance': good}))
        self.assertTrue(result['ok'], result)
        result = self.isolated_with('not json')
        self.assertEqual(result['problem']['code'], 'worker_failed')

    def test_library_changed_between_bench_cycles(self):
        check = self.fx.check()
        check.preload(); check.postload(); check.before_open(); check.after_close()
        first = check.report(pv.STAGES)
        second = json.loads(json.dumps(first)); second['library']['fingerprint']['inode'] += 1
        cycles = iter([{'ok': True, 'steps': [{'operation': 'close', 'ok': True, 'ms': 1.0}], 'provenance': p} for p in (first, second)])
        report = {'usb': sample(), 'library': {'ok': True}, '_check': self.parent()}
        with patch.object(h.os, 'geteuid', return_value=1000), patch.object(h, 'visible_holders', return_value=[]), \
             patch.object(h, 'inventory', return_value=sample()), patch.object(h, 'isolated', side_effect=lambda *a: next(cycles)), \
             patch.object(h.time, 'sleep'):
            self.assertFalse(h.bench(report, '/usr/lib/libmongoose_j2534.so', NODE, 2, 5, str(self.fx.pkg), self.fx.digest))
        self.assertEqual(report['problem']['code'], 'provenance')
        self.assertIn('library changed between bench cycles', report['cycles'][1]['provenance_problems'])

    def test_bench_refuses_without_validated_parent_reference(self):
        report = {'usb': sample(), 'library': {'ok': True}, '_check': None}
        with patch.object(h.os, 'geteuid', return_value=1000), patch.object(h, 'visible_holders', return_value=[]), \
             patch.object(h, 'isolated') as run:
            self.assertFalse(h.bench(report, '/usr/lib/libmongoose_j2534.so', NODE, 1, 5, str(self.fx.pkg), self.fx.digest))
        run.assert_not_called()

    def test_report_parent_gate_blocks_worker(self):
        with patch.object(h, 'acceptance_check', self.factory(environment={'eligible': False, 'reasons': ['x']})), \
             patch.object(h, 'isolated') as run, patch.object(h, 'inventory', return_value=sample()), \
             patch.object(h, 'command', return_value=None):
            report = h.base_report('/usr/lib/libmongoose_j2534.so', str(self.fx.pkg), self.fx.digest)
        run.assert_not_called()
        self.assertEqual(report['library']['native_load'], 'not attempted')
        self.assertEqual(report['provenance']['mode'], 'acceptance'); self.assertFalse(report['provenance']['eligible'])
        self.assertIn('environment_ineligible', h.provenance_reasons(report)[0])

    # -- GPT-FU1-02: library continuity across bench cycles
    def changed_fingerprint(self):
        fp = list(self.parent().fingerprint)
        fp[3] += 1  # mtime differs
        return fp

    def test_worker_rejects_fingerprint_change_before_load(self):
        with self.seams():
            out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest,
                           self.changed_fingerprint())
        self.assertFalse(out['ok']); self.assertEqual(ops(), [])  # no Driver construction
        self.assertIn('library_fingerprint_changed', {r['code'] for r in out['provenance']['reasons']})

    def test_worker_rejects_change_before_open(self):
        lib = self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0'
        good = self.fx.maps()
        def maps():  # the library's metadata (ctime) changes while it is loaded, before the open
            os.chmod(lib, 0o600)
            return good()
        with self.seams(maps=maps):
            out = h.worker('/usr/lib/libmongoose_j2534.so', NODE, self.expected(), str(self.fx.pkg), self.fx.digest,
                           self.parent().fingerprint_list())
        self.assertFalse(out['ok']); self.assertEqual(ops(), ['construct'])  # loaded, never opened
        self.assertIn('provenance_before_open', [s['operation'] for s in out['steps']])
        codes = {(r['stage'], r['code']) for r in out['provenance']['reasons']}
        self.assertIn(('before_open', 'library_fingerprint_changed'), codes)  # checked against the parent's value

    def test_parent_passes_its_fingerprint_to_every_worker(self):
        parent = self.parent()
        with patch.object(h.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '{}', '')) as run:
            h.isolated('/usr/lib/libmongoose_j2534.so', NODE, 5, self.expected(), str(self.fx.pkg), self.fx.digest, parent)
        args = run.call_args.args[0]
        self.assertEqual(json.loads(args[args.index('--expect-library-fingerprint') + 1]), parent.fingerprint_list())

    def test_worker_cli_rejects_malformed_fingerprint(self):
        for bad in ('[1, true, 3, 4, 5]', '[1, 2, 3]', '"x"', '[1, 0, 3, 4, 5]'):
            with self.subTest(bad=bad), self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
                h.main(['--package', str(self.fx.pkg), '--package-sha256', self.fx.digest, '_worker',
                        '--expect-library-fingerprint', bad])
            self.assertEqual(ctx.exception.code, 2)

    def test_parent_stops_bench_when_library_changes_between_cycles(self):
        lib = self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0'
        calls = []
        def run_worker(args):
            if '--node' in args:
                calls.append(1)
                if len(calls) == 1:
                    os.chmod(lib, 0o600)  # after the first cycle's worker
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only', '--cycles', '3'),
                                       after_worker=run_worker)
        self.assertEqual(len(calls), 1)  # no second worker was started
        self.assertEqual(len(report['cycles']), 1); self.assertTrue(report['cycles'][0]['ok'])
        self.assertEqual(ops().count('open'), 1)  # no adapter operation after the change
        self.assertEqual(report['problem']['code'], 'provenance')
        self.assertEqual(report['acceptance']['outcome'], 'rejected')
        self.assertIn('library_changed', json.dumps(report['acceptance']['provenance']['reasons']))

    # -- GPT-FU1-03: authoritative acceptance results
    def test_report_without_adapter_is_software_provenance_only(self):
        code, report = self.run_health(*self.acc('report'), usb={'devices': [], 'unsupported_vendor_devices': []})
        a = report['acceptance']
        self.assertEqual((code, a['passed'], a['outcome']), (1, False, 'software_provenance_only'))
        self.assertTrue(a['provenance']['eligible'] and a['environment']['eligible'])
        self.assertEqual((a['operation']['completed'], a['operation']['problem'], a['operation']['adapter_tested']),
                         (False, 'no_device', False))
        self.assertNotIn('open', ops())

    def test_report_with_adapter_preflight(self):
        code, report = self.run_health(*self.acc('report'))
        a = report['acceptance']
        self.assertEqual((code, a['outcome'], a['operation']['adapter_tested']),
                         (0, 'software_provenance_and_preflight_accepted', False))
        self.assertIn('no adapter operation', a['note'])

    def test_bench_accepted_only_with_every_cycle(self):
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only', '--cycles', '2'))
        a = report['acceptance']
        self.assertEqual((code, a['outcome'], a['operation']['adapter_tested']), (0, 'adapter_bench_accepted', True))
        self.assertEqual(ops().count('open'), 2)
        self.assertTrue(all(c['ok'] and not c.get('provenance_problems') for c in report['cycles']))

    def test_bench_cycle_after_close_failure_rejects(self):
        # maps calls: library worker postload (1), cycle 1 postload (2), before_open (3), after_close (4)
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only', '--cycles', '2'),
                                       maps=self.maps_failing_on(4))
        a = report['acceptance']
        self.assertEqual((code, a['passed'], a['outcome']), (1, False, 'rejected'))
        self.assertFalse(a['provenance']['eligible'])
        self.assertIn('cycle 1', ' '.join(a['provenance']['reasons']))
        self.assertEqual(ops().count('open'), 1)  # no second cycle

    def test_bench_timeout_rejects(self):
        def timeout(args):
            if '--node' in args:
                raise subprocess.TimeoutExpired(args, 5)
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only'), worker_run=timeout)
        a = report['acceptance']
        self.assertEqual((code, a['outcome'], report['problem']['code']), (1, 'rejected', 'timeout'))
        self.assertFalse(a['provenance']['eligible'])

    def test_development_bench_never_claims_acceptance(self):
        code, report = self.run_health('bench', '--node', NODE, '--adapter-only')
        a = report['acceptance']
        self.assertEqual((code, a['passed'], a['outcome']), (0, False, 'development_only'))  # exit = operation only

    def test_expected_busy_refusal_is_distinguishable(self):
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only', '--expect-refusal', 'busy'),
                                       holders=[4242])
        a = report['acceptance']
        self.assertEqual((code, a['outcome'], a['operation']['adapter_tested']), (0, 'expected_refusal_confirmed', False))
        self.assertEqual(report['cycles'], []); self.assertNotIn('open', ops())
        Recorder.calls = []
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only', '--expect-refusal', 'busy'))
        self.assertEqual((code, report['problem']['code']), (1, 'expected_refusal_not_observed'))
        self.assertEqual(report['acceptance']['outcome'], 'software_provenance_only')
        self.assertNotIn('open', ops())  # no adapter operation when the refusal is missing
        code, report = self.run_health(*self.acc('bench', '--node', NODE, '--adapter-only'), holders=[4242])
        self.assertEqual((code, report['acceptance']['outcome'], report['problem']['code']),
                         (1, 'software_provenance_only', 'busy'))  # ordinary bench: a refusal is a failure

    def test_report_provenance_failure_never_passes(self):
        code, report = self.run_health(*self.acc('report'), ownership=self.fx.owners(version='0.2.2-1'))
        a = report['acceptance']
        self.assertEqual((code, a['outcome'], a['provenance']['eligible']), (1, 'rejected', False))
        self.assertNotIn('construct', ops())

    def test_sdk_summary_matches_exit_status(self):
        for args, overrides, outcome, code_expected in (
                (('exports',), {}, 'software_provenance_accepted', 0),
                (('probe', '--device', 'tty:' + NODE, '--adapter-only'), {}, 'adapter_probe_accepted', 0),
                (('exports',), {'environment': {'eligible': False, 'reasons': ['x']}}, 'rejected', 1),
                (('probe', '--device', 'tty:' + NODE, '--adapter-only'), {'maps': self.maps_failing_on(3)}, 'rejected', 1)):
            with self.subTest(args=args[0], outcome=outcome):
                Recorder.calls = []
                code, report = self.run_cli(*args, **overrides)
                a = report['acceptance']
                self.assertEqual((code, a['outcome'], a['passed']), (code_expected, outcome, code_expected == 0))
                self.assertEqual(a['provenance']['eligible'], outcome != 'rejected')
        out = io.StringIO()
        with patch.object(cli, 'Driver', Recorder), contextlib.redirect_stdout(out):
            code = cli.main(['exports'])
        a = json.loads(out.getvalue())['acceptance']
        self.assertEqual((code, a['outcome'], a['passed']), (0, 'development_only', False))

    # -- busy-port drill (O_PATH holder)
    def test_o_path_holder_is_detected_without_tty_open(self):
        # /dev/zero stands in for the tty; the holder's stdio goes to /dev/null, so the only descriptor that
        # can make it a holder of /dev/zero is the O_PATH one.
        target = '/dev/zero'
        self.assertNotIn(os.getpid(), h.visible_holders(target))
        holder = subprocess.Popen([sys.executable, '-I', '-c', HOLDER, target], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            def o_path_fds():
                found = []
                for fd in os.listdir(f'/proc/{holder.pid}/fd'):
                    try:
                        if os.readlink(f'/proc/{holder.pid}/fd/{fd}') != target:
                            continue
                        with open(f'/proc/{holder.pid}/fdinfo/{fd}') as info:
                            flags = int(info.read().split('flags:')[1].split()[0], 8)
                    except OSError:
                        continue
                    found.append(flags)
                return found
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not o_path_fds():
                time.sleep(0.05)
            flags = o_path_fds()
            self.assertTrue(flags and all(f & os.O_PATH for f in flags), flags)  # held only via O_PATH
            self.assertIn(holder.pid, h.visible_holders(target))
        finally:
            holder.kill(); holder.wait()
        self.assertNotIn(holder.pid, h.visible_holders(target))

if __name__ == '__main__':
    unittest.main()
