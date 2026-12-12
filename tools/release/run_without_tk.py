"""Simulate missing Tk imports; not a replacement for testing a real Tk-free host."""
import importlib.abc
import os
import sys
import unittest
from pathlib import Path


class NoTk(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in ('tkinter', '_tkinter'):
            raise ModuleNotFoundError('Simulated missing Tk runtime', name=fullname)
        return None


def main():
    if any(n.split('.')[0] in ('tkinter', '_tkinter') for n in sys.modules):
        raise RuntimeError('Tk already imported')
    root=Path(__file__).resolve().parents[2] / 'workbench'
    os.chdir(root)
    sys.path.insert(0, str(root))
    sys.meta_path.insert(0, NoTk())
    suite=unittest.defaultTestLoader.discover('tests')
    result=unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__': raise SystemExit(main())
