import unittest
from unittest.mock import Mock
from xc90.session import Session
from xc90.body_review import context, reference

class RecoveryContextTests(unittest.TestCase):
    def test_empty_discovery_still_probes(self):
        s=Session.__new__(Session);s.supported={};s.get=Mock(return_value={})
        self.assertEqual(s.snapshot([12,66],recovery_probe=True),[])
        self.assertEqual([c.args[0] for c in s.get.call_args_list],[b'\x01\x0c',b'\x01\x42'])
    def test_normal_snapshot_keeps_support_filter(self):
        s=Session.__new__(Session);s.supported={};s.get=Mock()
        self.assertEqual(s.snapshot([12,66]),[]);s.get.assert_not_called()
    def test_probe_allowlist(self):
        s=Session.__new__(Session)
        with self.assertRaises(ValueError):s.snapshot([5],recovery_probe=True)
    def test_missing_context_is_unknown(self):
        self.assertIn('RPM: unknown',context({}))
        self.assertIn('not a key-fault diagnosis',reference({}))

    def test_recorded_engine_states(self):
        import json
        from pathlib import Path
        from xc90.body_review import compare, render
        d=json.loads(Path(__file__).with_name('cem_state_fixtures.json').read_text())
        text=compare(d['off'],d['running'])
        self.assertIn('667.75',text)
        self.assertIn('XOR 20',text)
        self.assertIn('VIN missing',text)
        self.assertIn('Matches captured VIDA start-approved reference',render(d['running']))
