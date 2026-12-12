"""Offline release tests; no application import, private data, or vehicle access."""
import ast
import hashlib
import json
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import release_builder as b


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'src'
        self.root.mkdir()
        layout = b.load_layout(b.ROOT)
        # Only known release inputs; no private files or runtime state copied.
        paths = {b.LAYOUT}
        paths.update(p['source'] for p in layout['shared'].values())
        for p in layout['packages'].values():
            paths.update(p['directory']+'/'+f for f in p['files'])
        for rel in paths:
            target = self.root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b.read(b.ROOT, rel))
        self.layout_path = self.root / b.LAYOUT

    def load(self):
        return b.load_layout(self.root)

    def prep(self):
        layout = self.load()
        return layout, b.prepare(self.root, layout)

    def save(self, layout):
        self.layout_path.write_bytes(b.json_bytes(layout))

    def test_clean_tree_and_independent_layouts(self):
        layout, files = self.prep()
        self.assertEqual(b.discrepancies(self.root, layout, files), [])
        self.assertEqual(len(layout['shared']), 28)
        self.assertEqual(len(layout['protected_sha256']), 17)
        self.assertEqual(files['workbench']['SHARED_MODULES.json'], files['collector']['SHARED_MODULES.json'])
        for role, contents in files.items():
            manifest = contents['MANIFEST.sha256'].decode().splitlines()
            self.assertEqual(len(manifest), len(contents)-1)
            for row in manifest:
                sha, name = row.split('  ', 1)
                self.assertEqual(sha, b.digest(contents[name]))
            self.assertFalse(any(n.startswith('shared_core/') for n in contents))

    def test_mirror_drift_requires_explicit_sync(self):
        path = self.root/'workbench/xc90/catalog_intelligence.py'
        canonical = self.root/'shared_core/modules/catalog_intelligence.py'
        path.write_bytes(path.read_bytes()+b'\n# generated drift\n')
        layout, files = self.prep()
        self.assertIn('workbench/xc90/catalog_intelligence.py', b.discrepancies(self.root,layout,files))
        output = self.root.parent/'out'
        with self.assertRaises(ValueError): b.build(self.root,layout,files,output)
        self.assertFalse(output.exists())
        with self.assertRaisesRegex(ValueError,"Hand-edited generated mirror"):
            b.synchronize(self.root,layout,files)
        b.synchronize(self.root,layout,files,discard_mirror_edits=True)
        self.assertEqual(path.read_bytes(), canonical.read_bytes())
        self.assertEqual(b.discrepancies(self.root,layout,files), [])

    def test_canonical_change_updates_both_copies_and_contract(self):
        path = self.root/'shared_core/modules/catalog_intelligence.py'
        original = path.read_bytes()
        path.write_bytes(original+b'\n# synthetic approved edit\n')
        layout, files = self.prep()
        changes = b.synchronize(self.root,layout,files)
        self.assertEqual(len(changes),6)
        for rel in ('workbench/xc90/catalog_intelligence.py','data-collector/catalog_intelligence.py'):
            self.assertEqual((self.root/rel).read_bytes(),path.read_bytes())
        contract = json.loads((self.root/'workbench/SHARED_MODULES.json').read_text())
        self.assertEqual(contract['sha256']['catalog_intelligence.py'],b.digest(path.read_bytes()))

    def test_protected_sources_fail_closed(self):
        for rel in ('workbench/xc90/j2534.py','shared_core/modules/trace_index.py','data-collector/trace_index.py'):
            p=self.root/rel; data=p.read_bytes()
            p.write_bytes(data+b'\n# forbidden edit\n')
            with self.assertRaisesRegex(ValueError,'Protected source hash mismatch'): self.load()
            p.write_bytes(data)

    def test_cannot_drop_protected_inventory_entry(self):
        layout=self.load()
        layout['packages']['workbench']['files'].remove('xc90/j2534.py')
        del layout['protected_sha256']['workbench/xc90/j2534.py']
        self.save(layout)
        with self.assertRaisesRegex(ValueError,'Protected inventory mismatch'): self.load()

    def test_invalid_inventory_and_case_collision(self):
        for path in ('../outside.py','private/secret.json','bad:stream.txt','con.txt','a\\b.py','foo.exe','README.MD'):
            layout=json.loads(b.read(b.ROOT,b.LAYOUT))
            layout['packages']['workbench']['files'].append(path)
            layout['packages']['workbench']['files'].sort()
            self.save(layout)
            with self.subTest(path=path),self.assertRaises(ValueError): self.load()

    def test_duplicate_json_key_rejected(self):
        self.layout_path.write_bytes(b'{"format":"x",'+self.layout_path.read_bytes()[1:])
        with self.assertRaisesRegex(ValueError,'Duplicate JSON key'): self.load()

    def test_version_and_runtime_verifier_mismatch(self):
        p=self.root/'workbench/xc90/__init__.py'; old=p.read_bytes(); p.write_bytes(b'VERSION = "9.9.9"\n')
        with self.assertRaisesRegex(ValueError,'Version mismatch'): self.prep()
        p.write_bytes(old)
        path=self.root/'shared_core/modules/shared_integrity.py'
        path.write_bytes(path.read_bytes()+b'\nMODULES = ()\n')
        with self.assertRaisesRegex(ValueError,'runtime verifier declarations'): self.prep()

    def test_missing_and_symlink_inputs_rejected(self):
        path=self.root/'workbench/README.md'; path.unlink()
        with self.assertRaises(FileNotFoundError): self.prep()
        target=self.root.parent/'private-not-for-release.txt'; target.write_text('synthetic secret')
        try: path.symlink_to(target)
        except (OSError,NotImplementedError): self.skipTest('Symlink creation unavailable')
        with self.assertRaisesRegex(ValueError,'Symlink or reparse point'): self.prep()

    def test_unlisted_runtime_files_never_enter_zip_and_reproducibility(self):
        (self.root/'workbench/private').mkdir()
        (self.root/'workbench/private/secret.json').write_text('synthetic private fixture')
        (self.root/'workbench/UNLISTED.txt').write_text('synthetic unlisted file')
        with self.assertRaisesRegex(ValueError,'Unlisted release file'): self.prep()
        (self.root/'workbench/UNLISTED.txt').unlink()
        shutil.rmtree(self.root/'workbench/private')
        (self.root/'workbench/__pycache__').mkdir()
        (self.root/'workbench/__pycache__/synthetic.pyc').write_bytes(b'cache')
        layout,files=self.prep();a=self.root.parent/'a';c=self.root.parent/'b'
        hashes=b.build(self.root,layout,files,a)
        # Changes in source file timestamps have no effect.
        (self.root/'workbench/README.md').touch()
        self.assertEqual(hashes,b.build(self.root,layout,files,c))
        for name,sha in hashes.items():
            self.assertEqual((a/name).read_bytes(),(c/name).read_bytes())
            self.assertEqual(b.digest((a/name).read_bytes()),sha)
            with zipfile.ZipFile(a/name) as z:
                self.assertIsNone(z.testzip())
                self.assertTrue(all(i.date_time==b.STAMP for i in z.infolist()))
                self.assertFalse(any('private/' in p or 'UNLISTED.txt' in p for p in z.namelist()))
        with self.assertRaisesRegex(ValueError,'must not exist'): b.build(self.root,layout,files,a)

    def test_unlisted_module_and_test_refused(self):
        for name in ('xc90/new_feature.py','tests/test_new.py'):
            p=self.root/'workbench'/name; p.write_text('# synthetic')
            with self.assertRaisesRegex(ValueError,'Unlisted release file'): self.prep()
            p.unlink()

    def test_exclusion_path_validation(self):
        for pattern in ('../outside','/absolute','C:/foo','x/../*'):
            layout=json.loads(b.read(b.ROOT,b.LAYOUT));layout['packages']['workbench']['excluded']=[pattern];self.save(layout)
            with self.assertRaisesRegex(ValueError,'Invalid exclusion pattern'): self.load()

    def test_mode_preserved(self):
        import os, stat
        if os.name!='posix': self.skipTest('POSIX modes')
        p=self.root/'workbench/xc90/catalog_intelligence.py';p.chmod(0o640)
        src=self.root/'shared_core/modules/catalog_intelligence.py';src.write_bytes(src.read_bytes()+b'\n# canonical edit\n')
        layout,files=self.prep();b.synchronize(self.root,layout,files)
        self.assertEqual(stat.S_IMODE(p.stat().st_mode),0o640)

    def test_release_failure_publishes_neither_package(self):
        layout,files=self.prep();out=self.root.parent/'out'
        original=b.write_zip; count=[0]
        def fail_second(*args):
            count[0]+=1
            if count[0]==2: raise OSError('synthetic I/O failure')
            original(*args)
        with patch.object(b,'write_zip',side_effect=fail_second),self.assertRaises(OSError):
            b.build(self.root,layout,files,out)
        self.assertFalse(out.exists())
        self.assertFalse(list(out.parent.glob('.xc90-build-*')))

    def test_shared_analysis_does_not_import_live_transport_or_ui(self):
        layout=self.load()
        forbidden={'j2534','active_service','ecm_service_candidate','session','transport_replay','body_live','volvo','volvo_uds','obd','ui','offline_review_ui','tkinter','service_interlock','ctypes','winreg'}
        for name,p in layout['shared'].items():
            if name.startswith('test_'): continue
            tree=ast.parse(b.read(self.root,p['source']).decode('utf-8'))
            for node in ast.walk(tree):
                imports=[]
                if isinstance(node,ast.Import): imports=[a.name for a in node.names]
                elif isinstance(node,ast.ImportFrom):
                    imports=[node.module] if node.module else [a.name for a in node.names]
                for item in imports:
                    base=item.split('.')[-1]
                    # Static preflight is intentionally OS-aware, not an analysis module.
                    if name=='design_tokens.py':self.fail('Pure tokens must not import anything')
                    if name=='tk_design.py':
                        self.assertIn(item,('tkinter','tkinter.font','tkinter.ttk','design_tokens'));continue
                    if name=='runtime_preflight.py' and base in {'tkinter','winreg'}: continue
                    self.assertNotIn(base,forbidden,(name,item))


    def test_invalid_generated_contract_refusal(self):
        p=self.root/'workbench/SHARED_MODULES.json'
        for invalid in (b'{',b'[]',None):
            if invalid is None:p.unlink()
            else:p.write_bytes(invalid)
            layout,files=self.prep()
            with self.assertRaisesRegex(ValueError,'Invalid generated contract workbench/SHARED_MODULES.json'):
                b.synchronize(self.root,layout,files)
            b.synchronize(self.root,layout,files,discard_mirror_edits=True)


if __name__=='__main__': unittest.main()
