"""Repository consistency: the package builds the code that the tests exercise.

The PKGBUILD installs the SDK from a local tarball, not from this tree. If the two drift, the
repository tests pass while users get different code. Runs from the repository only (not in makepkg).
"""
import hashlib
from pathlib import Path
import re
import tarfile
import unittest

HERE = Path(__file__).resolve().parent
SDK_FILES = ('mongoose_j2534/__init__.py', 'mongoose_j2534/__main__.py', 'mongoose_j2534/abi.py',
             'mongoose_j2534/core.py', 'mongoose_j2534/health.py', 'test_sdk.py', 'test_health.py',
             'mongoose-sdk', 'mongoose-health')


def pkgbuild():
    text = (HERE / 'PKGBUILD').read_text()
    version = re.search(r'^pkgver=([0-9.]+)$', text, re.M).group(1)
    source = re.search(r'^source=\((.*?)\)$', text, re.M | re.S).group(1)
    sums = re.search(r'^sha256sums=\((.*?)\)$', text, re.M | re.S).group(1)
    names = [n.replace('${pkgver}', version) for n in re.findall(r"""['"]([^'"]+)['"]""", source)]
    return version, names, re.findall(r"'([0-9a-fA-F]{64}|SKIP)'", sums)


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

    def test_versions_agree(self):
        version, _, _ = pkgbuild()
        init = (HERE / 'mongoose_j2534/__init__.py').read_text()
        self.assertIn(f"__version__ = '{version}'", init)
        self.assertIn(f"'version': '{version}'", (HERE / 'mongoose-doctor').read_text())
        self.assertFalse([p.name for p in HERE.glob('mongoose-python-sdk-*.tar.gz')
                          if p.name != f'mongoose-python-sdk-{version}.tar.gz'], 'stale SDK tarball')


if __name__ == '__main__':
    unittest.main()
