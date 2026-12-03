"""Repository consistency: the package builds the code that the tests exercise.

The PKGBUILD installs the SDK from a local tarball, not from this tree. If the two drift, the
repository tests pass while users get different code. Runs from the repository only (not in makepkg).
"""
import hashlib
import shutil
import os
import json
from pathlib import Path
import re
import tarfile
import unittest

HERE = Path(__file__).resolve().parent
SDK_FILES = ('mongoose_j2534/__init__.py', 'mongoose_j2534/__main__.py', 'mongoose_j2534/abi.py',
             'mongoose_j2534/core.py', 'mongoose_j2534/health.py', 'mongoose_j2534/provenance.py',
             'test_sdk.py', 'test_health.py', 'test_native.py', 'test_provenance.py', 'test_acceptance.py',
             'mongoose-sdk', 'mongoose-health')
# Upstream tools that can put frames on a vehicle network, and the bridge service. Never in the default package.
TRANSMIT_CAPABLE = ('usr/bin/mongoose-client', 'usr/bin/mongoose-diag', 'usr/bin/mongoose-example-obd',
                    'usr/bin/mongoose-socketcan', 'usr/lib/systemd/system/mongoose-socketcan@.service')


def pkgbuild():
    text = (HERE / 'PKGBUILD').read_text()
    version = re.search(r'^pkgver=([0-9.]+)$', text, re.M).group(1)
    source = re.search(r'^source=\((.*?)\)$', text, re.M | re.S).group(1)
    sums = re.search(r'^sha256sums=\((.*?)\)$', text, re.M | re.S).group(1)
    names = [n.replace('${pkgver}', version) for n in re.findall(r"""['"]([^'"]+)['"]""", source)]
    return version, names, re.findall(r"'([0-9a-fA-F]{64}|SKIP)'", sums)


def manifest(name):
    body = re.search(rf'^{name}=\((.*?)^\)$', (HERE / 'PKGBUILD').read_text(), re.M | re.S).group(1)
    return body.split()


