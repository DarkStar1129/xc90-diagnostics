"""Skip GUI-only tests when the optional Tk runtime cannot start."""
import unittest
import os

def unavailable(message):
    if os.environ.get("XC90_REQUIRE_TK")=="1":raise AssertionError(message)
    raise unittest.SkipTest(message)


def require_tk():
    try:
        import tkinter
    except ImportError as exc:
        if exc.name in ('tkinter', '_tkinter'):
            unavailable('Tk runtime unavailable: '+exc.name)
        raise
    try:
        root=tkinter.Tk(); root.withdraw(); root.destroy()
    except tkinter.TclError as exc:
        unavailable('Tk root unavailable')


def application():
    require_tk()
    from xc90.ui import Application
    return Application
