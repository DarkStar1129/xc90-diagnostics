"""Keep GUI-only tests explicit when the optional Tk runtime is absent."""
import unittest


def require_tk():
    try:
        import tkinter
    except ModuleNotFoundError as exc:
        if exc.name in ('tkinter', '_tkinter'):
            raise unittest.SkipTest('Tk runtime unavailable: '+exc.name) from exc
        raise


def application():
    require_tk()
    from xc90.ui import Application
    return Application
