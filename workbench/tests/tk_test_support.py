"""Skip GUI-only tests when the optional Tk runtime cannot start."""
import unittest


def require_tk():
    try:
        import tkinter
    except ImportError as exc:
        if exc.name in ('tkinter', '_tkinter'):
            raise unittest.SkipTest('Tk runtime unavailable: '+exc.name) from exc
        raise
    try:
        root=tkinter.Tk(); root.withdraw(); root.destroy()
    except tkinter.TclError as exc:
        raise unittest.SkipTest('Tk root unavailable') from exc


def application():
    require_tk()
    from xc90.ui import Application
    return Application
