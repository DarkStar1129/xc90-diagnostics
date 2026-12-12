"""Compatibility helpers for mock-based Workbench tests (no probe root)."""
from test_gui_support import require_tk, unavailable


def application():
    require_tk()
    from xc90.ui import Application
    return Application
