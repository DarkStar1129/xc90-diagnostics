import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from fu1_provenance import MEMBER, PACKAGE, package_reference, verify, recheck


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extract_fixture(stream, name):
    stream.seek(0)
    with tarfile.open(fileobj=stream, mode='r:*') as archive:
        return archive.extractfile(name).read()


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lib = self.root / 'lib.so.0.1.0'
        self.lib.write_bytes(b'fixture stripped library')
        self.link = self.root / 'lib.so'
        self.link.symlink_to(self.lib)
        self.pkg = self.root / 'fixture.tar'
        self.write_package()
        self.ref = package_reference(self.pkg, sha(self.pkg.read_bytes()), extract=extract_fixture)

    def write_package(self, name=PACKAGE, arch='x86_64', member=True):
        with tarfile.open(self.pkg, 'w') as tar:
            items = {'.PKGINFO': f'pkgname = {name}\npkgver = 0.2.2-1\narch = {arch}\n'.encode()}
            if member:
                items[MEMBER] = self.lib.read_bytes()
            for key, data in items.items():
                info = tarfile.TarInfo(key)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))

    def check(self, library=None, ref=..., env=True, owner=lambda _: '0.2.2-1'):
        return verify(str(library or self.link), self.ref if ref is ... else ref,
                      environment_ok=env, owner=owner, default=str(self.link), expected_path=str(self.lib))

    def test_match(self):
        result = self.check()
        self.assertTrue(result.eligible)
        self.assertTrue(recheck(self.link, result))
        self.assertEqual(result.expected_sha256, sha(self.lib.read_bytes()))
        self.assertNotIn('fingerprint', result.report())

    def test_changed_library(self):
        result = self.check()
        self.lib.write_bytes(b'unexpected')
        self.assertFalse(self.check().eligible)
        self.assertFalse(recheck(self.link, result))

    def test_unpinned_package(self):
        with self.assertRaises(ValueError):
            package_reference(self.pkg, '0' * 64, extract=extract_fixture)

    def test_missing_reference(self):
        self.assertFalse(self.check(ref=None).eligible)

    def test_override_even_same_bytes(self):
        alternate = self.root / 'other.so'
        alternate.write_bytes(self.lib.read_bytes())
        self.assertFalse(self.check(library=alternate).eligible)

    def test_symlink_retarget(self):
        other = self.root / 'other.so'
        other.write_bytes(self.lib.read_bytes())
        self.link.unlink()
        self.link.symlink_to(other)
        self.assertFalse(self.check().eligible)

    def test_fifo_is_rejected(self):
        self.lib.unlink()
        os.mkfifo(self.lib)
        self.assertFalse(self.check().eligible)

    def test_missing_library(self):
        self.lib.unlink()
        self.assertFalse(self.check().eligible)

    def test_wrong_owner_version(self):
        self.assertFalse(self.check(owner=lambda _: '0.1.0-1').eligible)

    def test_owner_query_failure(self):
        def fail(_):
            raise subprocess.CalledProcessError(1, 'pacman')
        self.assertFalse(self.check(owner=fail).eligible)

    def test_untrusted_environment(self):
        self.assertFalse(self.check(env=False).eligible)

    def test_invalid_reference(self):
        for value in ({}, {'library_sha256': None}, {**self.ref, 'member': 'wrong'}):
            self.assertFalse(self.check(ref=value).eligible)

    def test_wrong_package(self):
        self.write_package(name='other-package')
        with self.assertRaises(ValueError):
            package_reference(self.pkg, sha(self.pkg.read_bytes()), extract=extract_fixture)

    def test_wrong_architecture(self):
        self.write_package(arch='i686')
        with self.assertRaises(ValueError):
            package_reference(self.pkg, sha(self.pkg.read_bytes()), extract=extract_fixture)

    def test_package_changed_during_extraction(self):
        def mutate(stream, name):
            data = extract_fixture(stream, name)
            if name == MEMBER:
                with self.pkg.open('ab') as f:
                    f.write(b'changed')
            return data
        with self.assertRaises(ValueError):
            package_reference(self.pkg, sha(self.pkg.read_bytes()), extract=mutate)

    def test_missing_member(self):
        self.write_package(member=False)
        with self.assertRaises(KeyError):
            package_reference(self.pkg, sha(self.pkg.read_bytes()), extract=extract_fixture)


if __name__ == '__main__':
    unittest.main()
