"""Golden baseline copied from 0.1.60 update_controls, excluding the service control."""
import unittest
from itertools import product
from types import SimpleNamespace
from xc90.control_state import ControlInputs, compute_controls

class Widget:
    def configure(self, **kw):self.state=kw['state']

class Oracle:
    def __getattr__(self,name):
        widget=Widget();setattr(self,name,widget);return widget
    def apply(self):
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
        enable(self.stop_button, self.busy)
        enable(self.volvo_button, ready)
        enable(self.cem_button, ready and self.source == "hardware")
        enable(self.body_fault_button, ready and self.source == "hardware")
        self.body_choice.configure(state="readonly" if idle else "disabled")
        enable(self.cem_position_button, ready and self.source == "hardware")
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


class ControlStateTests(unittest.TestCase):
    def test_all_256_combinations(self):
        for busy,closing,connected,present,hardware,has_supported,review,selected in product((False,True),repeat=8):
            o=Oracle();o.busy=busy;o.closing=closing;o.connected=connected;o.session=object() if present else None;o.source='hardware' if hardware else 'simulation';o.has_supported=has_supported;o.review_content='x' if review else '';o.choice=Widget();o.choice.current=lambda:int(selected)
            o.apply()
            m=compute_controls(ControlInputs(busy,closing,connected,present,o.source,has_supported,review,selected))
            actual={k:v.state for k,v in vars(o).items() if isinstance(v,Widget)}
            expected={k:'normal' if v else 'disabled' for k,v in m.enabled.items()}
            expected.update({k:'readonly' if v else 'disabled' for k,v in m.readonly.items()})
            self.assertEqual(actual,expected)
            self.assertNotIn('clear_button',m.enabled)
