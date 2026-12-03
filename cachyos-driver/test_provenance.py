"""FU-1 provenance tests. Synthetic file trees and package archives only: no adapter, no native library.

The package fixture is an uncompressed tar, so a stand-in `bsdtar` (cat) can play the decompression role;
real bsdtar is exercised when /usr/bin/bsdtar exists. Ownership and /proc/self/maps are injected seams.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import unittest.mock
from mongoose_j2534 import provenance as pv

PY = 'usr/lib/python3.13/site-packages/mongoose_j2534'
VERSION = '0.2.3'
PKGVER = VERSION + '-1'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def script(directory, name, body):
    path = Path(directory) / name
    path.write_text('#!/bin/sh\n' + body + '\n')
    path.chmod(0o755)
    return str(path)


class Fixture:
    """An installed tree under root/ and a package archive describing it."""

    def __init__(self, base):
        self.base = Path(base)
        self.root = self.base / 'root'
        self.tools = self.base / 'tools'
        self.tools.mkdir()
        self.cat = script(self.tools, 'bsdtar-cat', 'exec cat')
        self.files = {
            'usr/lib/libmongoose_j2534.so.0.1.0': b'\x7fELF stripped library fixture',
            f'{PY}/__init__.py': f"__version__ = '{VERSION}'\n".encode(),
            f'{PY}/__main__.py': b'main\n', f'{PY}/abi.py': b'abi\n', f'{PY}/core.py': b'core\n',
            f'{PY}/health.py': b'health\n', f'{PY}/provenance.py': b'provenance\n',
            f'{PY}/__pycache__/core.cpython-313.pyc': b'\x00pyc core',
            f'{PY}/__pycache__/health.cpython-313.pyc': b'\x00pyc health',
            'usr/bin/mongoose-sdk': b'#!/usr/bin/python3 -I\nsdk\n',
            'usr/bin/mongoose-health': b'#!/usr/bin/python3 -I\nhealth\n',
            'usr/bin/mongoose-doctor': b'#!/usr/bin/python3\ndoctor\n',
        }
        self.links = {'usr/lib/libmongoose_j2534.so': 'libmongoose_j2534.so.0',
                      'usr/lib/libmongoose_j2534.so.0': 'libmongoose_j2534.so.0.1.0'}
        for name, data in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for name, target in self.links.items():
            (self.root / name).symlink_to(target)
        self.pkg = self.base / 'mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar'
        self.write_package()

    def pkginfo(self, name='mongoose-j2534-cachyos', arch='x86_64', pkgver=PKGVER, extra=''):
        return f'pkgname = {name}\npkgbase = mongoose-j2534-cachyos\npkgver = {pkgver}\narch = {arch}\n{extra}'.encode()

    def write_package(self, *, pkginfo=None, drop=(), replace=None, extra=()):
        """extra: (name, kind, payload) entries appended after the normal ones (kind file/symlink/dir/fifo)."""
        replace = replace or {}
        entries = [('.PKGINFO', 'file', pkginfo if pkginfo is not None else self.pkginfo()),
                   ('.BUILDINFO', 'file', b'format = 2\n')]
        for d in sorted({str(Path(n).parent) for n in list(self.files) + list(self.links)}):
            entries.append((d, 'dir', None))
        entries += [(n, 'file', replace.get(n, d)) for n, d in self.files.items()]
        entries += [(n, 'symlink', t) for n, t in self.links.items()]
        entries = [e for e in entries if e[0] not in drop] + list(extra)
        with tarfile.open(self.pkg, 'w', format=tarfile.PAX_FORMAT) as tar:
            for name, kind, payload in entries:
                info = tarfile.TarInfo(name)
                if kind == 'file':
                    info.size = len(payload)
                    tar.addfile(info, io.BytesIO(payload))
                    continue
                info.type = {'symlink': tarfile.SYMTYPE, 'dir': tarfile.DIRTYPE, 'fifo': tarfile.FIFOTYPE,
                             'hardlink': tarfile.LNKTYPE}[kind]
                if kind in ('symlink', 'hardlink'):
                    info.linkname = payload
                tar.addfile(info)
        self.digest = sha(self.pkg.read_bytes())

    def owners(self, version=PKGVER, owner='mongoose-j2534-cachyos'):
        return lambda paths: ([owner] * len(paths), version)

    def maps(self, *extra, path=None, include=True):
        st = os.stat(self.root / 'usr/lib/libmongoose_j2534.so.0.1.0')
        path = path or str(self.root / 'usr/lib/libmongoose_j2534.so.0.1.0')
        dev = f'{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}'
        lines = ['7f0000000000-7f0000001000 rw-p 00000000 00:00 0 ',
                 '7f0000002000-7f0000003000 r--p 00000000 08:01 123 /usr/lib/libc.so.6']
        if include:
            lines += [f'7f0000010000-7f0000011000 r--p 00000000 {dev} {st.st_ino}                {path}',
                      f'7f0000011000-7f0000012000 r-xp 00001000 {dev} {st.st_ino}                {path}']
        return lambda: '\n'.join(lines + list(extra)) + '\n'

    def check(self, *, digest=None, environment=None, ownership=None, maps=None, library=pv.DEFAULT_LIBRARY,
              bsdtar=None, **kwargs):
        return pv.AcceptanceCheck.from_package(
            str(self.pkg), self.digest if digest is None else digest, bsdtar=bsdtar or self.cat,
            library=library, root=str(self.root),
            environment={'eligible': True, 'reasons': []} if environment is None else environment,
            ownership=ownership or self.owners(), maps=maps or self.maps(), **kwargs)


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fx = Fixture(self.tmp.name)

    def codes(self, check):
        return {r['code'] for r in check.reasons}

    def preload_fails(self, check, code):
        self.assertFalse(check.preload())
        self.assertIn(code, self.codes(check))
        self.assertFalse(check.report()['eligible'])
        return check

    def reference_error(self, code, **kwargs):
        with self.assertRaises(pv.ProvenanceError) as ctx:
            pv.build_reference(str(self.fx.pkg), self.fx.digest, bsdtar=self.fx.cat, **kwargs)
        self.assertEqual(ctx.exception.code, code)

    # -- trusted package
    def test_valid_package_all_stages(self):
        check = self.fx.check()
        self.assertTrue(check.preload())
        for stage in (check.postload, check.before_open, check.after_close):
            self.assertTrue(stage())
        report = check.report(pv.STAGES)
        self.assertTrue(report['eligible'], report['reasons'])
        self.assertEqual(report['recorded_package_sha256'], self.fx.digest)
        self.assertEqual(report['package']['version'], PKGVER)
        self.assertEqual(report['library']['observed_sha256'], report['library']['expected_sha256'])
        self.assertEqual([c['stage'] for c in report['checkpoints']], list(pv.STAGES))

    def test_required_stages_must_all_run(self):
        check = self.fx.check()
        self.assertTrue(check.preload())
        self.assertFalse(check.report(pv.STAGES)['eligible'])  # postload etc. never ran

    def test_incorrect_digest_never_falls_back(self):
        check = self.fx.check(digest='0' * 64)
        self.preload_fails(check, 'package_digest_mismatch')
        report = check.report()
        self.assertEqual((report['mode'], report['recorded_package_sha256']), ('acceptance', '0' * 64))
        for bad in ('ABC', 'A' * 64, '', ' ' + '0' * 64):
            self.preload_fails(self.fx.check(digest=bad), 'recorded_digest_invalid')

    def test_reference_reports_build_digest_not_a_computed_one(self):
        ref = pv.build_reference(str(self.fx.pkg), self.fx.digest, bsdtar=self.fx.cat)
        self.assertEqual(ref.package_sha256, self.fx.digest)
        with self.assertRaises(AttributeError):
            ref.library_sha256 = '0' * 64

    def test_wrong_name_or_architecture(self):
        self.fx.write_package(pkginfo=self.fx.pkginfo(name='mongoose-j2534-cachyos-devtools'))
        self.reference_error('wrong_package')
        self.fx.write_package(pkginfo=self.fx.pkginfo(arch='i686'))
        self.reference_error('wrong_architecture')

    def test_malformed_pkginfo(self):
        for info in (self.fx.pkginfo(extra='pkgver = 9.9-1\n'), self.fx.pkginfo(pkgver='bad'), b'\xff\xfe',
                     b'pkgname = mongoose-j2534-cachyos\narch = x86_64\n'):
            with self.subTest(info=info[:20]):
                self.fx.write_package(pkginfo=info)
                self.reference_error('pkginfo_invalid')

    def test_incorrect_versions(self):
        self.fx.write_package(pkginfo=self.fx.pkginfo(pkgver='0.2.4-1'))
        self.reference_error('sdk_version_mismatch')  # archive SDK says 0.2.3
        self.fx.write_package()
        self.preload_fails(self.fx.check(ownership=self.fx.owners(version='0.2.2-1')), 'installed_version_mismatch')

    def test_missing_members(self):
        cases = {'usr/lib/libmongoose_j2534.so.0.1.0': 'library_member_missing', '.PKGINFO': 'pkginfo_missing',
                 'usr/bin/mongoose-health': 'entry_point_missing', f'{PY}/provenance.py': 'sdk_member_missing',
                 'usr/lib/libmongoose_j2534.so': 'library_link_invalid'}
        for member, code in cases.items():
            with self.subTest(member=member):
                self.fx.write_package(drop=(member,))
                self.reference_error(code)

    def test_duplicate_and_invalid_member_types(self):
        lib = 'usr/lib/libmongoose_j2534.so.0.1.0'
        cases = [((lib, 'file', b'second copy'),), ((f'{PY}/evil', 'dir', None),),
                 ((f'{PY}/hook.pth', 'file', b'import os'),), ((f'{PY}/x.py', 'symlink', 'core.py'),),
                 (('../escape', 'file', b'x'),)]
        codes = ['duplicate_member', 'sdk_members_invalid', 'sdk_members_invalid', 'member_type_invalid',
                 'invalid_member_name']
        for extra, code in zip(cases, codes):
            with self.subTest(code=code, name=extra[0][0]):
                self.fx.write_package(extra=extra)
                self.reference_error(code)
        self.fx.write_package(drop=(lib,), extra=((lib, 'symlink', 'elsewhere.so'),))
        self.reference_error('member_type_invalid')
        self.fx.write_package(drop=(lib,), extra=((lib, 'fifo', None),))
        self.reference_error('member_type_invalid')

    # -- bounded, normalized tool execution
    def test_oversized_extraction_output(self):
        big = script(self.fx.tools, 'bsdtar-big', 'head -c 2000000 /dev/zero')
        with self.assertRaises(pv.ProvenanceError) as ctx:
            pv.build_reference(str(self.fx.pkg), self.fx.digest, bsdtar=big, tar_limit=1_000_000)
        self.assertEqual(ctx.exception.code, 'output_too_large')

    def test_extraction_timeout(self):
        slow = script(self.fx.tools, 'bsdtar-slow', 'sleep 30')
        with self.assertRaises(pv.ProvenanceError) as ctx:
            pv.build_reference(str(self.fx.pkg), self.fx.digest, bsdtar=slow, timeout=0.5)
        self.assertEqual(ctx.exception.code, 'tool_timeout')

    def test_tool_errors_are_normalized(self):
        failing = script(self.fx.tools, 'bsdtar-fail', 'echo "bsdtar: /home/me/x: Not found in archive" >&2; exit 1')
        for tool, code in ((failing, 'tool_failed'), (str(self.fx.tools / 'absent'), 'tool_missing')):
            with self.subTest(code=code), self.assertRaises(pv.ProvenanceError) as ctx:
                pv.build_reference(str(self.fx.pkg), self.fx.digest, bsdtar=tool)
            self.assertEqual(ctx.exception.code, code)
            self.assertIsInstance(ctx.exception, ValueError)
        check = self.fx.check(bsdtar=failing)
        self.preload_fails(check, 'tool_failed')
        self.assertNotIn('/home/me', json.dumps(check.report()))  # private path redacted

    # -- installed SDK (F1)
    def test_modified_sdk_source_bytecode_and_wrapper(self):
        cases = {f'{PY}/core.py': 'sdk_source_modified', f'{PY}/__pycache__/core.cpython-313.pyc': 'sdk_bytecode_modified',
                 'usr/bin/mongoose-health': 'entry_point_modified'}
        for member, code in cases.items():
            with self.subTest(member=member):
                path = self.fx.root / member
                original = path.read_bytes()
                path.write_bytes(original + b'# tampered')
                try:
                    self.preload_fails(self.fx.check(), code)
                finally:
                    path.write_bytes(original)
        (self.fx.root / f'{PY}/abi.py').unlink()
        self.preload_fails(self.fx.check(), 'sdk_source_missing')

    def test_unexpected_module_artifacts(self):
        cases = [(f'{PY}/evil.py', 'unexpected_module_artifact'),
                 (f'{PY}/evil.cpython-313-x86_64-linux-gnu.so', 'unexpected_module_artifact'),
                 (f'{PY}/__pycache__/abi.cpython-313.opt-1.pyc', 'unexpected_module_artifact'),
                 (f'{PY}/hook.pth', 'unexpected_module_artifact'), (f'{PY}/notes.txt', 'unexpected_file')]
        for name, code in cases:
            with self.subTest(name=name):
                path = self.fx.root / name
                path.write_bytes(b'x')
                try:
                    self.preload_fails(self.fx.check(), code)
                finally:
                    path.unlink()
        sub = self.fx.root / PY / 'subpkg'
        sub.mkdir()
        self.preload_fails(self.fx.check(), 'unexpected_module_artifact')
        sub.rmdir()
        (self.fx.root / PY / 'link.py').symlink_to('core.py')
        self.preload_fails(self.fx.check(), 'unexpected_module_artifact')

    def test_running_sdk_must_be_the_verified_copy(self):
        site = str(self.fx.root / PY).rsplit('/', 1)[0]
        ok = self.fx.check(running_sdk_root=site, loaded_files=[str(self.fx.root / PY / 'core.py')])
        self.assertTrue(ok.preload(), ok.reasons)
        self.preload_fails(self.fx.check(running_sdk_root=self.tmp.name), 'running_sdk_unverified')
        stray = self.fx.base / 'elsewhere.py'
        stray.write_text('x')
        self.preload_fails(self.fx.check(running_sdk_root=site, loaded_files=[str(stray)]), 'running_module_unverified')

    # -- native library
    def test_incorrect_library_hash(self):
        (self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0').write_bytes(b'other library')
        self.preload_fails(self.fx.check(), 'library_hash_mismatch')

    def test_incorrect_resolved_path_and_override(self):
        other = self.fx.root / 'usr/lib/other.so'
        other.write_bytes(self.fx.files['usr/lib/libmongoose_j2534.so.0.1.0'])  # identical bytes
        link = self.fx.root / 'usr/lib/libmongoose_j2534.so.0'
        link.unlink()
        link.symlink_to('other.so')
        self.preload_fails(self.fx.check(), 'library_path_unexpected')
        link.unlink()
        link.symlink_to('libmongoose_j2534.so.0.1.0')
        self.preload_fails(self.fx.check(library='/usr/lib/libmongoose_j2534.so.0.1.0'), 'library_override')
        fifo = self.fx.root / 'usr/lib/fifo.so'
        os.mkfifo(fifo)
        (self.fx.root / 'usr/lib/libmongoose_j2534.so').unlink()
        (self.fx.root / 'usr/lib/libmongoose_j2534.so').symlink_to('fifo.so')
        self.preload_fails(self.fx.check(), 'library_unavailable')

    def test_ownership_failures_keep_expected_hash(self):
        def failing(paths):
            raise pv.ProvenanceError('tool_failed', 'pacman exit 1: error: No package owns /usr/lib/x')
        check = self.preload_fails(self.fx.check(ownership=failing), 'owner_query_failed')
        report = check.report()
        self.assertIsNotNone(report['library']['expected_sha256'])
        self.assertNotIn('reference_missing', self.codes(check))  # the reference itself was valid
        self.preload_fails(self.fx.check(ownership=self.fx.owners(owner='other-package')), 'owner_mismatch')

    def test_environment_ineligible(self):
        self.preload_fails(self.fx.check(environment={'eligible': False, 'reasons': ['LD_PRELOAD set']}),
                           'environment_ineligible')

    # -- mappings (F2)
    def test_mapping_identity(self):
        check = self.fx.check()
        self.assertTrue(check.preload())
        lib = self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0'
        st = os.stat(lib)
        dev = f'{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}'
        cases = {
            'mapping_missing': self.fx.maps(include=False),
            'mapping_conflict': self.fx.maps(f'7f00 r-xp 0 {dev} {st.st_ino + 1}   /tmp/libmongoose_j2534.so.0.1.0'),
            'mapping_deleted': self.fx.maps(f'7f00 r-xp 0 {dev} {st.st_ino}   {lib} (deleted)'),
            'mapping_path_mismatch': self.fx.maps(path='/opt/copy of libmongoose_j2534.so'),
            'maps_unparseable': lambda: '7f00 r-xp 0 zz:01 12 /x\n',
        }
        for code, maps in cases.items():
            with self.subTest(code=code):
                check.maps = maps
                self.assertFalse(check.postload())
                self.assertIn(code, self.codes(check))

    def test_maps_parsing(self):
        text = ('00400000-00401000 r-xp 00000000 103:0a 4242 /path with  spaces/libmongoose_j2534.so.0.1.0\n'
                '00402000-00403000 r--p 00000000 fd:01 7 /usr/lib/x.so (deleted)\n'
                '00404000-00405000 rw-p 00000000 00:00 0 \n')
        entries = pv.parse_maps(text)
        self.assertEqual(entries[0], (os.makedev(0x103, 0x0a), 4242, '/path with  spaces/libmongoose_j2534.so.0.1.0', False))
        self.assertEqual(entries[1][2:], ('/usr/lib/x.so', True))
        self.assertEqual(len(entries), 2)

    def test_file_replacement_after_verification(self):
        lib = self.fx.root / 'usr/lib/libmongoose_j2534.so.0.1.0'
        data = lib.read_bytes()
        for name, mutate in (('new inode, same bytes', lambda: (lib.unlink(), lib.write_bytes(data))),
                             ('metadata change (ctime)', lambda: os.chmod(lib, 0o600)),
                             ('content change', lambda: lib.write_bytes(data[:-1] + b'X'))):
            with self.subTest(name=name):
                check = self.fx.check()
                self.assertTrue(check.preload())
                mutate()
                check.maps = self.fx.maps()
                self.assertFalse(check.postload())
                self.assertIn('library_changed', self.codes(check))
                if lib.read_bytes() != data:
                    lib.write_bytes(data)

    # -- reports
    def test_report_redacts_private_paths_and_has_limitations(self):
        check = self.fx.check()
        check.preload()
        text = json.dumps(check.report())
        self.assertNotIn(self.tmp.name, text)
        self.assertIn('mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar', text)  # basename only
        self.assertTrue(check.report()['limitations'])
        self.assertEqual(pv.redact('see /home/user/x and /usr/lib/y'), 'see <path> and /usr/lib/y')

    def test_development_report_is_ineligible(self):
        report = pv.development_report()
        self.assertEqual((report['mode'], report['eligible']), ('development', False))

    def test_validate_worker_reports(self):
        check = self.fx.check()
        for stage in (check.preload, check.postload):
            self.assertTrue(stage())
        good = check.report()
        self.assertEqual(pv.validate_report(good, check.reference, pv.STAGES[:2]), [])
        bad_cases = [None, [], {}, {**good, 'mode': 'development'}, {**good, 'eligible': 'true'},
                     {**good, 'recorded_package_sha256': '1' * 64},
                     {**good, 'library': {**good['library'], 'observed_sha256': '2' * 64}},
                     {**good, 'library': 'x'}, {**good, 'checkpoints': good['checkpoints'][:1]},
                     {**good, 'checkpoints': 'x'},
                     {**good, 'checkpoints': good['checkpoints'] + [{'stage': 'after_close', 'ok': False}]}]
        for bad in bad_cases:
            with self.subTest(bad=str(bad)[:60]):
                self.assertTrue(pv.validate_report(bad, check.reference, pv.STAGES[:2]))
        self.assertTrue(pv.validate_report(good, check.reference, pv.STAGES))  # missing before_open/after_close

    # -- GPT-FU1-04: strict parent-side validation
    def good_report(self, stages=pv.STAGES[:2]):
        check = self.fx.check()
        for stage in [check.preload, check.postload, check.before_open, check.after_close][:len(stages)]:
            self.assertTrue(stage())
        return check, check.report(stages)

    def assert_rejected(self, report, check, stages=pv.STAGES[:2], **kwargs):
        problems = pv.validate_report(report, check.reference, stages, **kwargs)
        self.assertTrue(problems, report if not isinstance(report, dict) else {k: report.get(k) for k in ('checkpoints', 'eligible')})
        return problems

    def test_strict_report_accepts_only_consistent_reports(self):
        check, good = self.good_report()
        self.assertEqual(pv.validate_report(good, check.reference, pv.STAGES[:2],
                                            expected_resolved=pv.redact(check.resolved),
                                            expected_fingerprint=check.fingerprint), [])
        check4, good4 = self.good_report(pv.STAGES)
        self.assertEqual(pv.validate_report(good4, check4.reference, pv.STAGES), [])

    def test_strict_report_fields_and_types(self):
        check, good = self.good_report()
        for field in ('mode', 'eligible', 'required_stages', 'checkpoints', 'reasons', 'recorded_package_sha256',
                      'package', 'library', 'limitations'):
            with self.subTest(missing=field):
                self.assert_rejected({k: v for k, v in good.items() if k != field}, check)
        for bad in (None, [], 'x', 1, {}, {**good, 'eligible': 'true'}, {**good, 'eligible': 1},
                    {**good, 'mode': 'development'}, {**good, 'recorded_package_sha256': '1' * 64},
                    {**good, 'required_stages': list(pv.STAGES)}, {**good, 'package': 'x'},
                    {**good, 'package': {**good['package'], 'version': '0.2.2-1'}},
                    {**good, 'library': None}, {**good, 'library': []}, {**good, 'reasons': 'x'},
                    {**good, 'reasons': [{'detail': 'no code'}]}):
            with self.subTest(bad=str(bad)[:50]):
                self.assert_rejected(bad, check)

    def test_strict_report_library_identity(self):
        check, good = self.good_report()
        lib = good['library']
        fp = lib['fingerprint']
        for name, library in (
                ('expected hash', {**lib, 'expected_sha256': '0' * 64}), ('observed hash', {**lib, 'observed_sha256': '0' * 64}),
                ('no resolved', {**lib, 'resolved': None}), ('no fingerprint', {**lib, 'fingerprint': None}),
                ('missing field', {**lib, 'fingerprint': {k: v for k, v in fp.items() if k != 'ctime_ns'}}),
                ('extra field', {**lib, 'fingerprint': {**fp, 'x': 1}}),
                ('bool inode', {**lib, 'fingerprint': {**fp, 'inode': True}}),
                ('str size', {**lib, 'fingerprint': {**fp, 'size': '29'}}),
                ('negative', {**lib, 'fingerprint': {**fp, 'mtime_ns': -1}}),
                ('device format', {**lib, 'fingerprint': {**fp, 'device': 'fd01'}})):
            with self.subTest(name=name):
                self.assert_rejected({**good, 'library': library}, check)
        self.assert_rejected(good, check, expected_resolved='/usr/lib/other.so')
        other = list(check.fingerprint); other[4] += 1
        self.assertIn('worker library fingerprint differs from the parent-verified fingerprint',
                      self.assert_rejected(good, check, expected_fingerprint=other))

    def test_strict_report_checkpoints(self):
        check, good = self.good_report()
        pre, post = good['checkpoints']
        cases = {
            'duplicate (later entry would overwrite)': [pre, {'stage': 'preload', 'ok': False}, post],
            'duplicate ok entries': [pre, post, post],
            'out of order': [post, pre],
            'unknown stage': [pre, post, {'stage': 'between_cycles', 'ok': True}],
            'missing required': [pre],
            'non-bool ok': [pre, {'stage': 'postload', 'ok': 'true'}],
            'int ok': [pre, {'stage': 'postload', 'ok': 1}],
            'extra key': [pre, {**post, 'note': 'x'}],
            'non-str stage': [pre, {'stage': ['postload'], 'ok': True}],
            'failed': [pre, {'stage': 'postload', 'ok': False}],
            'not a list': {'preload': True, 'postload': True},
        }
        for name, checkpoints in cases.items():
            with self.subTest(name=name):
                self.assert_rejected({**good, 'checkpoints': checkpoints}, check)

    def test_strict_report_eligibility_consistency(self):
        check, good = self.good_report()
        reason = {'stage': 'postload', 'code': 'mapping_conflict', 'detail': 'x'}
        self.assertIn('worker report claims eligibility that contradicts its reasons or checkpoints',
                      self.assert_rejected({**good, 'reasons': [reason]}, check))
        self.assertIn('worker report is ineligible without any reason',
                      self.assert_rejected({**good, 'eligible': False}, check))

    def test_strict_report_never_raises(self):
        import random
        check, good = self.good_report()
        rng = random.Random(1234)
        values = [None, True, 0, -1, 1.5, '', 'x', [], {}, [None], {'a': []}, '0' * 64, [{'stage': [], 'ok': {}}]]
        for _ in range(500):
            report = json.loads(json.dumps(good))
            for _ in range(rng.randint(1, 4)):
                target = report
                path = rng.choice([('mode',), ('eligible',), ('checkpoints',), ('reasons',), ('library',),
                                   ('library', 'fingerprint'), ('library', 'resolved'), ('package',),
                                   ('package', 'version'), ('required_stages',)])
                for key in path[:-1]:
                    target = target.get(key) if isinstance(target, dict) else None
                if isinstance(target, dict):
                    target[path[-1]] = rng.choice(values)
            result = pv.validate_report(report, check.reference, pv.STAGES[:2], expected_fingerprint=check.fingerprint)
            self.assertIsInstance(result, list)

    def test_strict_report_contains_unexpected_exceptions(self):
        check, good = self.good_report()
        class Hostile(dict):
            def __getitem__(self, key):
                raise RuntimeError('hostile value')
        result = pv.validate_report(Hostile(good), check.reference, pv.STAGES[:2])
        self.assertEqual(result, ['worker provenance report malformed (RuntimeError)'])

    # -- GPT-FU1-01: standalone verifier fails closed
    def run_standalone(self, *args):
        out = io.StringIO()
        with unittest.mock.patch.object(pv, 'BSDTAR', self.marker_tool), contextlib.redirect_stdout(out):
            code = pv.main(list(args))
        return code, json.loads(out.getvalue())

    def test_standalone_mismatched_digest_never_reaches_bsdtar(self):
        marker = self.fx.base / 'bsdtar-ran'
        self.marker_tool = script(self.fx.tools, 'bsdtar-marker', f'touch {marker}; exec cat')
        for digest in ('0' * 64, sha(b'other'), '', 'ABC', self.fx.digest.upper()):
            with self.subTest(digest=digest[:8]):
                code, report = self.run_standalone('--package', str(self.fx.pkg), '--package-sha256', digest)
                self.assertEqual(code, 1); self.assertFalse(report['eligible'])
                self.assertFalse(marker.exists())  # no tool ever read the archive
        code, report = self.run_standalone('--package', str(self.fx.pkg), '--package-sha256', self.fx.digest)
        self.assertTrue(marker.exists())  # with the recorded digest the archive is read ...
        self.assertEqual(code, 1)  # ... and this fixture's provenance.py is not the running verifier
        self.assertIn('verifier_source_mismatch', {r['code'] for r in report['reasons']})

    def test_standalone_exit_codes(self):
        self.marker_tool = self.fx.cat
        with self.assertRaises(SystemExit) as ctx, contextlib.redirect_stderr(io.StringIO()):
            pv.main(['--package', str(self.fx.pkg)])
        self.assertEqual(ctx.exception.code, 2)
        with unittest.mock.patch.object(pv.AcceptanceCheck, 'from_package', side_effect=RuntimeError('boom /home/x/y')):
            code, report = self.run_standalone('--package', str(self.fx.pkg), '--package-sha256', self.fx.digest)
        self.assertEqual(code, 3); self.assertFalse(report['eligible'])
        self.assertNotIn('/home/x', report['internal_error'])

    def test_standalone_cli(self):
        script_path = Path(pv.__file__)
        p = subprocess.run([sys.executable, '-I', str(script_path), '--package', str(self.fx.pkg)],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        p = subprocess.run([sys.executable, '-I', str(script_path), '--package', str(self.fx.pkg),
                            '--package-sha256', 'not-a-digest'], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        report = json.loads(p.stdout)
        self.assertFalse(report['eligible'])
        self.assertIn('recorded_digest_invalid', {r['code'] for r in report['reasons']})

    @unittest.skipUnless(os.access('/usr/bin/bsdtar', os.X_OK), 'real bsdtar not installed')
    def test_real_bsdtar_zstd_archive(self):
        zst = self.fx.base / 'real.pkg.tar.zst'
        subprocess.run(['/usr/bin/bsdtar', '--zstd', '-cf', str(zst), '@' + str(self.fx.pkg)], check=True)
        ref = pv.build_reference(str(zst), sha(zst.read_bytes()))
        self.assertEqual(ref.library_sha256, sha(self.fx.files['usr/lib/libmongoose_j2534.so.0.1.0']))
        bad = self.fx.base / 'corrupt.pkg.tar.zst'
        bad.write_bytes(zst.read_bytes()[:40])
        with self.assertRaises(pv.ProvenanceError) as ctx:
            pv.build_reference(str(bad), sha(bad.read_bytes()))
        self.assertIn(ctx.exception.code, ('tool_failed', 'archive_unreadable'))


if __name__ == '__main__':
    unittest.main()
