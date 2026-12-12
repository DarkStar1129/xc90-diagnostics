"""Claude scratch app-level tests (synthetic, offline, no vehicle)."""
import os, subprocess, time, types, unittest, itertools, threading, textwrap
import tkinter as tk
from unittest import mock
from xc90 import ui as U

def old_update_controls():
    src=subprocess.run(['git','show','4d23f3e:workbench/xc90/ui.py'],capture_output=True,text=True,cwd=os.environ['RV']).stdout
    import ast
    tree=ast.parse(src)
    for n in ast.walk(tree):
        if isinstance(n,ast.FunctionDef) and n.name=='update_controls':
            code=textwrap.dedent(ast.get_source_segment(src,n));ns={}
            exec(compile(code,'old_update_controls','exec'),vars(U),ns);return ns['update_controls']

WIDGETS=None
def snapshot(app):
    out={}
    for name,w in vars(app).items():
        if isinstance(w,(tk.Widget,)) and name.endswith(('_button','_choice','_check')) or name in ('choice','speed'):
            try:out[name]=str(w.cget('state'))
            except Exception:pass
    return out

class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk();cls.app=U.Application(cls.root);cls.root.update()
    @classmethod
    def tearDownClass(cls):
        try:cls.root.destroy()
        except tk.TclError:pass
    def test_a_real_widget_equivalence_reachable_states(self):
        old=old_update_controls();app=self.app;n=0
        transport=object()
        for busy,closing,connected,present,hw,sup,review,sel in itertools.product((0,1),repeat=8):
            if connected and not present:continue   # unreachable: connected implies a session
            app.busy=bool(busy);app.closing=bool(closing);app.connected=bool(connected);app.has_supported=bool(sup)
            app.session=types.SimpleNamespace(source='hardware' if hw else 'simulation',transport=transport) if present else None
            if not present and hw:continue
            app.review_content='x' if review else '';app.choice.current(1 if sel and len(app.choice['values'])>1 else 0)
            old(app);a=snapshot(app);app.update_controls();b=snapshot(app);n+=1
            self.assertEqual(a,b,(busy,closing,connected,present,hw,sup,review,sel))
        print('reachable states compared:',n,'widgets:',len(a))
    def test_b_offline_interlock_and_pump_exception(self):
        app=self.app;app.busy=app.closing=app.connected=False;app.session=None
        ev=threading.Event()
        app.offline.kinds['sql-search']=lambda i,c,p:ev.wait(5) and 'RESULT'
        with mock.patch.object(U.messagebox,'showerror'):
            app.submit_offline_review('sql-search',('x','q'),'T',('x',))
        app.update_controls();self.assertEqual(str(app.connect_button.cget('state')),'disabled')
        ev.set();time.sleep(0.1)
        self.assertEqual(str(app.connect_button.cget('state')),'disabled')  # result awaiting delivery
        app.connect()  # must refuse
        self.assertFalse(app.busy)
        # Make the delivery callback raise: does the main pump keep running?
        calls=[]
        def boom(*a):raise RuntimeError('render failed')
        app.show_review=boom
        app.root.report_callback_exception=lambda *a:calls.append(a)
        before=len(app.root.tk.call('after','info'))
        for _ in range(30):app.root.update();time.sleep(0.02)
        app.root.update()
        after=app.root.tk.call('after','info')
        self.assertTrue(calls,'callback exception reported')
        print('after ids pending after callback exception:',len(after),'before',before)
        self.assertEqual(str(app.connect_button.cget('state')),'disabled','CONFIRMED: controls not refreshed after callback exception')

if __name__=='__main__':unittest.main()

class CloseTests(unittest.TestCase):
    def run_close(self,break_pump):
        root=tk.Tk();app=U.Application(root);root.update()
        ev=threading.Event()
        app.offline.kinds['sql-search']=lambda i,c,p:ev.wait(10) and 'R'
        app.submit_offline_review('sql-search',('x','q'),'T',('x',))
        if break_pump:
            ev.set();time.sleep(0.05)
            app.show_review=lambda *a:(_ for _ in ()).throw(RuntimeError('x'))
            root.report_callback_exception=lambda *a:None
            for _ in range(5):root.update();time.sleep(0.05)
        t=time.monotonic();app.on_close();destroyed=False
        while time.monotonic()-t<6:
            try:
                root.update();time.sleep(0.02)
                if not root.winfo_exists():destroyed=True;break
            except tk.TclError:destroyed=True;break
        ev.set()
        if not destroyed:root.destroy()
        return destroyed,time.monotonic()-t
    def test_noncooperative_close_deadline(self):
        d,t=self.run_close(False);print('noncooperative close: destroyed=%s after %.2fs'%(d,t));self.assertTrue(d);self.assertLess(t,4)
    def test_close_after_pump_death(self):
        d,t=self.run_close(True);print('close after pump death: destroyed=%s after %.2fs'%(d,t));self.assertFalse(d,'CONFIRMED: window cannot close once pump died')
