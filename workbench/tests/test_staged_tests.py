"""Runner regression checks: classification, no native Tk and explicit opt-in."""
import os
import sys
import unittest
from unittest.mock import patch
import staged_tests as s


class StagedTests(unittest.TestCase):
    def test_partition(self):
        with s.no_native_tk():
            cases=s.discover()
        core=[c for c in cases if not s.is_gui(c)]
        gui=[c for c in cases if s.is_gui(c)]
        self.assertEqual(len(core)+len(gui),len(cases))
        self.assertEqual(len(gui),14 if s.role()=='workbench' else 8)
        self.assertTrue(core)

    def test_core_refuses_native_interpreter(self):
        try:import _tkinter
        except ImportError:return  # No native extension exists to create an interpreter.
        with s.no_native_tk(), self.assertRaisesRegex(AssertionError,'forbidden'):
            _tkinter.create()

    def test_windows_bulk_gui_refused(self):
        with patch.object(sys,'platform','win32'), self.assertRaises(SystemExit) as exc:
            s.main(['--all-gui'])
        self.assertEqual(exc.exception.code,2)

    def test_unknown_gui_refused(self):
        with self.assertRaises(SystemExit) as exc:s.main(['--gui-test','not.a.test'])
        self.assertEqual(exc.exception.code,2)

    def test_direct_child_refused(self):
        with patch.dict(os.environ,{'XC90_STAGED_CHILD':'0'}),self.assertRaises(SystemExit) as exc:s.main(['--child','core'])
        self.assertEqual(exc.exception.code,2)
