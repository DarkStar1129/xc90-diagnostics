import unittest
from pathlib import Path
from driver_preflight import evaluate
class Health(unittest.TestCase):
    def test_growth_overrides_stale_timestamp(self):
        p=Path('MonProJLR_test.txt');old={p:(100,10**9,1)};r=evaluate({p:(200,10**9,1)},32*1024**2,100,old);self.assertEqual(r['state'],'growing');self.assertEqual(r['growth_bytes'],100);self.assertFalse(r['warning'])
        self.assertEqual(evaluate({p:(50,10**9,1)},32*1024**2,100,old)['state'],'rotated/truncated');self.assertEqual(evaluate({p:(100,10**9,1)},32*1024**2,100,old)['state'],'stale')
    def test_growth_keeps_size_warning(self):
        p=Path('MonProJLR_test.txt');r=evaluate({p:(33*1024**2,10**9,0)},32*1024**2,100,{p:(100,10**9,0)});self.assertEqual(r['state'],'growing');self.assertTrue(r['tail_only_risk']);self.assertIn('tail-only',r['warning'])
    def test_checkpoint_stale_directory_entry(self):
        import tempfile,os
        from unittest.mock import patch
        import collector
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);root=base/'logs';root.mkdir();p=root/'MonProJLR_test.txt';p.write_bytes(b'abc');cached=p.stat()
            with patch.object(collector,'walk',return_value=[((p,cached),None)]):
                instance=collector.Collector(base/'capture.zip',[('driver',root)],{},'test')
                instance.capture('first');p.write_bytes(b'abcdef');os.utime(p,ns=(cached.st_atime_ns,cached.st_mtime_ns))
                r=instance.capture('second');self.assertEqual(r['driver_health']['state'],'growing');self.assertEqual(r['files'][0]['source_size'],6);instance.finish()
