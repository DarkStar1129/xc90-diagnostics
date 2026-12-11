"""Cross-platform regressions for Collector timestamp and path normalization."""
import datetime as dt
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from collector import file_timestamp, read_snapshot, Collector


class WindowsTimestampTests(unittest.TestCase):
    def test_epoch_and_pre_epoch(self):
        for ns, expected in ((1_000_000_000, '1970-01-01T00:00:01+00:00'),
                             (-1_000_000_000, '1969-12-31T23:59:59+00:00'),
                             (1_234_567_891, '1970-01-01T00:00:01.234567+00:00')):
            with self.subTest(ns=ns):
                actual = file_timestamp(SimpleNamespace(st_mtime_ns=ns), 'mtime')
                self.assertEqual(actual, {'mtime_ns': ns, 'mtime': expected})

    def test_out_of_range_preserves_numeric_value(self):
        for ns in (10**30, -10**30):
            result = file_timestamp(SimpleNamespace(st_mtime_ns=ns), 'source_mtime')
            self.assertIsNone(result['source_mtime'])
            self.assertEqual(result['source_mtime_ns'], ns)
            self.assertIn('warning', ' '.join(result))

    def test_snapshot_epoch_timestamp(self):
        with TemporaryDirectory() as d:
            p = Path(d) / 'test.log'
            p.write_bytes(b'abc')
            os.utime(p, ns=(1_000_000_000, 1_000_000_000))
            data, info = read_snapshot(p, 1024)
            self.assertEqual(data, b'abc')
            self.assertEqual(info['source_mtime_ns'], p.stat().st_mtime_ns)
            self.assertEqual(info['source_mtime'], '1970-01-01T00:00:01+00:00')

    def test_baseline_unrepresentable_timestamp_does_not_abort(self):
        with TemporaryDirectory() as d:
            root = Path(d).resolve(); source = root / 'source'; source.mkdir()
            out = root / 'out'; out.mkdir(); p = source / 'test.log'; p.write_bytes(b'abc')
            c = Collector(out / 'capture.zip', [('vida', source)], {}, 'synthetic', new_only=True)
            real = p.stat()
            st = SimpleNamespace(st_size=real.st_size, st_mtime_ns=10**30, st_ino=real.st_ino)
            with patch('collector.walk', return_value=iter([((p, st), None)])):
                r = c.capture('baseline')
            self.assertEqual(r['errors'], [])
            self.assertEqual(r['files'][0]['status'], 'baseline_excluded')
            self.assertIsNone(r['files'][0]['initial_file']['mtime'])
            self.assertEqual(r['files'][0]['initial_file']['mtime_ns'], 10**30)
            self.assertTrue(c.capture_warnings)
            c.finish()