class PackagingTests(unittest.TestCase):
    def test_checksums_match_local_sources(self):
        version, names, sums = pkgbuild()
        self.assertEqual(len(names), len(sums))
        for name, digest in zip(names, sums):
            if '::' in name or name.startswith('git+'):
                self.assertEqual(digest, 'SKIP')  # pinned by commit and checked in prepare()
                continue
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest)

    def test_sdk_tarball_matches_tree(self):
        version, _, _ = pkgbuild()
        prefix = f'mongoose-python-sdk-{version}/'
        with tarfile.open(HERE / f'mongoose-python-sdk-{version}.tar.gz') as archive:
            members = {m.name[len(prefix):]: m for m in archive.getmembers() if m.isfile()}
            self.assertEqual(sorted(members), sorted(SDK_FILES))
            for name in SDK_FILES:
                with self.subTest(file=name):
                    self.assertEqual(archive.extractfile(members[name]).read(), (HERE / name).read_bytes())

    def test_default_package_has_no_transmit_tools(self):
        main, dev, can = manifest('_main_files'), manifest('_devtools_files'), manifest('_socketcan_files')
        self.assertFalse(set(TRANSMIT_CAPABLE) & set(main))
        for path in TRANSMIT_CAPABLE:
            with self.subTest(path=path):
                self.assertEqual((path in dev) + (path in can), 1)
        self.assertFalse(set(main) & set(dev) or set(main) & set(can) or set(dev) & set(can))
        self.assertIn('usr/lib/udev/rules.d/60-mongoose-j2534.rules', main)

    def test_socketcan_dropin_disables_restart(self):
        text = (HERE / 'socketcan-no-restart.conf').read_text()
        self.assertIn('[Service]\nRestart=no', text)
        pkgbuild = (HERE / 'PKGBUILD').read_text()
        self.assertIn('mongoose-socketcan@.service.d/10-cachyos-no-restart.conf', pkgbuild)
        self.assertNotRegex(pkgbuild, r'systemctl\s+(enable|start)|\binstall=')

    def test_stage_is_rebuilt_from_current_build(self):
        # GPT-MJ-05: a reused staging root packaged a stale library on `makepkg -f` without -C.
        text = (HERE / 'PKGBUILD').read_text()
        body = re.search(r'^_stage\(\) \{\n(.*?)^\}$', text, re.M | re.S).group(1)
        lines = [line.strip() for line in body.splitlines() if line.strip() and not line.strip().startswith('#')]
        self.assertTrue(lines[1].startswith('rm -rf "$stage"'), lines[:3])
        self.assertTrue(lines[2].startswith('DESTDIR="$stage" cmake --install'), lines[:3])
        self.assertIn('cmp -s "$srcdir/build/libmongoose_j2534.so.0.1.0" "$stage/usr/lib/libmongoose_j2534.so.0.1.0"', body)
        self.assertNotIn('if [[ ! -d "$stage" ]]', body)
        for function in ('check', 'package_mongoose-j2534-cachyos', 'package_mongoose-j2534-cachyos-devtools',
                         'package_mongoose-j2534-cachyos-socketcan'):
            with self.subTest(function=function):
                fn = re.search(rf'^{re.escape(function)}\(\) \{{\n(.*?)^\}}$', text, re.M | re.S).group(1)
                self.assertRegex(fn, r'(?m)^\s*_stage\s*$')

    def test_readme_busy_drill_uses_the_tested_o_path_holder(self):
        from test_acceptance import HOLDER
        readme = (HERE / 'README.md').read_text()
        self.assertIn(f"python3 -I -c '{HOLDER}' /dev/ttyACM0 &", readme)
        self.assertNotRegex(readme, r'(?m)^\s*[0-9]+\. .*`screen /dev/tty')  # no screen-based step
        self.assertIn('does **not** test the upstream driver', readme)

    def readme_step2(self):
        readme = (HERE / 'README.md').read_text()
        block = re.search(r'```bash\n(\s*\( set -euo pipefail  # FU-1 standalone check\n.*?)\n\s*```', readme, re.S)
        self.assertIsNotNone(block, 'README step 2 block not found')
        return '\n'.join(line[3:] if line.startswith('   ') else line for line in block.group(1).splitlines())

    def test_readme_step2_never_executes_archive_code(self):
        step = self.readme_step2()
        self.assertNotIn('bsdtar', step)
        self.assertNotIn('mktemp', step)
        self.assertIn('python3 -I "$repo/cachyos-driver/mongoose_j2534/provenance.py"', step)

    @unittest.skipUnless((HERE.parent / '.git').exists() and shutil.which('bash') and shutil.which('git'),
                         'needs the Git checkout and bash')
    def test_readme_step2_fails_closed(self):
        """GPT-FU1-01: a mismatched or invalid digest cannot reach execution of code from the archive."""
        import io, subprocess, tarfile, tempfile
        step = self.readme_step2()
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / 'ARCHIVE-CODE-EXECUTED'
            trap = f'open({str(marker)!r}, "w").write("x")\n'.encode()
            pkg = Path(tmp) / 'mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar'
            with tarfile.open(pkg, 'w') as tar:
                for name in ('usr/lib/python3.13/site-packages/mongoose_j2534/provenance.py', 'provenance.py'):
                    info = tarfile.TarInfo(name); info.size = len(trap)
                    tar.addfile(info, io.BytesIO(trap))
            right = hashlib.sha256(pkg.read_bytes()).hexdigest()
            for label, pinned in (('mismatch', '0' * 64), ('invalid', 'not-a-digest'), ('missing', ''),
                                  ('uppercase', right.upper()), ('recorded', right)):
                with self.subTest(case=label):
                    script = (f'repo={str(HERE.parent)!r}\npkg={str(pkg)!r}\npinned={pinned!r}\n'
                              'acc=(--package "$pkg" --package-sha256 "$pinned")\n' + step + '\n')
                    result = subprocess.run(['bash', '-c', script], cwd=tmp, capture_output=True, text=True,
                                            env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LC_ALL': 'C'})
                    status = re.search(r'step2-exit=([0-9]+)', result.stdout)  # the status the README tells you to read
                    self.assertIsNotNone(status, result.stdout + result.stderr)
                    self.assertNotEqual(status.group(1), '0', result.stdout + result.stderr)
                    self.assertFalse(marker.exists(), 'code from the supplied archive was executed')
                    report = Path(tmp) / 'accept-00-provenance.json'
                    if report.exists():
                        data = json.loads(report.read_text())
                        self.assertFalse(data['eligible'])
                        if label == 'mismatch':
                            self.assertIn('package_digest_mismatch', {r['code'] for r in data['reasons']})
                        report.unlink()

    def test_provenance_dependencies_declared(self):
        text = (HERE / 'PKGBUILD').read_text()
        body = re.search(r'^package_mongoose-j2534-cachyos\(\) \{\n(.*?)^\}$', text, re.M | re.S).group(1)
        self.assertRegex(body, r'depends=\([^)]*\blibarchive\b')
        self.assertIn('test_provenance test_acceptance', text)

    def test_versions_agree(self):
        version, _, _ = pkgbuild()
        init = (HERE / 'mongoose_j2534/__init__.py').read_text()
        self.assertIn(f"__version__ = '{version}'", init)
        self.assertIn(f"'version': '{version}'", (HERE / 'mongoose-doctor').read_text())
        self.assertFalse([p.name for p in HERE.glob('mongoose-python-sdk-*.tar.gz')
                          if p.name != f'mongoose-python-sdk-{version}.tar.gz'], 'stale SDK tarball')


if __name__ == '__main__':
    unittest.main()
