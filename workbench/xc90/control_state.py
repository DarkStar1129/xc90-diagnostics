"""Presentation-only enablement; service authorization intentionally excluded."""
from dataclasses import dataclass
from typing import Optional
from types import MappingProxyType
from .view_models import ControlState

@dataclass(frozen=True)
class ControlInputs:
    busy: bool
    closing: bool
    connected: bool
    session_present: bool
    source: Optional[str]
    has_supported: bool
    review_available: bool
    hardware_selected: bool


def compute_controls(i):
    idle = not i.busy and not i.closing
    ready = idle and i.connected
    enabled = {
        'connect_button': idle and not i.connected,
        'disconnect_button': ready,
        'refresh_button': idle and not i.connected,
        'report_button': idle and i.session_present,
        'review_current_button': idle and i.session_present,
        'review_open_button': idle,
        'compare_button': idle,
        'vida_log_button': idle,
        'fault_coverage_button': idle and not i.connected,
        'tcm_dashboard_button': idle and not i.connected,
        'research_open_button': idle and not i.connected,
        'research_baseline_button': idle and not i.connected,
        'research_cold_button': idle and not i.connected,
        'research_library_button': idle and not i.connected,
        'vida_db_import_button': idle and not i.connected,
        'vida_db_library_button': idle and not i.connected,
        'vida_db_search_button': idle and not i.connected,
        'definition_audit_button': idle and not i.connected,
        'replay_button': idle and not i.connected,
        'workspace_button': idle and not i.connected,
        'network_button': idle and not i.connected,
        'simulation_button': idle and not i.connected,
        'investigation_button': idle and not i.connected,
        'events_button': idle and not i.connected,
        'service_button': idle and not i.connected,
        'service_library_button': idle and not i.connected,
        'maintenance_button': idle and not i.connected,
        'reliability_button': idle and not i.connected,
        'hub_button': idle and not i.connected,
        'tcm_evidence_button': idle,
        'saved_graph_button': idle,
        'setup_button': idle,
        'custom_button': ready and i.has_supported,
        'review_save_button': idle and i.review_available,
        'stop_button': i.busy,
        'volvo_button': ready,
        'cem_button': ready and i.source == "hardware",
        'body_fault_button': ready and i.source == "hardware",
        'cem_position_button': ready and i.source == "hardware",
        'cem_current_button': idle and i.session_present,
        'cem_open_button': idle,
        'cem_compare_button': idle,
        'check_button': ready and i.has_supported,
        'module_scan_button': ready,
        'tcm_parameters_button': idle,
        'tcm_compare_button': idle,
        'tcm_run_review_button': idle,
        'tcm_csv_button': idle,
        'fault_current_button': idle and i.session_present,
        'fault_open_button': idle,
        'body_log_button': idle,
        'tcm_record_button': ready,
        'temperature_button': ready,
        'adaptive_check': idle,
        'csv_button': idle and i.session_present,
        'scan_button': ready,
        'vin_button': ready,
        'snapshot_button': ready and i.has_supported,
        'log_button': ready and i.has_supported,
    }
    readonly = {
        'body_choice': idle,
        'volvo_choice': ready,
        'operation_choice': ready,
        'choice': idle and not i.connected,
        'speed': idle and not i.connected and i.hardware_selected,
        'group_choice': idle,
    }
    return ControlState(MappingProxyType(enabled), MappingProxyType(readonly))
