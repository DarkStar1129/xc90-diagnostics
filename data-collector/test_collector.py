import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
import collector as c


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.root = self.base / 'logs'
        self.root.mkdir()
        self.intake = self.base / 'Intake'
        self.intake.mkdir()
        self.out = self.base / 'Sessions'
        self.out.mkdir()
        self.archive = self.out / 'session.zip'

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, **kwargs):
        return c.Collector(self.archive, [('vida', self.root), ('intake', self.intake)], {}, 'engine off', **kwargs)

    def test_changes_rotation_and_archive(self):
        p = self.root / 'VidaTrace.log'
        p.write_bytes(b'first')
        instance = self.make()
        a = instance.capture('baseline')
        self.assertEqual(len(a['files']), 1)
        self.assertEqual(instance.capture('unchanged')['files'], [])
        p.write_bytes(b'first\nsecond')
        b = instance.capture('append')
        self.assertEqual(b['files'][0]['sha256'], hashlib.sha256(p.read_bytes()).hexdigest())
        p.rename(self.root / 'VidaTrace.log.1')
        p.write_bytes(b'new')
        d = instance.capture('rotation')
        self.assertEqual(len(d['files']), 2)
        self.assertEqual(instance.total, len(b'first') + len(b'\nsecond') + len(b'first\nsecond') + len(b'new'))
        instance.finish()
        with zipfile.ZipFile(self.archive) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read(a['files'][0]['archive_path']), b'first')
            from capture_archive import reconstruct
            self.assertEqual(reconstruct(z, b['files'][0]), b'first\nsecond')
            self.assertEqual(b['files'][0]['storage'], 'append-chain')
            self.assertEqual(json.loads(z.read('summary.json'))['checkpoints'], 4)

    def test_rewrite_same_size_and_truncated_log(self):
        from capture_archive import reconstruct
        p = self.root / 'VidaTrace.log'; p.write_bytes(b'abc')
        inst = self.make(); inst.capture('first')
        p.write_bytes(b'xyz!'); row=inst.capture('rewrite')['files'][0]
        self.assertEqual(row['storage'], 'snapshot')
        p.write_bytes(b'1'); row2=inst.capture('truncate')['files'][0]
        with zipfile.ZipFile(self.archive) as z:
            self.assertEqual(reconstruct(z,row), b'xyz!')
            self.assertEqual(reconstruct(z,row2), b'1')

    def test_driver_filename_discovery_is_restricted(self):
        (self.root / 'MonProJLR_2026-11-27_22-58-29_0336.txt').write_bytes(b'trace')
        (self.root / 'private.txt').write_bytes(b'ignore')
        (self.root / 'other.log').write_bytes(b'ignore')
        inst=c.Collector(self.archive,[('driver-discovery',self.root)],{},'test')
        self.assertEqual(len(inst.capture('test')['files']),1)
        self.assertTrue(c.allowed(Path('MonProJLR_2026.txt'),'driver'))

    def test_filters_and_intake(self):
        (self.root / 'private-key.pem').write_bytes(b'x')
        (self.root / 'cookie.log').write_bytes(b'x')
        (self.root / 'db.mdf').write_bytes(b'x')
        (self.root / 'module.log').write_bytes(b'data')
        (self.intake / 'ECM values.png').write_bytes(b'sample')
        (self.intake / 'TP status.txt').write_bytes(b'export')
        rows = self.make().capture('baseline')['files']
        self.assertEqual({Path(x['source']).name for x in rows}, {'module.log', 'ECM values.png', 'TP status.txt'})

    def test_limits(self):
        (self.root / 'debug.log').write_bytes(b'0123456789')
        (self.root / 'export.json').write_bytes(b'0123456789')
        inst = self.make(file_limit=5, total_limit=5)
        rows = {Path(x['source']).name: x for x in inst.capture('baseline')['files']}
        self.assertEqual(rows['debug.log']['offset'], 5)
        self.assertTrue(rows['debug.log']['tail_only'])
        self.assertEqual(rows['export.json']['status'], 'skipped')
        (self.root / 'new.log').write_bytes(b'abc')
        rows = inst.capture('after limit')['files']
        self.assertTrue(any('session byte limit' in x.get('error', '') for x in rows))
        inst.finish()

    def test_old_files_and_missing_root(self):
        p = self.root / 'old.log'
        p.write_bytes(b'old')
        os.utime(p, (1, 1))
        inst = self.make()
        self.assertEqual(inst.capture('baseline')['files'], [])
        p.write_bytes(b'new content')
        self.assertEqual(len(inst.capture('updated')['files']), 1)
        self.intake.rmdir()
        self.assertIn(str(self.intake), inst.capture('missing')['missing_roots'])

    def test_symlink_skipped(self):
        p = self.base / 'outside.log'
        p.write_bytes(b'not selected')
        try:
            (self.root / 'link.log').symlink_to(p)
        except OSError:
            self.skipTest('symlink not supported')
        self.assertEqual(self.make().capture('baseline')['files'], [])

    def test_retry_locked_file(self):
        from unittest.mock import patch
        p = self.root / 'trace.log'
        p.write_bytes(b'abc')
        inst = self.make()
        with patch.object(c, 'read_snapshot', side_effect=PermissionError('locked')):
            self.assertEqual(inst.capture('locked')['files'][0]['status'], 'skipped')
        self.assertEqual(inst.capture('retry')['files'][0]['status'], 'captured')


if __name__ == '__main__':
    unittest.main()
