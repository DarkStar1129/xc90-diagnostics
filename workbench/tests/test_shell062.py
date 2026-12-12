"""Optional shell integration tests: synthetic only, no adapter discovery or I/O."""
import itertools
import os
import tempfile
import types
import unittest
from unittest.mock import patch
from test_gui_support import create_root, require_tk


class ShellTests(unittest.TestCase):
    def setUp(self):
        tk=require_tk()
        from xc90 import ui
        self.tk=tk
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        env=patch.dict(os.environ,{'LOCALAPPDATA':temp.name,'APPDATA':temp.name});env.start();self.addCleanup(env.stop)
        self.root=create_root(self)
        with patch.object(ui,'discover_drivers',return_value=[dict(name='Synthetic selector',bits=32,registry='synthetic')]):
            self.app=ui.Application(self.root)
        self.root.update_idletasks()
        self.addCleanup(self.close)

    def close(self):
        self.app.executor.shutdown(wait=False)

    def activate(self):
        self.app.toggle_sidebar();self.root.update_idletasks();return self.app.shell

    def test_default_off_same_notebook_and_all_original_controls(self):
        from xc90.shell_ui import WORKSPACES
        a=self.app;notebook=a.notebook;tabs=notebook.tabs();original=a.legacy_viewport.body.pack_slaves();clear=a.clear_button
        self.assertIsNone(a.shell)
        shell=self.activate();self.assertTrue(shell.enabled)
        for w in WORKSPACES:
            shell.navigate(w);self.root.update_idletasks()
            self.assertIs(a.notebook,notebook);self.assertEqual(notebook.tabs(),tabs);self.assertIs(a.clear_button,clear)
            self.assertEqual(bool(clear.winfo_manager()),w=='Legacy interface')
        a.toggle_sidebar();self.assertFalse(shell.enabled);self.assertEqual(a.legacy_viewport.body.pack_slaves(),original)
        self.assertEqual(clear.winfo_manager(),'pack');self.assertEqual(shell._keys,[])

    def test_control_states_match_in_160_reachable_states(self):
        from xc90.control_state import ControlInputs,compute_controls
        a=self.app;shell=self.activate();count=0
        for busy,closing,connected,present,hw,sup,review,sel in itertools.product((False,True),repeat=8):
            if connected and not present or not present and hw:continue
            a.busy=busy;a.closing=closing;a.connected=connected;a.has_supported=sup
            a.session=types.SimpleNamespace(source='hardware' if hw else 'simulation',transport=object()) if present else None
            a.review_content='x' if review else '';a.choice.current(int(sel))
            a.update_controls();state=compute_controls(ControlInputs(busy,closing,connected,present,a.session.source if present else None,sup,review,sel))
            self.assertNotIn('clear_button',shell.controls)
            for key,widgets in shell.controls.items():
                self.assertIn(key,state.enabled)
                for w in widgets:self.assertEqual(str(w.cget('state')),str(getattr(a,key).cget('state')))
            if present and not hw:self.assertIn('SIMULATOR',shell.mode_label.cget('text'))
            count+=1
        self.assertEqual(count,160)
        a.busy=a.closing=a.connected=False;a.session=None

    def test_switch_guard_and_job_navigation_cancellation(self):
        from xc90.offline_registry import OfflineJobRegistry
        from test_offline_registry061 import ManualThread
        a=self.app;shell=self.activate();ManualThread.pending.clear()
        r=OfflineJobRegistry(lambda e:'safe',lambda:not(a.busy or a.connected or a.closing),thread_factory=ManualThread)
        r.register('sql-search',lambda i,c,p:'synthetic result');a.offline=r
        j=r.submit('sql-search',('db','term'),'synthetic');a.update_controls()
        self.assertEqual(shell.jobs_button.cget('text'),'Jobs: 1');self.assertEqual(str(shell.controls['connect_button'][0].cget('state')),'disabled')
        a.toggle_sidebar();self.assertTrue(shell.enabled)
        shell.navigate('Diagnostics');self.assertEqual(r.active()[0].job_id,j)
        shell.show_jobs();self.root.update_idletasks()
        line=shell.job_rows.winfo_children()[0];line.winfo_children()[-1].invoke()
        ManualThread.pending.pop()();a._pump_once();self.assertEqual(r.active(),())
        self.assertEqual(str(shell.controls['connect_button'][0].cget('state')),'normal')
        a.toggle_sidebar();self.assertFalse(shell.enabled)

    def test_result_delivery_uses_existing_review(self):
        a=self.app;shell=self.activate();a.show_review('Synthetic review','OFFLINE TEST')
        self.assertEqual(shell.workspace,'Sessions');self.assertEqual(a.review_content,'Synthetic review')
        self.assertEqual(a.review_text.get('1.0','end-1c'),'Synthetic review')

    def test_responsive_navigation_and_theme(self):
        from xc90.tk_design import apply
        a=self.app;shell=self.activate();self.root.geometry('800x540');self.root.deiconify();self.root.update()
        for theme in ('Light','Dark','Legacy'):
            for scale in (100,150,200):
                with self.subTest(theme=theme,scale=scale):
                    apply(self.root,theme,scale);self.root.update_idletasks();shell.navigate('Legacy interface');self.root.update_idletasks()
                    bottom=self.root.winfo_rooty()+self.root.winfo_height()
                    self.assertLessEqual(shell.nav_buttons[-1].winfo_rooty()+shell.nav_buttons[-1].winfo_height(),bottom)
                    self.assertLessEqual(shell.modebar.winfo_rooty()+shell.modebar.winfo_height(),bottom)
                    self.assertTrue(shell.jobs_button.winfo_ismapped());self.assertTrue(shell.switch.winfo_ismapped())
                    shell.navigate('Vehicle Overview')
        a.toggle_sidebar();self.assertFalse(shell.enabled)
