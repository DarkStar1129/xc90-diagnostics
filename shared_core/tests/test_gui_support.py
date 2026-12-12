"""Test-only Tk lifecycle helpers; never used by vehicle or capture execution."""
import os
import sys
import unittest


def unavailable(message):
    if os.environ.get('XC90_REQUIRE_TK') == '1':
        raise AssertionError(message)
    raise unittest.SkipTest(message)


def require_tk():
    """Import only. Mock-based UI tests must not create a Tk interpreter."""
    try:
        import tkinter
    except ImportError as exc:
        if exc.name in ('tkinter', '_tkinter'):
            unavailable('Tk runtime unavailable: ' + exc.name)
        raise
    return tkinter


def create_root(test, visible=False):
    if sys.platform == 'win32' and os.environ.get('XC90_STAGED_GUI') != '1':
        raise unittest.SkipTest('Windows real-widget test requires staged runner')
    tk = require_tk()
    try:
        root = tk.Tk()
    except tk.TclError:
        unavailable('Tk root unavailable')
    errors = []
    # Tk normally prints callback exceptions without failing unittest.
    root.report_callback_exception = lambda typ, value, tb: errors.append(typ.__name__ + ': ' + str(value))
    root.tk.createcommand('xc90_test_bgerror', lambda msg: errors.append(str(msg)))
    root.tk.eval('proc bgerror {msg} {xc90_test_bgerror $msg}')
    test.addCleanup(lambda: test.assertEqual(errors, [], 'Unexpected Tk callback errors'))
    test.addCleanup(cleanup_root, root)
    if not visible:
        root.withdraw()
    return root


def cleanup_root(root):
    """Only for dedicated synthetic test roots, not production session shutdown."""
    tk = require_tk()
    try:
        exists = root.winfo_exists()
    except tk.TclError:
        return  # Application completed its own destruction.
    if not exists:
        return
    # Cancel pending callbacks while all Tcl widget commands still exist.
    for ident in root.tk.splitlist(root.tk.call('after', 'info')):
        root.after_cancel(ident)
    root.destroy()
