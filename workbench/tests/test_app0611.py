"""Real-widget equivalence and lifecycle regressions, synthetic only.
The oracle is the 0.1.60 update_controls source; import adapted for standalone tests.
"""
import itertools
import os
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch
from tk_test_support import require_tk

from xc90.offline_registry import OfflineJobRegistry
from test_offline_registry061 import ManualThread


class AppTests(unittest.TestCase):
    def setUp(self):
        require_tk()
        import tkinter as tk
        from xc90 import ui
        self.tk=tk;self.ui=ui
        home=tempfile.TemporaryDirectory();self.addCleanup(home.cleanup)
        env=patch.dict(os.environ,{'LOCALAPPDATA':home.name,'APPDATA':home.name});env.start();self.addCleanup(env.stop)
        self.root=tk.Tk()
        self.addCleanup(self.destroy)
        # No discovery of local vendor drivers; the alternate selector is synthetic only.
        with patch.object(ui,'discover_drivers',return_value=[dict(name='Synthetic selector',bits=32,registry='synthetic')]):
            self.app=ui.Application(self.root)
        self.root.update_idletasks()

    def destroy(self):
        if hasattr(self,'app'):
            self.app.executor.shutdown(wait=False)
        try:
            for ident in self.root.tk.call('after','info'):self.root.after_cancel(ident)
            self.root.destroy()
        except self.tk.TclError:pass

    def spin(self,condition,limit=3.5):
        end=time.monotonic()+limit
        while time.monotonic()<end:
            try:self.root.update()
            except self.tk.TclError:return condition()
            if condition():return True
            time.sleep(.01)
        return condition()

    def destroyed(self):
        try:return not self.root.winfo_exists()
        except self.tk.TclError:return True

    def test_160_reachable_states_real_widget_adapter(self):
        app=self.app;n=0
        def snapshot():
            out={}
            for name,w in vars(app).items():
                if isinstance(w,self.tk.Widget) and (name.endswith(('_button','_choice','_check')) or name in ('choice','speed')):
                    try:out[name]=str(w.cget('state'))
                    except self.tk.TclError:pass
            return out
        for busy,closing,connected,present,hw,sup,review,sel in itertools.product((False,True),repeat=8):
            if connected and not present or not present and hw:continue
            app.busy=busy;app.closing=closing;app.connected=connected;app.has_supported=sup
            app.session=types.SimpleNamespace(source='hardware' if hw else 'simulation',transport=object()) if present else None
            app.review_content='x' if review else '';app.choice.current(int(sel))
            legacy_update_controls(app);a=snapshot();app.update_controls();b=snapshot();n+=1
            self.assertEqual(a,b,(busy,closing,connected,present,hw,sup,review,sel))
            self.assertIn('clear_button',a)
        self.assertEqual(n,160)

    def test_callback_failure_keeps_pump_and_close(self):
        app=self.app;ManualThread.pending.clear()
        # Replace the registry only inside this test with an inert manual worker.
        r=OfflineJobRegistry(lambda e:'safe',lambda:not(app.busy or app.connected or app.closing),thread_factory=ManualThread)
        r.register('sql-search',lambda i,c,p:'SYNTHETIC RESULT');app.offline=r
        app.submit_offline_review('sql-search',('x','q'),'T',('x',))
        self.assertEqual(str(app.connect_button.cget('state')),'disabled')
        app.submit_offline_review('sql-search',('x','q'),'T',('x',));self.assertIn('already running',app.status.get())
        ManualThread.pending.pop(0)()
        app.connect();self.assertFalse(app.busy)  # result pending: still blocked
        app.show_review=lambda *a:(_ for _ in ()).throw(RuntimeError('/private/path'))
        app.events.put(('progress','Synthetic event still delivered'))
        with patch.object(self.ui.messagebox,'showerror') as err:
            self.assertTrue(self.spin(lambda:err.called and app.status.get()=='Synthetic event still delivered'))
            self.assertNotIn('/private/path',str(err.call_args))
            self.assertEqual(str(app.connect_button.cget('state')),'normal')
            self.assertTrue(self.root.tk.call('after','info'))
            self.assertFalse(app.offline_callbacks)
            app.on_close();self.assertTrue(self.spin(self.destroyed))

    def test_poll_exception_does_not_stop_pump(self):
        app=self.app;original=app.offline.poll
        with patch.object(app.offline,'poll',side_effect=[RuntimeError('synthetic'),original()]):
            app.events.put(('progress','Synthetic event still delivered'))
            self.assertTrue(self.spin(lambda:app.status.get()=='Synthetic event still delivered'))
        self.assertTrue(self.root.tk.call('after','info'))
        app.on_close();self.assertTrue(self.spin(self.destroyed))

    def test_close_with_noncooperative_offline_job(self):
        app=self.app;entered=threading.Event();release=threading.Event()
        r=OfflineJobRegistry(lambda e:'safe',lambda:not(app.busy or app.connected or app.closing))
        def job(i,c,p):entered.set();release.wait(10);return 'late'
        r.register('sql-search',job);app.offline=r;app.submit_offline_review('sql-search',('x','q'),'T',('x',))
        self.assertTrue(entered.wait(2))
        try:
            start=time.monotonic();app.on_close();self.assertTrue(self.spin(self.destroyed,3.5));self.assertLess(time.monotonic()-start,3.5)
        finally:release.set()
        end=time.monotonic()+2
        while not r.drained() and time.monotonic()<end:time.sleep(.01)
        self.assertTrue(r.drained())

    def test_simulator_connect_state_invariant(self):
        app=self.app;self.assertEqual(app.mode_status().connection,'disconnected')
        app.choice.current(0);app.connect();self.assertTrue(app.connecting);self.assertEqual(app.mode_status().connection,'connecting')
        self.assertTrue(self.spin(lambda:app.connected,5.0));self.assertIsNotNone(app.session);self.assertFalse(app.connecting)
        self.assertEqual(app.mode_status().source,'simulation');self.assertEqual(app.mode_status().connection,'connected')
        app.on_close();self.assertTrue(self.spin(self.destroyed,5.0))


