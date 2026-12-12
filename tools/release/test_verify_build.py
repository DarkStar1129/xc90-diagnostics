import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import release_builder as b
import verify_build as v

class VerifyTests(unittest.TestCase):
    def test_skip_policy(self):
        report="test_x ... skipped 'Tk root unavailable'\n\nRan 1 test in 0.001s\n\nOK (skipped=1)\n"
        with self.assertRaises(ValueError):v.check_test_result(0,report)
        v.check_test_result(0,report,True)
        with self.assertRaises(ValueError):v.check_test_result(0,report.replace('Tk root unavailable','other'),True)
        with self.assertRaises(ValueError):v.check_test_result(1,'OK')
        with self.assertRaises(ValueError):v.check_test_result(0,'no summary')
        v.check_test_result(0,'Ran 2 tests\n\nOK\n')
    def test_all_archives_validated_before_testing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'out';layout=b.load_layout(b.ROOT);packages=b.prepare(b.ROOT,layout);b.build(b.ROOT,layout,packages,out)
            wb=out/layout['packages']['workbench']['archive'];wb.write_bytes(b'broken')
            with patch.object(v.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):v.main([str(out)])
                run.assert_not_called()
            (out/'extra.txt').write_text('unexpected')
            with patch.object(v.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'output inventory'):v.main([str(out)])
                run.assert_not_called()
