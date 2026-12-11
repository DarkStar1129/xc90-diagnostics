import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import shared_integrity as s


class SharedIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(s.__file__).resolve().parent
        self.role = 'workbench' if (self.root / 'xc90').is_dir() else 'collector'

    def fixture(self, root, role, content=b'synthetic source\n'):
        root.mkdir(parents=True, exist_ok=True)
        hashes = {}
        for name in s.MODULES:
            p = root / s.relative_path(role, name)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(content)
            hashes[name] = hashlib.sha256(content).hexdigest()
        (root / s.CONTRACT).write_text(json.dumps({'format': s.FORMAT, 'sha256': hashes,
                                                  'divergent': list(s.DIVERGENT)}), encoding='utf-8')

    def test_local_release_contract_and_repo_peer(self):
        result = s.check_package(self.root, self.role)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['checked'], len(s.MODULES))
        peer = self.root.parent / ('data-collector' if self.role == 'workbench' else 'workbench')
        # Standalone packages do not require the other application. A repository
        # checkout with both components verifies them against each other too.
        if peer.is_dir():
            roots = (self.root, peer) if self.role == 'workbench' else (peer, self.root)
            result = s.check_pair(*roots)
            self.assertTrue(result['ok'], result)

    def test_missing_and_changed_source(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'package'
            self.fixture(root, 'workbench')
            self.assertTrue(s.check_package(root, 'workbench')['ok'])
            (root / s.relative_path('workbench', s.MODULES[0])).unlink()
            (root / s.relative_path('workbench', s.MODULES[1])).write_bytes(b'changed')
            result = s.check_package(root, 'workbench')
            self.assertFalse(result['ok'])
            self.assertEqual(len(result['errors']), 2)

    def test_individually_valid_but_different_contracts(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / 'a', Path(d) / 'b'
            self.fixture(a, 'workbench')
            self.fixture(b, 'collector')
            self.assertTrue(s.check_pair(a, b)['ok'])
            self.fixture(b, 'collector', b'another synthetic revision\n')
            result = s.check_pair(a, b)
            self.assertTrue(result['workbench']['ok'] and result['collector']['ok'])
            self.assertFalse(result['same_contract'])
            self.assertFalse(result['ok'])

    def test_reject_duplicate_or_extra_manifest_entries(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'package'
            self.fixture(root, 'collector')
            p = root / s.CONTRACT
            text = p.read_text(encoding='utf-8')
            p.write_text(text.replace('{', '{"format": "duplicate", ', 1), encoding='utf-8')
            self.assertFalse(s.check_package(root, 'collector')['ok'])
            self.fixture(root, 'collector')
            data = json.loads(p.read_text(encoding='utf-8'))
            data['sha256']['../outside.py'] = '0' * 64
            p.write_text(json.dumps(data), encoding='utf-8')
            self.assertFalse(s.check_package(root, 'collector')['ok'])

    def test_intentionally_different_modules_excluded(self):
        self.assertEqual(set(s.DIVERGENT), {'body_variants.py', 'readout_diff.py', 'service_bundle.py'})
        self.assertFalse(set(s.DIVERGENT) & set(s.MODULES))


if __name__ == '__main__':
    unittest.main()