def legacy_update_controls(self):
    idle = not self.busy and not self.closing
    ready = idle and self.connected
    def enable(widget, flag):
        widget.configure(state="normal" if flag else "disabled")
    enable(self.connect_button, idle and not self.connected)
    enable(self.disconnect_button, ready)
    enable(self.refresh_button, idle and not self.connected)
    enable(self.report_button, idle and self.session is not None)
    enable(self.review_current_button, idle and self.session is not None)
    enable(self.review_open_button, idle)
    enable(self.compare_button, idle)
    enable(self.vida_log_button, idle)
    enable(self.fault_coverage_button, idle and not self.connected)
    enable(self.tcm_dashboard_button, idle and not self.connected)
    enable(self.research_open_button, idle and not self.connected)
    enable(self.research_baseline_button, idle and not self.connected)
    enable(self.research_cold_button, idle and not self.connected)
    enable(self.research_library_button, idle and not self.connected)
    enable(self.vida_db_import_button, idle and not self.connected)
    enable(self.vida_db_library_button, idle and not self.connected)
    enable(self.vida_db_search_button, idle and not self.connected)
    enable(self.definition_audit_button, idle and not self.connected)
    enable(self.replay_button, idle and not self.connected)
    enable(self.workspace_button, idle and not self.connected)
    enable(self.network_button, idle and not self.connected)
    enable(self.simulation_button, idle and not self.connected)
    enable(self.investigation_button, idle and not self.connected)
    enable(self.events_button, idle and not self.connected)
    enable(self.service_button, idle and not self.connected)
    enable(self.service_library_button, idle and not self.connected)
    enable(self.maintenance_button, idle and not self.connected)
    enable(self.reliability_button, idle and not self.connected)
    enable(self.hub_button, idle and not self.connected)
    enable(self.tcm_evidence_button, idle)
    enable(self.saved_graph_button, idle)
    enable(self.setup_button, idle)
    enable(self.custom_button, ready and self.has_supported)
    enable(self.review_save_button, idle and bool(self.review_content))
    for widget in (self.scan_button, self.vin_button):
        enable(widget, ready)
    for widget in (self.snapshot_button, self.log_button):
        enable(widget, ready and self.has_supported)
    from xc90.active_service import available
    enable(self.clear_button, ready and available(self.session.transport))
    enable(self.stop_button, self.busy)
    enable(self.volvo_button, ready)
    enable(self.cem_button, ready and self.session.source == "hardware")
    enable(self.body_fault_button, ready and self.session.source == "hardware")
    self.body_choice.configure(state="readonly" if idle else "disabled")
    enable(self.cem_position_button, ready and self.session.source == "hardware")
    enable(self.cem_current_button, idle and self.session is not None)
    enable(self.cem_open_button, idle)
    enable(self.cem_compare_button, idle)
    enable(self.check_button, ready and self.has_supported)
    enable(self.module_scan_button, ready)
    enable(self.tcm_parameters_button, idle)
    enable(self.tcm_compare_button, idle)
    enable(self.tcm_run_review_button, idle)
    enable(self.tcm_csv_button, idle)
    enable(self.fault_current_button, idle and self.session is not None)
    enable(self.fault_open_button, idle)
    enable(self.body_log_button, idle)
    enable(self.tcm_record_button, ready)
    enable(self.temperature_button, ready)
    enable(self.adaptive_check, idle)
    self.volvo_choice.configure(state="readonly" if ready else "disabled")
    self.operation_choice.configure(state="readonly" if ready else "disabled")
    enable(self.csv_button, idle and self.session is not None)
    self.choice.configure(state="readonly" if idle and not self.connected else "disabled")
    self.speed.configure(state="readonly" if idle and not self.connected and self.choice.current() > 0 else "disabled")
    self.group_choice.configure(state="readonly" if idle else "disabled")
