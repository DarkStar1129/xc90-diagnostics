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


class NegativeArchiveTests(unittest.TestCase):
    """Permanent PR #18 mutation cases: no application test may start."""
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name);cls.source=cls.root/'original';cls.layout=b.load_layout(b.ROOT)
        b.build(b.ROOT,cls.layout,b.prepare(b.ROOT,cls.layout),cls.source)
        cls.wb=cls.layout['packages']['workbench']['archive'];cls.dc=cls.layout['packages']['collector']['archive']

    def mutate(self,change,message,exc=ValueError):
        import shutil
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            out=Path(tmp)/'release';shutil.copytree(self.source,out);change(out)
            with patch.object(v.subprocess,'run') as run:
                with self.assertRaisesRegex(exc,message):v.main([str(out),'--headless'])
                run.assert_not_called()

    def sums(self,out):
        (out/'SHA256SUMS.txt').write_text(''.join('%s  %s\n'%(b.digest((out/n).read_bytes()),n) for n in sorted((self.wb,self.dc))),encoding='utf-8')

    def rezip(self,out,archive,change):
        import zipfile
        path=out/archive
        with zipfile.ZipFile(path) as z:items=[(i.filename,z.read(i)) for i in z.infolist()]
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in change(items):z.writestr(name,data)
        self.sums(out)

    def test_corrupt_second_archive(self):self.mutate(lambda d:(d/self.wb).write_bytes(b'broken'),'SHA-256 mismatch')
    def test_missing_sums(self):self.mutate(lambda d:(d/'SHA256SUMS.txt').unlink(),'output inventory')
    def test_malformed_sums(self):
        for row in ('nonsense\n','00  file.zip\n','g'*64+'  file.zip\n','0'*64+'  \n','0'*64+'  x  y\n'):
            with self.subTest(row=row):self.mutate(lambda d:(d/'SHA256SUMS.txt').write_text(row),'Malformed SHA256SUMS line')
    def test_unknown_checksum(self):
        def change(d):
            p=d/'SHA256SUMS.txt';p.write_text(p.read_text()+'0'*64+'  other.zip\n')
        self.mutate(change,'Unexpected checksum entries')
    def test_duplicate_checksum(self):
        def change(d):
            p=d/'SHA256SUMS.txt';p.write_text(p.read_text()*2)
        self.mutate(change,'Duplicate checksum')
    def test_extra_output_file(self):self.mutate(lambda d:(d/'notes.txt').write_text('x'),'output inventory')
    def test_subdirectory(self):self.mutate(lambda d:(d/'sub').mkdir(),'output inventory')
    def test_symlink_archive(self):
        def change(d):
            p=d/self.dc;p.unlink()
            try:p.symlink_to(self.source/self.dc)
            except (OSError,NotImplementedError):self.skipTest('Symlink creation unavailable')
        self.mutate(change,'output inventory')
    def test_missing_archive(self):self.mutate(lambda d:(d/self.dc).unlink(),'output inventory')
    def test_not_a_zip(self):
        import zipfile
        def change(d):(d/self.dc).write_bytes(b'not a zip');self.sums(d)
        self.mutate(change,'File is not a zip file',zipfile.BadZipFile)
    def test_extra_member(self):self.mutate(lambda d:self.rezip(d,self.wb,lambda i:i+[(i[0][0].split('/')[0]+'/extra.py',b'x')]),'archive inventory')
    def test_missing_member(self):self.mutate(lambda d:self.rezip(d,self.wb,lambda i:[x for x in i if not x[0].endswith('/xc90/offline_registry.py')]),'archive inventory')
    def test_traversal_member(self):self.mutate(lambda d:self.rezip(d,self.dc,lambda i:i+[('../evil.py',b'x')]),'archive inventory')
    def test_changed_member(self):self.mutate(lambda d:self.rezip(d,self.dc,lambda i:[(n,b+b'\n# mutation' if n.endswith('/task_controller.py') else b) for n,b in i]),'content mismatch')
    def test_strict_mode_refuses_gui_skip_from_runner(self):
        import types
        report="test_x ... skipped 'Tk root unavailable'\n\nRan 1 test in 0.001s\n\nOK (skipped=1)\n"
        with patch.object(v.subprocess,'run',side_effect=[types.SimpleNamespace(returncode=0),types.SimpleNamespace(returncode=0,stdout=report)]) as run:
            with self.assertRaisesRegex(ValueError,'Unexpected skipped tests'):v.main([str(self.source)])
            self.assertEqual(run.call_count,2)
