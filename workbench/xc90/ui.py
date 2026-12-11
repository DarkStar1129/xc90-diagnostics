"""Tk desktop UI. All driver calls run serially on one worker thread."""
import queue
import time
import json
import sqlite3
import struct
import threading
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

from . import VERSION
from .j2534 import J2534, discover_drivers
from .session import Session, Simulator
from .obd import LIVE_GROUPS, PIDS
from .recording import settings, selected_pids, IGNITION_STATES, ENGINE_STATES
from .graph_ui import SavedGraphs
from .polling import interval
from .volvo_uds import TARGETS, OPERATIONS, operations_for, format_result
from .review import load_report, render_review, save_text
from .compare import render_comparison
from .vida_log import load_log, render_log_review
from .tcm_evidence import load_evidence
from .voltage import VoltageState
from .tcm_parameters import load_parameter_summary, RAW_OPERATIONS
from .tcm_recording import settings as tcm_settings, render_comparison as render_tcm_comparison
from .volvo_uds import MODULES
from .tcm_temperature import latest as latest_temperature


COVERAGE = """XC90 WORKBENCH — READ-ONLY DIAGNOSTIC COVERAGE (historical); see RELEASE_045 for separate experimental service path

0.1.29: Session review -> Import VIDA evidence / Nov 27 baseline. Offline only;
raw candidate identifiers do not authorize new live reads.

2007 XC90 3.2 AWD, Windows 7 SP1, Python 3.8.10 32-bit, existing Mongoose.
0.1.22: CEM / Body tab reviews raw checks. 6C41 passed car test; new 1A04 remains experimental.
0.1.19: Session review -> Current fault summary / Saved fault summary.
These offline views send no requests. Keep 0.1.18 as the car-tested fallback.
0.1.18 adds BCM, DEM, and Target 32 fault-code reads using fixed VIDA requests.
Volvo diagnostics -> choose the module -> its fault-code operation -> Read selected target.
BCM/DEM/Target 32 fault reads passed the supplied 0.1.18 car test.
Only status mask 20 is requested for these targets, not all fault statuses.
0.1.17 adds offline TCM recording review and separate TCM CSV export.
Session review -> Review TCM recording or Export saved TCM CSV.
Review checks timer metadata, raw replies, temperatures, and later engine samples.
0.1.15 adds timed raw TCM recording and saved raw-capture comparison.
Volvo diagnostics -> Record TCM: select D904-only or all ten recorded DIDs.
Choose 30-300 seconds and a 2-10 second pause after each completed scan.
Stop or the timer ends the run; in-flight native requests can overrun a deadline.
0.1.16 adds D904 Celsius/Fahrenheit display and saved TCM temperature graphs.
VIDA matched 26, 41 and 63 C. Other 0..200 C values are provisional; negatives unknown.
Read temperature checks TCM identity then reads D904 once. No operating-limit judgment.
User notes describe your observations, not automatic ignition/engine detection.
Export JSON after recording. The last five complete/partial TCM runs are retained.
The latest 30 individual Volvo operations remain available separately.
Session review -> Compare TCM captures: choose A then B; latest attempted data wins.
Known VIN, source or TCM identity differences prevent comparison. Missing identity
is flagged. Changed raw bytes do not imply a fault or an engineering-unit change.
Manual stop and automatic finish passed supplied 0.1.15 car tests.
The new temperature card and post-TCM engine read still await a car check.

VOLTAGE MONITOR
Adapter supply refreshes about every two seconds while connected and idle.
It pauses during recordings, snapshots and scans to keep driver calls serialized.
ECU voltage updates when PID 42 is read; choose control-module voltage for logging.
The source, age, simulation and stale/disconnected states are shown separately.
No battery-health judgment or calibration offset is applied. Export JSON retains
adapter samples separately from engine measurements; CSV covers engine data. The separate TCM graph reads JSON raw captures.

MODULE INVENTORY
Modules -> Scan known modules reads four identity fields at six fixed addresses.
It does not scan every address or the low-speed network. At most 24 requests;
each has a five-second deadline. Stop prevents further requests.
Partial identities and no replies remain partial/unknown, never "not present".
Target 32 can give partial replies. Export JSON preserves the scan and read evidence.

RECORDINGS
Engine readings -> Recording setup: duration, label, ignition/engine state and notes.
Start recording uses the selected group, or Custom selection from Choose measurements.
Only implemented PIDs advertised by the connected ECU are available. Snapshot still reads all.
Timer uses a monotonic clock; an in-flight driver request can finish after the deadline.
Stop ends the run early. Export JSON to save notes, run metadata, samples and explicit gaps.
CSV keeps successful samples, adding elapsed_s, recording_id and sequence columns.
User-entered conditions describe the start; they are not measured or updated automatically.

SAVED GRAPHS
Session review -> Graph saved JSON. Open a report without connecting to the car.
Select a recording and measurement; move the pointer to inspect values.
Explicit missing samples, recording boundaries and long time gaps break the line.
New reports use monotonic sample timing. Older reports use timestamps or sample order
if their clock moved backward. Choose the long-gap threshold in the graph window.

SESSION REVIEW
Open saved Workbench JSON, or review the current idle session. This sends no
vehicle requests and does not import old readings into the live display.
See communication outcomes, module identities, filtered faults and engine
min/max/mean/last values. Save the review as text; preserve the original JSON.
Statistics cover retained samples, with a sample-weighted mean. Imported
files are historical records, not a live connection. Simulator data is labeled.

COMPARE TWO RECORDINGS
Session review -> Compare two JSON files. Choose baseline A, then follow-up B.
Compare latest module identities and fault attempts using the same filters,
engine statistics with matching units, and timings for identical requests.
Failed/missing reads remain unknown. Not returned does not mean cleared/repaired.
Different known VINs or mixed hardware/simulator reports are rejected.
Missing VINs are flagged. A/B order is chosen by you, not the laptop clock.

INSPECT VIDA LOG
Session review -> Inspect VIDA log. Open the saved vehicle log or VIDA.log.
View separate sessions, warnings, parameter-selection references and read
request/reply evidence. This format-specific inspector matches semantic log
lines by session/thread and response header; it does not verify raw CAN IDs.
Only already verified Workbench definitions are decoded. Other identifiers
remain raw evidence, with no guessed units. Nothing from a log is replayed.

VOLVO READS
ECM, CEM, TCM, BCM, DEM and target 32 identification using recorded requests.
TCM is addressed directly at 18DA18F1; VIDA does not need to recognize it first.
TCM identity and fault reads require no security access or vehicle changes.
ECM faults: original mask 0C, plus broader mask 2E. TCM faults: mask 20.
These are filtered lists, not all-status or all-module scans. No reply means
unknown. Identity reads alone do not establish that a module is fault-free.
Fault bytes are retained with their module prefix and raw status.
D904 positive temperature interpretation is bounded and limited to matched TCM software.

RUN READ-ONLY CHECK
On Volvo diagnostics, this button reads engine RPM and module voltage, then
ECM/CEM/TCM identification, TCM faults and both ECM fault filters. It finishes
by verifying fresh RPM and voltage replies again, without reconnecting.
If baseline engine replies fail, module reads are not attempted. If no TCM
identity decodes, its fault step is skipped. Other missing replies remain
unknown; they do not prevent the final engine check. A driver error aborts
and closes the session. Stop prevents further requests; it can interrupt the
check before the final engine verification. Export JSON even after a failure.
The button reports communication success, not that the vehicle has no faults.

CAR CHECK (OPTIONAL)
Close VIDA and other scanners. Park, ignition II, engine off, charger connected.
Connect + identify. Open Volvo diagnostics -> Run read-only check -> Export JSON.
Do not change the VIDA profile or restart the laptop before this Workbench check
if you want to test whether direct TCM reads work in the current condition.
Disconnect before reopening VIDA. Individual reads remain available.

ENGINE DATA
31 engine measurements, adaptive polling, graphs and exports retained.
Engine polling resumes only when requested; no overlapping driver operations.
CSV has successful engine samples only. JSON has all diagnostic results.

LIMITS AND REPORTS
No vehicle writes, key programming, code clearing, security access, actuation,
resets, firmware, or low-speed cabin scan.
Diagnostic read requests and ISO-TP flow control are transmitted.
No driver changes, external packages or network access required.
Keep reports before reconnecting/closing: results are held in memory.
Reports may contain VIN, serials and local paths. Simulator data is fictional.
Retention: 20,000 samples/trace rows, 200 request summaries, 30 Volvo operations,
10 guided diagnostic checks. Laptop clock changes do not affect polling age.
"""


class Application:
    def __init__(self, root):
        self.root = root
        self.root.title("XC90 Workbench " + VERSION + " | diagnostic / experimental service prototype")
        width = min(1060, max(800, self.root.winfo_screenwidth() - 80))
        height = min(700, max(540, self.root.winfo_screenheight() - 100))
        self.root.geometry("%dx%d" % (width, height))
        self.root.minsize(800, 540)
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.session = None
        self.busy = self.connected = self.closing = False
        self.has_supported = False
        self.reading_times = {}
        self.review_content = ""
        self.review_paths = ()
        self.review_origin = tk.StringVar(value="Open a saved JSON or review the current idle session. No vehicle requests are sent.")
        self.adaptive = tk.BooleanVar(value=True)
        self.volvo_target = tk.StringVar(value=next(iter(TARGETS)))
        self.volvo_operation = tk.StringVar(value="Identification")
        self.capture_note = tk.StringVar()
        self.poll_status = tk.StringVar(value="Adaptive polling ready; actual rate depends on the adapter and ECU.")
        self.history = defaultdict(lambda: deque(maxlen=120))
        self.drivers = []
        self.status = tk.StringVar(value="Choose simulator or installed Mongoose driver.")
        self.detail = tk.StringVar(value="Profile: 2007 XC90 3.2 AWD | Vehicle identity not yet read")
        self.link = tk.StringVar(value="Vehicle link: not tested")
        self.driver = tk.StringVar()
        self.baud = tk.StringVar(value="500000")
        self.live_group = tk.StringVar(value="Engine overview")
        self.voltage_state = VoltageState()
        self.voltage_pending = False
        self.next_voltage_at = 0.0
        self.custom_pids = ()
        self.saved_recording_count = 0
        self.saved_tcm_recording_count = 0
        self.recording_save_status = tk.StringVar(value="No timed/live recordings in this session yet.")
        self.recording_duration = None
        self.recording_notes = {}
        self.recording_summary = tk.StringVar(value="Duration: until stopped | conditions: Unknown | Export JSON after recording")
        self.banner = tk.StringVar(value="SIMULATOR SELECTED — fictional data; no vehicle connection")
        self.build()
        self.restore_theme()
        self.refresh()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self.pump)

    def build(self):
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TLabel", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=5)
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=26)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        body = ttk.Frame(self.root, padding=10)
        body.pack(fill="both", expand=True)
        header = ttk.Frame(body); header.pack(fill="x")
        ttk.Label(header, text="XC90  /  WORKBENCH", font=("Segoe UI", 20, "bold")).pack(side="left")
        self.hub_button = ttk.Button(header,text="Integrated workspace",command=self.hub_open); self.hub_button.pack(side="right")
        self.theme_button = ttk.Button(header,text="Light / Dark",command=self.toggle_theme);self.theme_button.pack(side="right",padx=6)
        ttk.Label(body, text="2007 · 3.2 AWD     |     29-bit CAN / 500 kbit/s | Prototype " + VERSION).pack(anchor="w")
        self.banner_label = tk.Label(body, textvariable=self.banner, anchor="w", padx=10, pady=8,
                                     bg="#fff0c2", fg="#664600", font=("Segoe UI", 11, "bold"))
        self.banner_label.pack(fill="x", pady=(12, 8))
        line = ttk.Frame(body)
        line.pack(fill="x")
        ttk.Label(line, text="Interface").pack(side="left")
        self.choice = ttk.Combobox(line, textvariable=self.driver, state="readonly", width=59)
        self.choice.pack(side="left", padx=8, fill="x", expand=True)
        self.choice.bind("<<ComboboxSelected>>", self.selection_changed)
        self.refresh_button = ttk.Button(line, text="Find drivers", command=self.refresh)
        self.refresh_button.pack(side="left")
        ttk.Label(line, text=" CAN bit/s").pack(side="left")
        self.speed = ttk.Combobox(line, textvariable=self.baud, state="readonly", width=8,
                                  values=("500000",))
        self.speed.pack(side="left", padx=(5, 0))
        voltage_bar = ttk.Frame(body)
        voltage_bar.pack(fill="x", pady=(5, 0))
        self.voltage_widgets = {}
        for key in ("adapter", "ecu"):
            card = ttk.Frame(voltage_bar)
            card.pack(side="left", fill="x", expand=True)
            value = tk.Label(card, text="-- V", font=("Segoe UI", 18, "bold"), fg="#64748b")
            value.pack(side="left", padx=(0, 8))
            detail = ttk.Label(card, text="Not sampled", font=("Segoe UI", 9), wraplength=240)
            detail.pack(side="left")
            self.voltage_widgets[key] = (value, detail)
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=8)
        self.connect_button = ttk.Button(controls, text="Connect + identify", command=self.connect)
        self.connect_button.pack(side="left")
        self.disconnect_button = ttk.Button(controls, text="Disconnect", command=self.disconnect)
        self.disconnect_button.pack(side="left", padx=5)
        self.report_button = ttk.Button(controls, text="Export JSON report", command=self.export_json)
        self.report_button.pack(side="right")
        ttk.Label(body, textvariable=self.recording_save_status, wraplength=760, foreground="#8a4b00").pack(anchor="w")
        ttk.Label(body, textvariable=self.link, wraplength=760, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(body, textvariable=self.status, wraplength=760).pack(anchor="w")
        ttk.Label(body, textvariable=self.detail, wraplength=980).pack(anchor="w", pady=(3, 8))
        notebook = ttk.Notebook(body)
        notebook.pack(fill="both", expand=True)
        live, codes, volvo, cem, modules, review, trace, notes = [ttk.Frame(notebook, padding=9) for _ in range(8)]
        self.notebook, self.cem_tab = notebook, cem
        for frame, title in zip((live, codes, volvo, cem, modules, review, trace, notes),
                                ("Engine readings", "Engine codes", "Volvo diagnostics", "CEM / Body", "Modules", "Session review", "Connection trace", "Coverage")):
            notebook.add(frame, text=title)
        row = ttk.Frame(live)
        row.pack(fill="x", pady=(0, 8))
        self.snapshot_button = ttk.Button(row, text="Read all snapshot", command=self.snapshot)
        self.snapshot_button.pack(side="left")
        self.log_button = ttk.Button(row, text="Start recording", command=self.start_logging)
        self.log_button.pack(side="left", padx=5)
        self.stop_button = ttk.Button(row, text="Stop", command=self.stop.set)
        self.stop_button.pack(side="left")
        self.setup_button = ttk.Button(row, text="Recording setup", command=self.recording_setup)
        self.setup_button.pack(side="left", padx=5)
        self.csv_button = ttk.Button(row, text="Export CSV", command=self.export_csv)
        self.csv_button.pack(side="right")
        options = ttk.Frame(live)
        options.pack(fill="x", pady=(0, 5))
        ttk.Label(options, text="Live group").pack(side="left")
        self.group_choice = ttk.Combobox(options, textvariable=self.live_group,
                                        values=tuple(LIVE_GROUPS) + ("Custom selection",), state="readonly", width=21)
        self.group_choice.pack(side="left", padx=6)
        self.adaptive_check = ttk.Checkbutton(options, text="Adaptive polling", variable=self.adaptive)
        self.adaptive_check.pack(side="left")
        self.custom_button = ttk.Button(options, text="Choose measurements", command=self.choose_measurements)
        self.custom_button.pack(side="left", padx=6)
        ttk.Label(live, textvariable=self.recording_summary, wraplength=740).pack(anchor="w")
        ttk.Label(live, textvariable=self.poll_status, wraplength=940).pack(anchor="w")
        self.readings = self.tree(live, ("ecu", "pid", "name", "value", "unit", "time", "age", "state"),
                                  ("Responder", "PID", "Measurement", "Value", "Unit", "UTC time", "Age", "State"),
                                  (95, 40, 210, 85, 45, 95, 65, 100), height=5)
        self.readings.bind("<<TreeviewSelect>>", lambda e: self.draw_graph())
        self.canvas = tk.Canvas(live, height=100, background="#f2f6fa", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=(8, 0))
        self.canvas.bind("<Configure>", lambda e: self.draw_graph())
        ttk.Label(live, text="Select a reading for its trend. Age tracks the last successful sample; stale values are labeled.",
                  wraplength=960).pack(anchor="w", pady=(5, 0))
        row = ttk.Frame(codes)
        row.pack(fill="x", pady=(0, 8))
        self.scan_button = ttk.Button(row, text="Read engine codes", command=self.scan_codes)
        self.scan_button.pack(side="left")
        self.vin_button = ttk.Button(row, text="Read VIN", command=self.read_vin)
        self.vin_button.pack(side="left", padx=5)
        self.clear_button = ttk.Button(row, text="Experimental emissions clear...", command=self.prepare_clear)
        self.clear_button.pack(side="left", padx=5)
        ttk.Label(codes, text="Emissions-related OBD results only. An empty table is not a clean full-vehicle scan.",
                  wraplength=940).pack(anchor="w", pady=(0, 8))
        self.code_tree = self.tree(codes, ("ecu", "type", "code", "status"),
                                  ("Responder", "Category", "Code", "Response status"),
                                  (100, 110, 120, 480), height=5)
        self.monitor_label = tk.StringVar(value="MIL / monitor status: not read")
        ttk.Label(codes, textvariable=self.monitor_label, wraplength=940).pack(anchor="w", pady=8)
        ttk.Label(codes, text="A DTC identifies a detected condition, not a confirmed failed part. "
                  "Volvo-specific code descriptions are not bundled.", wraplength=940).pack(anchor="w")
        ttk.Label(volvo, text="Six module identities and BCM/DEM/Target 32 fault reads passed supplied car tests.",
                  wraplength=940, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(volvo, text="Select a module and read, or run the complete check below. Stop engine logging first. "
                  "A missing reply means unknown.", wraplength=940).pack(anchor="w", pady=8)
        row = ttk.Frame(volvo)
        row.pack(fill="x", pady=8)
        self.volvo_choice = ttk.Combobox(row, textvariable=self.volvo_target, values=tuple(TARGETS),
                                        state="readonly", width=24)
        self.volvo_choice.pack(side="left")
        self.volvo_choice.bind("<<ComboboxSelected>>", self.select_volvo_target)
        self.operation_choice = ttk.Combobox(row, textvariable=self.volvo_operation, values=tuple(OPERATIONS),
                                            state="readonly", width=32)
        self.operation_choice.pack(side="left", padx=6)
        self.volvo_button = ttk.Button(row, text="Read selected target", command=self.read_volvo)
        self.volvo_button.pack(side="left")
        row = ttk.Frame(volvo)
        row.pack(fill="x", pady=(0, 8))
        self.check_button = ttk.Button(row, text="Run read-only check", command=self.diagnostic_check)
        self.check_button.pack(side="left")
        self.tcm_record_button = ttk.Button(row, text="Record TCM", command=self.tcm_record_setup)
        self.tcm_record_button.pack(side="left", padx=5)
        self.temperature_button = ttk.Button(row, text="Read temperature", command=self.read_temperature)
        self.temperature_button.pack(side="left", padx=5)
        ttk.Button(row, text="Stop", command=self.stop.set).pack(side="left", padx=6)
        ttk.Label(row, text="Stop ends the current operation.").pack(side="left")
        row = ttk.Frame(volvo); row.pack(fill="x", pady=(0, 5))
        ttk.Label(row, text="Capture note").pack(side="left")
        ttk.Entry(row, textvariable=self.capture_note).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Label(volvo, text="D904 temperature uses matched TCM software; other parameters stay raw. Notes: 240 characters max.", wraplength=900).pack(anchor="w")
        self.temperature_sample = None
        self.temperature_signature = None
        self.temperature_when = None
        self.temperature_value = tk.StringVar(value="TCM oil temperature: not read")
        self.temperature_detail = tk.StringVar(value="Read temperature checks TCM identity, then reads D904 once.")
        ttk.Label(volvo, textvariable=self.temperature_value, font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(5, 0))
        ttk.Label(volvo, textvariable=self.temperature_detail, wraplength=900).pack(anchor="w", pady=(0, 6))
        self.volvo_text = self.text_box(volvo)
        ttk.Label(cem, text="CEM / Body — read-only checks and selected module faults", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        row = ttk.Frame(cem); row.pack(fill="x", pady=5)
        self.cem_button = ttk.Button(row, text="Read key-status block", command=lambda: self.read_cem("A66C4101"))
        self.cem_button.pack(side="left")
        self.cem_position_button = ttk.Button(row, text="Read ignition block (experimental)", command=lambda: self.read_cem("A61A0401"))
        self.cem_position_button.pack(side="left", padx=5)
        ttk.Button(row, text="Stop", command=self.stop.set).pack(side="left")
        row = ttk.Frame(cem); row.pack(fill="x")
        ttk.Label(row, text="State / note").pack(side="left")
        self.cem_note = tk.StringVar(value="")
        self.cem_conditions = {}
        ttk.Entry(row, textvariable=self.cem_note).pack(side="left", fill="x", expand=True, padx=5)
        row = ttk.Frame(cem); row.pack(fill="x", pady=5)
        self.cem_current_button = ttk.Button(row, text="Review current", command=self.cem_review_current)
        self.cem_current_button.pack(side="left")
        self.cem_open_button = ttk.Button(row, text="Open saved JSON", command=self.cem_review_open)
        self.cem_open_button.pack(side="left", padx=5)
        ttk.Button(row, text="Key evidence (saved)", command=self.key_evidence_open).pack(side="left", padx=3)
        self.cem_compare_button = ttk.Button(row, text="Compare two JSONs", command=self.cem_compare_open)
        self.cem_compare_button.pack(side="left")
        row = ttk.Frame(cem); row.pack(fill="x", pady=3)
        self.body_target = tk.StringVar(value="CCM (29)")
        self.body_choice = ttk.Combobox(row, textvariable=self.body_target,
            values=("CEM (40)","CCM (29)","UEM (47)","REM (46)","AUD (6D)"), state="readonly", width=12)
        self.body_choice.pack(side="left")
        self.body_fault_button = ttk.Button(row, text="Read selected body faults", command=self.read_body_fault)
        self.body_fault_button.pack(side="left", padx=5)
        self.cem_summary = tk.StringVar(value="No CEM check yet. Key-status communication passed the supplied 0.1.21 car test.")
        ttk.Label(cem, textvariable=self.cem_summary, wraplength=850).pack(anchor="w", pady=(0,5))
        row = ttk.Frame(cem); row.pack(fill="x", pady=3)
        ttk.Button(row, text="Capture conditions...", command=self.edit_cem_conditions).pack(side="left")
        ttk.Button(row, text="Inspect debug logs...", command=self.debug_evidence_open).pack(side="left", padx=5)
        self.cem_conditions_label = tk.StringVar(value="Conditions: unknown; set before a live CEM/body check")
        ttk.Label(row, textvariable=self.cem_conditions_label, wraplength=650).pack(side="left", padx=5)
        self.cem_text = self.text_box(cem)
        row = ttk.Frame(modules); row.pack(fill="x", pady=(0, 5))
        self.module_scan_button = ttk.Button(row, text="Scan known modules", command=self.scan_modules)
        self.module_scan_button.pack(side="left")
        ttk.Button(row, text="Stop", command=self.stop.set).pack(side="left", padx=8)
        ttk.Label(modules, text="Six recorded addresses, identity reads only. Missing replies mean unknown, not absent.\nAll six identity reads passed the supplied 0.1.13 car test; target 32's name remains unverified.", wraplength=850).pack(anchor="w")
        self.module_tree = self.tree(modules, ("module", "target", "state", "diagnostic", "hardware"),
                                     ("Module", "Address", "Read result", "Diagnostic ID", "Hardware ID"),
                                     (100, 65, 250, 150, 150), height=6)
        self.reset_module_table()
        ttk.Label(modules, text="Export JSON retains all identity fields and scan history. Green means identified, not fault-free.\nThis is not a full-vehicle scan; low-speed cabin modules are not queried.", wraplength=850).pack(anchor="w")
        row = ttk.Frame(review)
        row.pack(fill="x", pady=(0, 8))
        self.review_current_button = ttk.Button(row, text="Review current session", command=self.review_current)
        self.review_current_button.pack(side="left")
        self.review_open_button = ttk.Button(row, text="Open saved JSON", command=self.review_open)
        self.review_open_button.pack(side="left", padx=6)
        self.review_save_button = ttk.Button(row, text="Save displayed text", command=self.review_save)
        self.review_save_button.pack(side="left")
        self.fault_coverage_button = ttk.Button(row, text="Volvo fault coverage", command=self.fault_coverage_open)
        self.fault_coverage_button.pack(side="left", padx=6)
        row = ttk.Frame(review)
        row.pack(fill="x", pady=(0, 8))
        self.compare_button = ttk.Button(row, text="Compare two JSON files", command=self.compare_open)
        self.compare_button.pack(side="left")
        self.vida_log_button = ttk.Button(row, text="Inspect VIDA log", command=self.vida_log_open)
        self.vida_log_button.pack(side="left", padx=6)
        self.saved_graph_button = ttk.Button(row, text="Graph saved JSON", command=lambda: SavedGraphs(self.root))
        self.saved_graph_button.pack(side="left", padx=6)
        ttk.Button(row, text="Graph TCM temperature", command=lambda: SavedGraphs(self.root, tcm=True)).pack(side="left", padx=6)
        row = ttk.Frame(review)
        row.pack(fill="x", pady=(0, 8))
        self.tcm_evidence_button = ttk.Button(row, text="Compare TCM evidence", command=self.tcm_evidence_open)
        self.tcm_evidence_button.pack(side="left")
        self.tcm_parameters_button = ttk.Button(row, text="TCM parameter summary", command=self.tcm_parameters_open)
        self.tcm_parameters_button.pack(side="left", padx=6)
        self.tcm_dashboard_button = ttk.Button(row, text="Offline TCM dashboard", command=lambda: self.fault_coverage_open(dashboard=True))
        self.tcm_dashboard_button.pack(side="left", padx=6)
        self.tcm_compare_button = ttk.Button(row, text="Compare TCM captures", command=self.tcm_compare_open)
        self.tcm_compare_button.pack(side="left", padx=6)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.tcm_run_review_button = ttk.Button(row, text="Review TCM recording", command=self.tcm_run_review_open)
        self.tcm_run_review_button.pack(side="left")
        self.tcm_csv_button = ttk.Button(row, text="Export saved TCM CSV", command=self.tcm_csv_export)
        self.tcm_csv_button.pack(side="left", padx=6)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.fault_current_button = ttk.Button(row, text="Current fault summary", command=self.fault_current)
        self.fault_current_button.pack(side="left")
        self.fault_open_button = ttk.Button(row, text="Saved fault summary", command=self.fault_open)
        self.fault_open_button.pack(side="left", padx=6)
        self.body_log_button = ttk.Button(row, text="Body-module log", command=self.body_log_open)
        self.body_log_button.pack(side="left", padx=6)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.research_open_button = ttk.Button(row, text="Import VIDA evidence / ZIP", command=self.research_open)
        self.research_open_button.pack(side="left")
        self.research_baseline_button = ttk.Button(row, text="Nov 27 baseline", command=lambda: self.research_open(True))
        self.research_baseline_button.pack(side="left", padx=5)
        self.research_cold_button = ttk.Button(row, text="Cold baseline", command=lambda: self.research_open(True, True))
        self.research_cold_button.pack(side="left", padx=5)
        self.research_library_button = ttk.Button(row, text="Knowledge DB", command=self.research_library)
        self.research_library_button.pack(side="left", padx=5)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.vida_db_import_button = ttk.Button(row, text="Import VIDA SQL research ZIP", command=self.vida_db_open)
        self.vida_db_import_button.pack(side="left")
        self.vida_db_library_button = ttk.Button(row, text="VIDA SQL research history", command=lambda: self.vida_db_open(True))
        self.vida_db_library_button.pack(side="left", padx=5)
        self.vida_db_search_button = ttk.Button(row,text="Search SQL metadata",command=self.vida_db_search)
        self.vida_db_search_button.pack(side="left",padx=5)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.definition_audit_button = ttk.Button(row,text="Definition audit (offline)",command=self.definition_audit)
        self.definition_audit_button.pack(side="left")
        self.replay_button = ttk.Button(row,text="Recorded measurement replay",command=self.replay_open)
        self.replay_button.pack(side="left",padx=5)
        self.workspace_button = ttk.Button(row,text="Research workspace",command=self.workspace_open)
        self.workspace_button.pack(side="left",padx=5)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.network_button = ttk.Button(row,text="Vehicle network explorer",command=self.network_open)
        self.network_button.pack(side="left")
        self.simulation_button = ttk.Button(row,text="J2534 transport laboratory",command=self.simulation_open)
        self.simulation_button.pack(side="left",padx=5)
        self.investigation_button = ttk.Button(row,text="Fault investigation",command=self.investigation_open)
        self.investigation_button.pack(side="left",padx=5)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.events_button = ttk.Button(row,text="Recorded dashboards / event analysis",command=self.events_open)
        self.events_button.pack(side="left")
        self.service_button = ttk.Button(row,text="Service document catalog",command=self.service_open)
        self.service_button.pack(side="left",padx=5)
        self.service_library_button = ttk.Button(row,text="Private service library",command=self.service_library_open)
        self.service_library_button.pack(side="left",padx=5)
        row = ttk.Frame(review); row.pack(fill="x", pady=(0, 8))
        self.maintenance_button = ttk.Button(row,text="Maintenance and reliability center",command=self.maintenance_open)
        self.maintenance_button.pack(side="left")
        self.reliability_button = ttk.Button(row,text="Diagnostic reliability / analytics",command=self.reliability_open)
        self.reliability_button.pack(side="left",padx=5)
        ttk.Label(review, textvariable=self.review_origin, wraplength=740).pack(anchor="w", pady=(0, 8))
        box = ttk.Frame(review)
        box.pack(fill="both", expand=True)
        self.review_text = self.text_box(box)
        self.trace_text = self.text_box(trace)
        text = self.text_box(notes)
        text.configure(state="normal")
        text.insert("1.0", COVERAGE)
        text.configure(state="disabled")
        self.update_controls()

    def tree(self, parent, columns, headings, widths, height):
        box = ttk.Frame(parent)
        box.pack(fill="both", expand=True)
        widget = ttk.Treeview(box, columns=columns, show="headings", height=height)
        for col, title, width in zip(columns, headings, widths):
            widget.heading(col, text=title)
            widget.column(col, width=width, minwidth=40, stretch=True)
        bar = ttk.Scrollbar(box, orient="vertical", command=widget.yview)
        widget.configure(yscrollcommand=bar.set)
        widget.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return widget

    def text_box(self, parent):
        widget = tk.Text(parent, wrap="word", font=("Consolas", 10), state="disabled",
                         padx=10, pady=10, relief="flat")
        bar = ttk.Scrollbar(parent, orient="vertical", command=widget.yview)
        widget.configure(yscrollcommand=bar.set)
        widget.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return widget

    def refresh(self):
        self.drivers = discover_drivers()
        values = ["SIMULATOR — no cable required"] + ["%s | %s-bit | %s" %
                  (d["name"], d["bits"] or "?", d["registry"]) for d in self.drivers]
        self.choice["values"] = values
        self.choice.current(0)
        self.selection_changed()

    def selection_changed(self, event=None):
        if self.choice.current() == 0:
            self.banner.set("SIMULATOR SELECTED — fictional data; no vehicle connection")
            self.banner_label.configure(bg="#fff0c2", fg="#664600")
        else:
            self.banner.set("HARDWARE SELECTED — reads plus separately confirmed experimental emissions clear")
            self.banner_label.configure(bg="#dcecf8", fg="#17466a")
        self.update_controls()

    def update_controls(self):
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
        from .active_service import available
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

    def post(self, kind, item):
        self.events.put((kind, item))

    def run(self, name, function):
        if self.busy:
            return
        self.busy = True
        self.stop.clear()
        self.status.set(name + "...")
        self.update_controls()
        def work():
            try:
                result = function()
                self.post("done", (name, result, None))
            except Exception as exc:
                if self.session:
                    self.session.issue(name, str(exc))
                    try:
                        self.session.close()
                    except Exception as close_exc:
                        self.session.issue("Close after failure", str(close_exc))
                self.post("done", (name, None, str(exc)))
        self.executor.submit(work)

    def connect(self):
        index = self.choice.current()
        selected = None if index == 0 else self.drivers[index - 1]
        if selected and selected["issue"]:
            messagebox.showerror("Driver check", selected["issue"])
            return
        if selected and selected["bits"] != struct.calcsize("P") * 8:
            messagebox.showerror("Python / driver architecture mismatch",
                "The selected driver is %s-bit; this Python process is %s-bit.\n\n"
                "Use matching Python. For a 32-bit Mongoose driver on Windows 10/11, "
                "install Python 3.14 (32-bit), then run Launch_Workbench.bat."
                % (selected["bits"], struct.calcsize("P") * 8))
            return
        self.voltage_state = VoltageState()
        self.capture_note.set("")
        self.temperature_sample = None
        self.temperature_signature = None
        self.temperature_when = None
        self.reset_module_table()
        self.history.clear()
        self.custom_pids = ()
        if self.live_group.get() == "Custom selection":
            self.live_group.set("Engine overview")
        self.reading_times.clear()
        self.poll_status.set("Ready: choose adaptive polling or fixed sweep before logging.")
        self.volvo_text.configure(state="normal")
        self.volvo_text.delete("1.0", "end")
        self.volvo_text.configure(state="disabled")
        self.has_supported = False
        self.link.set("Vehicle link: testing adapter and OBD replies...")
        for tree in (self.readings, self.code_tree):
            tree.delete(*tree.get_children())
        self.monitor_label.set("MIL / monitor status: not read")
        self.detail.set("Vehicle identity not yet read | " + self.driver.get())
        self.trace_text.configure(state="normal")
        self.trace_text.delete("1.0", "end")
        self.trace_text.configure(state="disabled")
        self.draw_graph()
        baud = int(self.baud.get())
        def action():
            transport = Simulator() if selected is None else J2534(selected["path"], baud)
            self.session = Session(transport, "SIMULATOR" if selected is None else selected["name"], self.post)
            info = self.session.open()
            supported = self.session.discover()
            return {"adapter": info, "supported": supported}
        self.session = None
        self.saved_recording_count = 0
        self.saved_tcm_recording_count = 0
        self.update_recording_save_status()
        self.run("Connect", action)

    def reset_module_table(self):
        self.module_tree.delete(*self.module_tree.get_children())
        self.module_tree.tag_configure("identified", foreground="#17633b")
        self.module_tree.tag_configure("unknown", foreground="#8a5b20")
        for target, module in MODULES.items():
            self.module_tree.insert("", "end", iid="%02X" % target,
                                    values=("SAS (32)" if target==0x32 else module, "%02X" % target, "Not checked", "", ""))

    def show_module(self, item):
        fields = item.get("fields", {})
        self.module_tree.item(item["target"], values=(item.get("display_module",item["module"]), item["target"],
                              item["status"] + ("; VIDA variant warning" if item.get("variant_evidence") == "historical VIDA lookup warning" else ""), fields.get("F110", ""), fields.get("F191", "")),
                              tags=("identified" if item["status"] == "Identified (4/4)" else "unknown",))

    def scan_modules(self):
        self.reset_module_table()
        self.run("Module scan", lambda: self.session.scan_modules(self.stop))

    def poll_voltage(self):
        now = time.monotonic()
        for key, (value, detail) in self.voltage_widgets.items():
            number, info, color = self.voltage_state.display(key, now, self.connected)
            value.configure(text=number, fg=color)
            detail.configure(text=info)
        if self.connected and not self.busy and not self.closing and not self.voltage_pending and now >= self.next_voltage_at:
            session = self.session
            self.voltage_pending = True
            self.next_voltage_at = now + 2.0
            def work():
                row = session.sample_adapter_voltage()
                self.post("voltage", (session, row, time.monotonic()))
            self.executor.submit(work)

    def prepare_clear(self):
        from .active_service import prepare, SCOPE
        if not self.connected or self.busy or self.closing or self.session.source != "hardware": return
        if not messagebox.askyesno("Experimental emissions clear — NOT vehicle validated",
            SCOPE + "\n\nClears emissions diagnostic evidence and can reset readiness. This cannot clear Volvo-only faults. Do not use to conceal defects. Save full VIDA DTC/counter/freeze-frame evidence first. Close VIDA. Confirm parked in P, parking brake set, ignition II, engine off, stable supported battery, and faults investigated. Continue with read-only preflight?", parent=self.root): return
        vin = simpledialog.askstring("Verify vehicle", "Enter VIN from your vehicle (17 characters):", parent=self.root)
        if not vin: return
        evidence = filedialog.askopenfilename(parent=self.root, title="Select saved pre-service VIDA diagnostic evidence (retain original)")
        if not evidence: return
        audit = filedialog.asksaveasfilename(parent=self.root, title="New private operation audit", defaultextension=".jsonl", initialfile="service-clear-audit.jsonl")
        if not audit: return
        session=self.session
        self.run("Prepare emissions clear", lambda: prepare(session.transport, vin, evidence, audit, True, self.stop))

    def disconnect(self):
        self.run("Disconnect", self.session.close)

    def snapshot(self):
        self.run("Snapshot", lambda: self.session.snapshot(stop=self.stop))

    def start_logging(self):
        group, adaptive = self.live_group.get(), self.adaptive.get()
        try:
            pids = selected_pids(self.custom_pids if group == "Custom selection" else LIVE_GROUPS[group], self.session.supported)
            duration, notes = settings(self.recording_duration, self.recording_notes)
        except ValueError as exc:
            messagebox.showerror("Recording selection", str(exc))
            return
        self.poll_status.set("Adaptive polling starting..." if adaptive else "Fixed sweep: 0.5-second pause between sweeps.")
        def action():
            self.session.trace("INFO", "logging", "Group: %s; mode: %s" %
                               (group, "adaptive" if adaptive else "fixed sweep"))
            return self.session.live(pids, self.stop, adaptive, duration, notes)
        self.run("Live logging", action)

    def recording_setup(self):
        window = tk.Toplevel(self.root)
        window.title("Recording duration and conditions")
        window.transient(self.root); window.grab_set()
        body = ttk.Frame(window, padding=14); body.pack(fill="both", expand=True)
        duration = tk.StringVar(value="Until stopped" if self.recording_duration is None else str(self.recording_duration))
        label = tk.StringVar(value=self.recording_notes.get("label", ""))
        ignition = tk.StringVar(value=self.recording_notes.get("ignition", "Unknown"))
        engine = tk.StringVar(value=self.recording_notes.get("engine", "Unknown"))
        for title, variable, values in (("Duration (seconds)", duration, ("Until stopped", "30", "60", "120", "300", "600")),
                                        ("Ignition at start", ignition, IGNITION_STATES), ("Engine at start", engine, ENGINE_STATES)):
            row = ttk.Frame(body); row.pack(fill="x", pady=4)
            ttk.Label(row, text=title, width=22).pack(side="left")
            ttk.Combobox(row, textvariable=variable, values=values, state="readonly", width=24).pack(side="left")
        ttk.Label(body, text="Recording label (up to 120 characters)").pack(anchor="w", pady=(8, 0))
        ttk.Entry(body, textvariable=label, width=65).pack(fill="x")
        ttk.Label(body, text="Notes (up to 2000 characters; conditions are user-entered)").pack(anchor="w", pady=(8, 0))
        notes = tk.Text(body, width=65, height=6, wrap="word")
        notes.pack(fill="both", expand=True)
        notes.insert("1.0", self.recording_notes.get("notes", ""))
        ttk.Label(body, text="Export JSON after recording to save the notes and data.\nA request already in progress may finish after the timer expires.", wraplength=540).pack(anchor="w", pady=8)
        def apply():
            try:
                seconds = None if duration.get() == "Until stopped" else int(duration.get())
                seconds, info = settings(seconds, {"label": label.get(), "ignition": ignition.get(),
                    "engine": engine.get(), "notes": notes.get("1.0", "end-1c")})
            except ValueError as exc:
                messagebox.showerror("Recording settings", str(exc), parent=window); return
            self.recording_duration, self.recording_notes = seconds, info
            self.recording_summary.set("Duration: %s | ignition %s; engine %s (user-entered) | Export JSON after recording" %
                ("until stopped" if seconds is None else "%d s" % seconds, info["ignition"], info["engine"]))
            window.destroy()
        row = ttk.Frame(body); row.pack(fill="x")
        ttk.Button(row, text="Apply", command=apply).pack(side="left")
        ttk.Button(row, text="Cancel", command=window.destroy).pack(side="left", padx=6)

    def choose_measurements(self):
        if self.busy or not self.connected:
            return
        pids = sorted(set(PIDS) & set().union(*self.session.supported.values()))
        window = tk.Toplevel(self.root)
        window.title("Choose supported engine measurements")
        window.transient(self.root); window.grab_set()
        body = ttk.Frame(window, padding=12); body.pack(fill="both", expand=True)
        ttk.Label(body, text="Click to toggle measurements. Only supported, implemented PIDs are listed.\nThis selection applies to recordings; Read all snapshot still reads all supported measurements.", wraplength=620).pack(anchor="w", pady=6)
        frame = ttk.Frame(body); frame.pack(fill="both", expand=True)
        listing = tk.Listbox(frame, selectmode="multiple", exportselection=False, width=80, height=16)
        bar = ttk.Scrollbar(frame, orient="vertical", command=listing.yview)
        listing.configure(yscrollcommand=bar.set)
        listing.pack(side="left", fill="both", expand=True); bar.pack(side="right", fill="y")
        initial = self.custom_pids if self.live_group.get() == "Custom selection" else LIVE_GROUPS.get(self.live_group.get(), ())
        for index, pid in enumerate(pids):
            listing.insert("end", "%02X  %s [%s]" % (pid, PIDS[pid][0], PIDS[pid][1]))
            if pid in initial:
                listing.selection_set(index)
        def apply():
            chosen = tuple(pids[i] for i in listing.curselection())
            if not chosen:
                messagebox.showerror("Select measurements", "Choose at least one measurement.", parent=window); return
            self.custom_pids = chosen
            self.live_group.set("Custom selection")
            window.destroy()
        row = ttk.Frame(body); row.pack(fill="x", pady=8)
        ttk.Button(row, text="Select all", command=lambda: listing.selection_set(0, "end")).pack(side="left")
        ttk.Button(row, text="Clear selection", command=lambda: listing.selection_clear(0, "end")).pack(side="left", padx=5)
        ttk.Button(row, text="Use selection", command=apply).pack(side="left", padx=5)
        ttk.Button(row, text="Cancel", command=window.destroy).pack(side="left")

    def select_volvo_target(self, event=None):
        operations = operations_for(TARGETS[self.volvo_target.get()])
        self.operation_choice.configure(values=operations)
        if self.volvo_operation.get() not in operations:
            self.volvo_operation.set("Identification")

    def diagnostic_check(self):
        self.run("Read-only check", lambda: self.session.diagnostic_check(self.stop))

    def read_volvo(self):
        target, operation = TARGETS[self.volvo_target.get()], self.volvo_operation.get()
        note = self.capture_note.get()
        if len(note) > 240:
            messagebox.showerror("Capture note", "Keep the note to 240 characters or fewer.")
            return
        self.run("Volvo read", lambda: self.session.read_volvo_uds(target, operation, self.stop, note))

    def read_temperature(self):
        note = self.capture_note.get()
        if len(note) > 240:
            messagebox.showerror("Capture note", "Keep the note to 240 characters or fewer.")
            return
        def action():
            self.session.read_volvo_uds(0x18, "Identification", self.stop)
            return self.session.read_volvo_uds(0x18, "TCM oil candidate (raw)", self.stop, note)
        self.run("Volvo read", action)

    def update_temperature(self):
        if not self.session:
            return
        report = dict(source=self.session.source, volvo_diagnostics=list(self.session.volvo_results),
                      tcm_identity=getattr(self.session, 'tcm_identity', None),
                      diagnostic_checks=list(self.session.diagnostic_checks), module_scans=list(self.session.module_scans),
                      tcm_recordings=list(self.session.tcm_recordings))
        sample = latest_temperature(report)
        from .tcm_recording import captures
        ops = captures(report)
        signature = ops[-1].get("operation_sequence") if ops else None
        if signature != self.temperature_signature:
            self.temperature_when = time.monotonic()
            self.temperature_signature = signature
        self.temperature_sample = sample
        self.display_temperature()

    def display_temperature(self):
        sample = self.temperature_sample
        if sample is None:
            self.temperature_value.set("TCM oil temperature: not read")
            self.temperature_detail.set("Read temperature checks TCM identity, then reads D904 once.")
            return
        prefix = "SIMULATED / FICTIONAL — " if sample.get("source") == "simulation" else ""
        value = sample.get("celsius")
        self.temperature_value.set(prefix + ("TCM oil: %d °C / %.1f °F" %
            (value, sample['fahrenheit']) if value is not None else "TCM oil temperature: unknown"))
        age = None if self.temperature_when is None else time.monotonic() - self.temperature_when
        state = "Disconnected / historical" if not self.connected else ("Stale" if age is not None and age > 5 else "Last sample")
        self.temperature_detail.set("%s%s | %s | raw %s | %s" %
            (state, "" if age is None else " %.1f s ago" % age, sample['status'],
             sample.get('raw_data_hex') or '--', sample.get('time_utc', 'not read')))

    def tcm_record_setup(self):
        if self.busy or not self.connected:
            return
        window = tk.Toplevel(self.root); window.title("Timed raw TCM recording")
        window.transient(self.root); window.grab_set()
        body = ttk.Frame(window, padding=12); body.pack(fill="both", expand=True)
        operation = tk.StringVar(value="TCM oil candidate (raw)")
        duration = tk.StringVar(value="60")
        pause = tk.StringVar(value="2")
        note = tk.StringVar(value=self.capture_note.get())
        for title, variable, options in (("Read set", operation, tuple(RAW_OPERATIONS)),
                ("Duration (seconds)", duration, ("30", "60", "120", "300")),
                ("Pause after scan (seconds)", pause, ("2", "5", "10"))):
            row = ttk.Frame(body); row.pack(fill="x", pady=4)
            ttk.Label(row, text=title, width=27).pack(side="left")
            ttk.Combobox(row, textvariable=variable, values=options, state="readonly", width=33).pack(side="left")
        ttk.Label(body, text="Note: ignition/engine state, prior VIDA value and time (240 characters)").pack(anchor="w", pady=(8, 2))
        ttk.Entry(body, textvariable=note, width=65).pack(fill="x")
        ttk.Label(body, text="D904 temperature shown in °C/°F when TCM identity matches. Export JSON after the run.\nStop ends early. Adapter voltage pauses during recording.\nA scan's read time adds to the chosen pause; there are no catch-up bursts.", wraplength=590).pack(anchor="w", pady=8)
        def start():
            try:
                values = tcm_settings(operation.get(), float(duration.get()), float(pause.get()), note.get())
            except ValueError as exc:
                messagebox.showerror("TCM recording settings", str(exc), parent=window); return
            window.destroy()
            self.run("TCM recording", lambda: self.session.record_tcm(*values, self.stop))
        row = ttk.Frame(body); row.pack(fill="x")
        ttk.Button(row, text="Start recording", command=start).pack(side="left")
        ttk.Button(row, text="Cancel", command=window.destroy).pack(side="left", padx=6)

    def scan_codes(self):
        self.code_tree.delete(*self.code_tree.get_children())
        self.monitor_label.set("Reading MIL / monitor status...")
        self.run("Read codes", self.session.scan_codes)

    def read_vin(self):
        self.run("Read VIN", self.session.read_vin)

    def export_json(self):
        self.export("json", self.session.export_json)

    def export_csv(self):
        self.export("csv", self.session.export_csv)

    def show_review(self, content, origin, paths=()):
        self.review_content, self.review_paths = content, paths
        self.review_origin.set(origin)
        self.review_text.configure(state="normal")
        self.review_text.delete("1.0", "end")
        self.review_text.insert("1.0", content)
        self.review_text.configure(state="disabled")
        self.update_controls()

    def edit_cem_conditions(self):
        if self.busy: return
        from .capture_conditions import FIELDS, normalize
        dialog = tk.Toplevel(self.root)
        dialog.title("Reported capture conditions")
        variables = {}
        ttk.Label(dialog, text="Applies to future CEM/body reads in this app run. Update when conditions change.").grid(row=0, columnspan=2, padx=10, pady=8)
        for i,(key,options) in enumerate(FIELDS.items(),1):
            ttk.Label(dialog, text=key.replace('_',' ').title()).grid(row=i,column=0,sticky="w",padx=10)
            var=tk.StringVar(value=self.cem_conditions.get(key,'unknown')); variables[key]=var
            ttk.Combobox(dialog,textvariable=var,values=options,state="readonly").grid(row=i,column=1,padx=10,pady=3)
        def save():
            self.cem_conditions=normalize({k:v.get() for k,v in variables.items()})
            self.cem_conditions_label.set("Reported: "+", ".join(k.replace('_',' ')+"="+v for k,v in self.cem_conditions.items()))
            dialog.destroy()
        ttk.Button(dialog,text="Use for next reads",command=save).grid(row=7,column=0,pady=10)
        ttk.Button(dialog,text="Cancel",command=dialog.destroy).grid(row=7,column=1,pady=10)
        dialog.transient(self.root); dialog.grab_set()

    def debug_evidence_open(self):
        if self.busy: return
        paths=filedialog.askopenfilenames(title="Select Mongoose debug logs (up to 12)",filetypes=[("Debug text","*.txt"),("All files","*.*")])
        if not paths:return
        from .debug_evidence import load_many, render
        try:self.show_cem(render(load_many(paths)))
        except (OSError,ValueError,TypeError) as exc:messagebox.showerror("Cannot inspect debug logs",str(exc))

    def read_body_fault(self):
        target = self.body_target.get()[-3:-1]
        note = self.cem_note.get()[:240]
        conditions = dict(self.cem_conditions)
        self.run("CEM check", lambda: self.session.check_cem(self.stop, "AE1B", note, target, conditions))

    def read_cem(self, request):
        note = self.cem_note.get()[:240]
        conditions = dict(self.cem_conditions)
        self.run("CEM check", lambda: self.session.check_cem(self.stop, request, note, conditions=conditions))

    def show_cem(self, content):
        self.cem_text.configure(state="normal")
        self.cem_text.delete("1.0", "end")
        self.cem_text.insert("1.0", content)
        self.cem_text.configure(state="disabled")
        self.notebook.select(self.cem_tab)

    def key_evidence_open(self):
        if self.busy: return
        path = filedialog.askopenfilename(title="Key evidence from saved JSON", filetypes=[("Workbench JSON", "*.json")])
        if not path: return
        from .body_review import key_evidence
        try: self.show_cem(key_evidence(load_report(path)))
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            messagebox.showerror("Cannot review key evidence", str(exc))

    def cem_review_current(self):
        if self.session is not None:
            from .body_review import render
            self.show_cem(render(self.session.report()))

    def cem_review_open(self):
        if self.busy: return
        path = filedialog.askopenfilename(title="Review saved CEM checks", filetypes=[("Workbench JSON", "*.json")])
        if not path: return
        from .body_review import render
        try: self.show_cem(render(load_report(path), path))
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            messagebox.showerror("Cannot review CEM checks", str(exc))

    def cem_compare_open(self):
        if self.busy: return
        # Two explicit dialogs establish direction regardless of file picker ordering.
        a = filedialog.askopenfilename(title="Select BASELINE CEM JSON", filetypes=[("Workbench JSON", "*.json")])
        if not a: return
        b = filedialog.askopenfilename(title="Select FOLLOW-UP CEM JSON", filetypes=[("Workbench JSON", "*.json")])
        if not b: return
        from .body_review import compare
        try: self.show_cem(compare(load_report(a), load_report(b), a, b))
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            messagebox.showerror("Cannot compare CEM checks", str(exc))

    def body_log_open(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Inspect saved body-module traffic", filetypes=[("VIDA logs", "*.log *.log0"), ("All files", "*.*")])
        if not path:
            return
        from .body import render
        try:
            content = render(load_log(path), path)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot inspect body log", str(exc)); return
        self.show_review(content, "OFFLINE BODY COMMUNICATION - " + path, (path,))

    def fault_current(self):
        if self.busy or self.session is None:
            return
        from .fault_review import render
        self.show_review(render(self.session.report()), "CURRENT FAULT SUMMARY - frozen; refresh to update.")

    def fault_open(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Open saved fault report", filetypes=[("Workbench JSON", "*.json")])
        if not path:
            return
        from .fault_review import render
        try:
            content = render(load_report(path))
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot summarize faults", str(exc)); return
        self.show_review(content, "SAVED FAULT SUMMARY - " + path, (path,))

    def review_current(self):
        if self.busy or self.session is None:
            return
        self.show_review(render_review(self.session.report()),
                         "CURRENT SESSION - frozen review; click Review current session again to refresh.")

    def review_open(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Open saved Workbench report", filetypes=[("Workbench JSON", "*.json")])
        if path:
            try:
                content = render_review(load_report(path))
            except (OSError, ValueError, RecursionError) as exc:
                messagebox.showerror("Cannot review report", str(exc))
                return
            self.show_review(content, "SAVED RECORDING - " + path, (path,))

    def compare_open(self):
        if self.busy:
            return
        a = filedialog.askopenfilename(title="Choose BASELINE A (Workbench JSON)",
                                       filetypes=[("Workbench JSON", "*.json")])
        if not a:
            return
        b = filedialog.askopenfilename(title="Choose FOLLOW-UP B (Workbench JSON)",
                                       filetypes=[("Workbench JSON", "*.json")])
        if not b:
            return
        try:
            content = render_comparison(load_report(a), load_report(b), a, b)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot compare recordings", str(exc))
            return
        self.show_review(content, "SAVED COMPARISON - A: " + a + " | B: " + b, (a, b))

    def review_save(self):
        if not self.review_content or self.busy:
            return
        path = filedialog.asksaveasfilename(title="Save review or comparison", defaultextension=".txt",
                    initialfile="XC90-review-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".txt",
                    filetypes=[("Text review", "*.txt")])
        if path:
            try:
                save_text(path, self.review_content, self.review_paths)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Review export failed", str(exc))
                return
            self.status.set("Saved offline review: " + path)

    def tcm_run_review_open(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Review saved TCM recording", filetypes=[("Workbench JSON", "*.json")])
        if not path:
            return
        from .tcm_review import render
        try:
            content = render(load_report(path))
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot review TCM recording", str(exc)); return
        self.show_review(content, "SAVED TCM RECORDING REVIEW - " + path, (path,))

    def tcm_csv_export(self):
        if self.busy:
            return
        source = filedialog.askopenfilename(title="Choose saved JSON for TCM CSV export", filetypes=[("Workbench JSON", "*.json")])
        if not source:
            return
        from .tcm_review import export_csv
        from .tcm_recording import captures
        try:
            report = load_report(source)
            if not captures(report):
                messagebox.showinfo("No TCM captures", "This JSON contains no retained raw TCM captures."); return
            path = filedialog.asksaveasfilename(title="Save separate TCM CSV", defaultextension=".csv",
                initialfile="XC90-TCM-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".csv",
                filetypes=[("TCM CSV", "*.csv")])
            if path:
                export_csv(report, path, (source,))
                self.status.set("Saved TCM CSV: " + path + ". Keep the original JSON for full evidence.")
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("TCM CSV export failed", str(exc))

    def tcm_compare_open(self):
        if self.busy:
            return
        paths = []
        for label in ("BASELINE A", "FOLLOW-UP B"):
            path = filedialog.askopenfilename(title="TCM comparison: choose " + label,
                                             filetypes=[("Workbench JSON", "*.json")])
            if not path:
                return
            paths.append(path)
        try:
            content = render_tcm_comparison(load_report(paths[0]), load_report(paths[1]), *paths)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot compare TCM captures", str(exc)); return
        self.show_review(content, "TCM RAW COMPARISON - historical captures", tuple(paths))

    def tcm_parameters_open(self):
        if self.busy:
            return
        paths = filedialog.askopenfilenames(title="Choose up to 8 VIDA logs or Workbench JSON reports",
                    filetypes=[("All supported files", "*.log *.json *.txt"), ("VIDA log", "*.log"), ("Workbench JSON", "*.json"), ("Text log", "*.txt")])
        if not paths:
            return
        try:
            content = load_parameter_summary(paths)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot summarize TCM parameters", str(exc))
            return
        self.show_review(content, "TCM PARAMETER SUMMARY - raw historical evidence", tuple(paths))

    def tcm_evidence_open(self):
        if self.busy:
            return
        paths = filedialog.askopenfilenames(title="Choose VIDA.log and/or vehicle logs (up to 8)",
                                            filetypes=[("VIDA logs", "*.log"), ("Text", "*.txt")])
        if not paths:
            return
        report = filedialog.askopenfilename(title="Optional Workbench JSON - Cancel for logs only",
                                            filetypes=[("Workbench JSON", "*.json")])
        try:
            content = load_evidence(paths, report or None)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot compare TCM evidence", str(exc))
            return
        protected = tuple(paths) + ((report,) if report else ())
        self.show_review(content, "SAVED TCM EVIDENCE - historical files", protected)

    def research_open(self, bundled=False, cold=False):
        if self.busy or self.connected:
            return
        import zipfile
        from pathlib import Path
        from .research import load, baseline, render
        path = str(Path(__file__).with_name('nov27_cold_evidence.json' if cold else 'nov27_evidence.json')) if bundled else filedialog.askopenfilename(
            title="Import saved VIDA evidence (offline)", filetypes=[("VIDA logs / collector ZIP", "*.log *.zip *.txt"), ("All files", "*.*")])
        if not path: return
        try:
            data = baseline(cold) if bundled else load(path)
            if not bundled and len(data.get('available_sessions',[])) > 1:
                from tkinter import simpledialog
                choice=simpledialog.askstring('Choose VIDA session', 'Exact timestamp (default latest):\n'+'\n'.join(data['available_sessions']), initialvalue=data['session_start'])
                if choice is None: return
                if choice != data['session_start']: data=load(path,choice.strip())
            content = render(data)
        except (OSError, ValueError, KeyError, TypeError, RecursionError, zipfile.BadZipFile) as exc:
            messagebox.showerror("Cannot import evidence", str(exc)); return
        self.show_review(content, "OFFLINE EVIDENCE - " + path, (path,))
        if messagebox.askyesno("Save research evidence?", "Add this immutable snapshot to the local Knowledge DB? Raw diagnostic evidence stays on this computer."):
            import sqlite3
            from .knowledge import save, default_path
            try:
                added,_=save(default_path(),data)
                self.status.set("Knowledge DB: " + ("saved" if added else "already present"))
            except (OSError, ValueError, sqlite3.Error) as exc:
                messagebox.showerror("Knowledge DB error",str(exc))

    def vida_db_search(self):
        if self.busy or self.connected: return
        import sqlite3
        from tkinter import simpledialog
        from .knowledge import default_path
        from .vida_db import search
        q=simpledialog.askstring("Search VIDA SQL metadata","Module name, diagnostic part number, variant ID, measurement or identifier:")
        if not q: return
        try: content=search(default_path(),q)
        except (OSError,ValueError,sqlite3.Error) as exc:
            messagebox.showerror("SQL search error",str(exc)); return
        self.show_review(content,"OFFLINE VIDA SQL SEARCH",(str(default_path()),))

    def vida_db_open(self, history=False):
        if self.busy or self.connected: return
        import sqlite3, zipfile, csv
        from .knowledge import default_path
        from .vida_db import ingest, library
        db=default_path()
        path=None if history else filedialog.askopenfilename(title="Import VIDA SQL research ZIP",filetypes=[("Research ZIP","*.zip")])
        if not history and not path: return
        if not history and not messagebox.askyesno("Import SQL research?", "Save this research bundle to the local Knowledge DB? Fault history may include other vehicles. No live requests are enabled."): return
        try:
            content=library(db) if history else ingest(path,db)[1]
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, zipfile.BadZipFile, csv.Error, UnicodeError) as exc:
            messagebox.showerror("VIDA SQL research error",str(exc)); return
        self.show_review(content,"OFFLINE VIDA SQL RESEARCH",tuple(str(x) for x in (path,db) if x))

    def definition_audit(self):
        if self.busy or self.connected: return
        from .definition_engine import audit
        from .knowledge import default_path
        import sqlite3
        try: content=audit(default_path())
        except (OSError,ValueError,sqlite3.Error) as exc:
            messagebox.showerror("Definition audit",str(exc)); return
        self.show_review(content,"OFFLINE PROVISIONAL DEFINITION AUDIT",(str(default_path()),))

    def events_open(self):
        if self.busy or self.connected: return
        from .event_ui import open_events
        from .knowledge import default_path
        open_events(self.root,default_path())

    def restore_theme(self):
        from .integrated import preference, apply_theme
        from .knowledge import default_path
        try: apply_theme(self.root,preference(default_path()))
        except (OSError,ValueError,sqlite3.Error): pass

    def toggle_theme(self):
        from .integrated import preference, apply_theme
        from .knowledge import default_path
        try:
            path=default_path();theme='Dark' if preference(path)=='Light' else 'Light';preference(path,theme);apply_theme(self.root,theme)
        except (OSError,ValueError,sqlite3.Error) as exc:messagebox.showerror('Theme',str(exc))

    def hub_open(self):
        if self.busy or self.connected or self.closing:return
        from .integrated import open_hub
        from .knowledge import default_path
        open_hub(self,default_path())

    def reliability_open(self):
        if self.busy or self.connected: return
        from .reliability_ui import open_reliability
        from .knowledge import default_path
        open_reliability(self.root,default_path())

    def maintenance_open(self):
        if self.busy or self.connected: return
        from .maintenance_ui import open_center
        from .knowledge import default_path
        open_center(self.root,default_path())

    def service_library_open(self):
        if self.busy or self.connected: return
        from .service_library import open_library
        from .knowledge import default_path
        open_library(self.root,default_path())

    def service_open(self):
        if self.busy or self.connected: return
        from .service_catalog import open_catalog
        from .knowledge import default_path
        open_catalog(self.root,default_path())

    def network_open(self):
        if self.busy or self.connected: return
        from .network_explorer import open_network
        from .knowledge import default_path
        open_network(self.root,default_path())

    def investigation_open(self):
        if self.busy or self.connected: return
        from .investigation import open_investigation
        from .knowledge import default_path
        open_investigation(self.root,default_path())

    def simulation_open(self):
        if self.busy or self.connected: return
        from .simulation_ui import open_simulator
        open_simulator(self.root)

    def workspace_open(self):
        if self.busy or self.connected: return
        from .workspace_ui import open_workspace
        from .knowledge import default_path
        open_workspace(self.root,default_path())

    def replay_open(self):
        if self.busy or self.connected: return
        from .definition_engine import replay,PROFILES
        import tkinter as tk
        window=tk.Toplevel(self.root); window.title("OFFLINE recorded measurements")
        profile=tk.StringVar(value=PROFILES[0]); select=ttk.Combobox(window,textvariable=profile,values=PROFILES,state="readonly")
        select.pack(fill="x",padx=8,pady=5)
        info=tk.StringVar(); ttk.Label(window,textvariable=info,wraplength=550).pack(padx=8,pady=10)
        position=[0]; data=[replay(profile.get())]; playing=[False]; timer=[None]
        def show():
            r=data[0]['samples'][position[0]]
            info.set("RECORDED — NOT LIVE | %d/%d\n%s\n%s: %s %s"%(position[0]+1,len(data[0]['samples']),r['time_utc'],r.get('name',r.get('measurement')),r['value'],r['unit']))
        def stop():
            playing[0]=False
            if timer[0] is not None: window.after_cancel(timer[0]); timer[0]=None
        def step():
            position[0]=min(position[0]+1,len(data[0]['samples'])-1);show()
        def tick():
            timer[0]=None
            if not playing[0]: return
            if position[0]>=len(data[0]['samples'])-1: stop();return
            step();timer[0]=window.after(250,tick)
        def play():
            if not playing[0]: playing[0]=True;tick()
        def reset(event=None):
            stop();data[0]=replay(profile.get());position[0]=0;show()
        select.bind("<<ComboboxSelected>>",reset)
        row=ttk.Frame(window);row.pack(padx=8,pady=8)
        for label,cmd in (("Play (4 samples/s)",play),("Pause",stop),("Next",step),("Restart",reset)):
            ttk.Button(row,text=label,command=cmd).pack(side="left",padx=3)
        def close(): stop();window.destroy()
        window.protocol("WM_DELETE_WINDOW",close);show()

    def research_library(self):
        if self.busy or self.connected: return
        import sqlite3
        from .knowledge import library, default_path
        path=default_path()
        try: content=library(path)
        except (OSError, ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Knowledge DB error",str(exc)); return
        self.show_review(content,"LOCAL KNOWLEDGE DB - "+str(path),(str(path),))

    def fault_coverage_open(self, dashboard=False):
        if self.busy or self.connected: return
        import json, zipfile
        from tkinter import simpledialog
        from .fault_coverage import review, read_report
        from .catalog_intelligence import review as catalog_review, render_dashboard
        path = filedialog.askopenfilename(title="Select VIDA vehicle log or Collector ZIP", filetypes=[("VIDA evidence", "*.log *.zip"), ("All files", "*.*")])
        if not path: return
        session = simpledialog.askinteger("Session", "Session number (1-based)", initialvalue=1, minvalue=1, parent=self.root)
        if session is None: return
        readout = simpledialog.askinteger("Readout", "Complete-readout number (1-based)", initialvalue=1, minvalue=1, parent=self.root)
        if readout is None: return
        catalog = filedialog.askopenfilename(title="Optional validated VIDA SQL research ZIP (Cancel to skip)", filetypes=[("ZIP", "*.zip")])
        if dashboard and not catalog: return
        wb = filedialog.askopenfilename(title="Optional Workbench JSON (Cancel to skip)", filetypes=[("JSON", "*.json")])
        try:
            report = read_report(wb) if wb else None
            if catalog:
                sql_readout = simpledialog.askinteger("Historical SQL readout (optional)", "Enter explicit SQL readout ID (not the log index). Cancel skips historical association.", minvalue=1, parent=self.root)
                data = catalog_review(path, catalog, session, readout, report, sql_readout)
            else:
                data = review(path, None, session, readout, report)
            content = render_dashboard(data["catalog_intelligence"]["transmission_dashboard"]) if dashboard else json.dumps(data, indent=2, allow_nan=False)
            if dashboard:
                from .transmission_timeline import render_timeline
                research=data['catalog_intelligence']
                content+=render_timeline(research['recorded_timeline'],research['vida_transmission_inventory'])
            self.show_review(content, "OFFLINE TCM DASHBOARD" if dashboard else "OFFLINE VOLVO FAULT / CATALOG INTELLIGENCE", tuple(x for x in (path,catalog,wb) if x))
            if dashboard and research['recorded_timeline']['runs']:
                from .timeline_ui import open_timeline
                open_timeline(self.root,research['recorded_timeline'])
        except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError,zipfile.BadZipFile) as exc:
            messagebox.showerror("Fault coverage review failed", type(exc).__name__)

    def vida_log_open(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(title="Inspect saved VIDA log", filetypes=[("VIDA text log", "*.log"), ("Text", "*.txt")])
        if not path:
            return
        try:
            content = render_log_review(load_log(path), path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot inspect VIDA log", str(exc))
            return
        self.show_review(content, "SAVED VIDA LOG - " + path, (path,))

    def export(self, extension, writer):
        prefix = "SIMULATED" if self.session.source == "simulation" else "XC90"
        name = prefix + "-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "." + extension
        path = filedialog.asksaveasfilename(defaultextension="." + extension, initialfile=name,
                                           filetypes=[(extension.upper(), "*." + extension)])
        if path:
            try:
                writer(path)
                if extension == "json":
                    self.saved_recording_count = self.session.recording_count
                    self.saved_tcm_recording_count = getattr(self.session, "tcm_recording_count", 0)
                    self.update_recording_save_status()
                self.status.set("Saved " + path)
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc))

    def add_trace(self, line):
        self.trace_text.configure(state="normal")
        self.trace_text.insert("end", line + "\n")
        if int(self.trace_text.index("end-1c").split(".")[0]) > 1500:
            self.trace_text.delete("1.0", "101.0")
        self.trace_text.see("end")
        self.trace_text.configure(state="disabled")

    def pump(self):
        for _ in range(300):
            try:
                kind, item = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "trace":
                self.add_trace("{time_utc}  {direction:7} {address}  {payload}".format(**item))
            elif kind == "issue":
                self.add_trace("{time_utc}  NOTICE  {operation}: {detail}".format(**item))
            elif kind == "progress":
                self.status.set(item)
            elif kind == "voltage":
                session, row, when = item
                self.voltage_pending = False
                if session is self.session:
                    self.voltage_state.update("adapter", row["value"], row["source"], when, "Adapter supply")
            elif kind == "tcm_capture":
                self.update_temperature()
                self.volvo_text.configure(state="normal")
                self.volvo_text.delete("1.0", "end")
                self.volvo_text.insert("end", "LATEST TCM SCAN - earlier scans retained in JSON\n" + format_result(item))
                self.volvo_text.configure(state="disabled")
            elif kind == "module":
                self.show_module(item)
            elif kind == "reading":
                if item["pid"] == "42":
                    self.voltage_state.update("ecu", item["value"], item["source"], time.monotonic(),
                                              "ECU " + item["address"] + " PID 42")
                ident = item["address"] + "/" + item["pid"]
                value = item["value"]
                values = (item["address"], item["pid"], item["name"],
                          "No response" if value is None else "%.2f" % value,
                          item["unit"], item["time_utc"][11:23],
                          "—" if value is None else "0.0 s", "No response" if value is None else "Sampled")
                self.reading_times[ident] = (time.monotonic(), int(item["pid"], 16), value is not None)
                if self.readings.exists(ident):
                    self.readings.item(ident, values=values)
                else:
                    self.readings.insert("", "end", iid=ident, values=values)
                self.history[ident].append((item["time_utc"], value))
                if not self.readings.selection():
                    self.readings.selection_set(ident)
                self.draw_graph()
            elif kind == "done":
                self.finish(*item)
        for ident, (when, pid, valid) in self.reading_times.items():
            if valid and self.readings.exists(ident):
                age = time.monotonic() - when
                self.readings.set(ident, "age", "%.1f s" % age)
                self.readings.set(ident, "state", "Stale" if age > max(2.0, interval(pid) * 3) else "Recent")
        if self.session and self.session.poller:
            stats = self.session.poller.report()
            rate = stats["attempts"] / max(stats["elapsed_s"], 0.001)
            missing = sum(s["consecutive_misses"] > 0 for s in stats["parameters"].values())
            self.poll_status.set("Adaptive: %d requests | %.1f requests/s since start | %d parameter(s) awaiting recovery" %
                                 (stats["attempts"], rate, missing))
        if self.session and self.session.active_recording:
            record = self.session.active_recording
            elapsed = self.session.clock() - self.session.monotonic_started - record["started_elapsed_s"]
            duration = record["requested_duration_s"]
            self.poll_status.set("Recording #%d: %.1f s elapsed%s | %s" %
                (record["id"], elapsed, "" if duration is None else "; %.1f s remaining" % max(0, duration-elapsed), record["mode"]))
        if self.session and self.session.active_tcm_recording:
            record = self.session.active_tcm_recording
            self.status.set("TCM recording #%d: %d scan(s), %d valid raw replies, %d unknown. Stop ends early." %
                            (record["id"], len(record["captures"]), record["valid_raw_count"], record["unknown_count"]))
        self.display_temperature()
        self.poll_voltage()
        if self.closing and not self.busy:
            if self.connected:
                self.run("Disconnect", self.session.close)
            else:
                self.executor.shutdown(wait=False)
                self.root.destroy()
                return
        self.root.after(100, self.pump)

    def update_recording_save_status(self):
        count = self.session.recording_count if self.session else 0
        pending = max(0, count - self.saved_recording_count)
        if not count:
            text = "No timed/live recordings yet. Snapshots use Read all snapshot; recordings use Start recording."
        elif pending:
            text = "%d recording(s) not yet exported to JSON. Export JSON before closing or reconnecting; CSV omits notes." % pending
        else:
            text = "JSON export completed through recording #%d (retention limits apply). Later snapshots/checks need a new export." % count
        tcm_count = getattr(self.session, "tcm_recording_count", 0) if self.session else 0
        if tcm_count:
            tcm_pending = max(0, tcm_count - getattr(self, "saved_tcm_recording_count", 0))
            text += (" | TCM: %d run(s) not yet exported to JSON." % tcm_pending if tcm_pending else
                     " | TCM runs exported through #%d." % tcm_count)
        self.recording_save_status.set(text)

    def finish(self, name, result, error):
        self.busy = False
        self.update_recording_save_status()
        if error:
            if name == "CEM check":
                self.cem_review_current()
                self.cem_summary.set("CEM check failed; see retained evidence below and export JSON.")
            self.connected = False
            self.has_supported = False
            self.link.set("Vehicle link: adapter closed after an error")
            self.status.set("Operation failed; adapter closed. Export the report for troubleshooting.")
            if not self.closing:
                messagebox.showerror(name + " failed", error)
        elif name == "Prepare emissions clear":
            from .active_service import execute, CONFIRM, SCOPE, append
            self.status.set("Preflight saved; no clear sent.")
            if not self.closing and not self.stop.is_set():
                b=result.before
                text=(SCOPE+"\n\nStored: "+str(b['stored'])+"\nPending: "+str(b['pending'])+"\nReadiness: "+str(b['monitor'])+"\nAdapter / ECM voltage: "+str(b['adapter_v'])+" / "+str(b['ecm_v'])+" V\n\nThis may erase diagnostic data and reset readiness. No permanent-code or all-responder verification. Confirm conditions remain safe. Type CLEAR EMISSIONS to attempt exactly once.")
                answer=simpledialog.askstring("Final confirmation — experimental",text,parent=self.root)
                if answer==CONFIRM and not self.closing and self.connected and self.session.transport is result.transport:
                    session=self.session
                    self.run("Experimental emissions clear",lambda:execute(result,session.transport,answer,self.stop))
                    return
            try: append(result.log,'cancelled',{'note':'No clear sent'})
            except OSError: pass
        elif name == "Experimental emissions clear":
            self.code_tree.delete(*self.code_tree.get_children())
            self.session.codes={};self.session.monitors={}
            self.monitor_label.set("Previous generic scan invalidated. Read engine codes again.")
            self.status.set(result['status']+" | Preserve audit. If uncertain, close adapter and obtain independent review.")
            messagebox.showinfo("Experimental service result",result['status']+"\n\n"+result['scope']+"\n\nPrivate audit: "+result['audit'],parent=self.root)
        elif name == "Connect":
            self.connected = True
            info = result["adapter"]
            voltage = info.get("voltage")
            self.voltage_state.update("adapter", voltage, self.session.source, time.monotonic(), "Adapter supply")
            volts = "not available" if voltage is None else "%.2f V" % voltage
            count = len(result["supported"])
            self.has_supported = any(int(pid, 16) in PIDS for pids in result["supported"].values() for pid in pids)
            prefix = "SIMULATION: " if self.session.source == "simulation" else ""
            self.link.set("SIMULATION ONLY — no vehicle connection" if prefix else
                          ("Vehicle link: OBD replies verified at discovery (%d responder(s))" % count if count else
                           "Vehicle link: adapter open; ECU replies NOT verified"))
            self.status.set(prefix + ("OBD response received from %d responder(s)." % count if count else
                "Adapter opened, but no usable OBD response. See trace; vehicle connection not verified."))
            self.detail.set("API: %s | Driver: %s | Adapter supply: %s | Vehicle VIN not read" %
                            (info.get("api"), info.get("driver"), volts))
        elif name == "Disconnect":
            self.connected = False
            self.has_supported = False
            self.link.set("Vehicle link: disconnected")
            self.status.set("Disconnected. Session remains available for export." +
                            (" Driver reported cleanup warnings; see trace." if result else ""))
        elif name == "Read codes":
            for row in result["codes"].values():
                displayed = row["codes"] or ["None reported" if row["status"] == "response received" else "Unknown"]
                for code in displayed:
                    self.code_tree.insert("", "end", values=(row["address"], row["kind"], code, row["status"]))
            texts = ["%s: MIL %s; ECU reports %d stored emissions code(s)" %
                     (a, "ON" if r["mil_on"] else "OFF", r["reported_dtc_count"])
                     for a, r in result["monitors"].items()]
            self.monitor_label.set("\n".join(texts) or "MIL / monitor status unavailable")
            self.status.set("Engine-code requests complete. Review per-responder results and trace for gaps."
                            if result["codes"] else "No usable engine-code response. Fault status is unknown.")
        elif name == "TCM recording":
            self.status.set("TCM recording #%d: %s; %.1f s, %d valid raw replies, %d unknown. Export JSON." %
                (result["id"], result["status"], result["actual_duration_s"], result["valid_raw_count"], result["unknown_count"]))
            self.link.set("Take an engine snapshot to verify OBD replies after the TCM recording.")
        elif name == "Module scan":
            for item in result["modules"]:
                self.show_module(item)
            self.status.set(result["status"] + ". Export JSON for full identities and scan history.")
        elif name == "Read-only check":
            lines = ["READ-ONLY CHECK [%s] — %s" % (result["source"], result["status"])]
            for step in result["steps"]:
                if step["kind"] == "volvo" and "result" in step:
                    lines.append(format_result(step["result"]))
                else:
                    label = step.get("label", step.get("module", "") + " " + step.get("operation", ""))
                    lines.append(label + ": " + step["status"])
            self.volvo_text.configure(state="normal")
            self.volvo_text.insert("end", "\n\n".join(lines) + "\n\n")
            self.volvo_text.see("end")
            self.volvo_text.configure(state="disabled")
            self.status.set(result["status"] + ". Export JSON for the complete report.")
            self.link.set(("SIMULATION: " if result["source"] == "simulation" else "") +
                          ("Engine replies verified after module reads" if result["obd_after_verified"]
                           else "Engine replies after module reads not verified"))
        elif name == "CEM check":
            self.cem_review_current()
            self.cem_summary.set("CEM / Body: " + result.get("fault_result", {}).get("state", result["status"]) + " | Engine recovery: " +
                ("verified" if result["obd_after_verified"] else "NOT verified") + ". Export JSON.")
            self.status.set(self.cem_summary.get())
            self.link.set("Engine replies after CEM / Body check: " +
                ("verified" if result["obd_after_verified"] else "NOT verified"))
        elif name == "Volvo read":
            self.volvo_text.configure(state="normal")
            self.volvo_text.insert("end", format_result(result) + "\n\n")
            self.volvo_text.see("end")
            self.volvo_text.configure(state="disabled")
            self.status.set("Volvo: " + result["status"] + ". Export JSON; then verify with an engine snapshot.")
            self.link.set("ISO15765 channel open; take an engine snapshot to verify continued OBD replies.")
        elif name == "Read VIN":
            self.detail.set("VIN: " + ("; ".join(a + " " + vin for a, vin in result.items()) or "unavailable"))
            self.status.set("VIN response received; profile remains user-selected." if result else
                            "No usable VIN response. Export JSON for troubleshooting.")
        elif name == "Live logging":
            self.status.set("Recording #%s: %s; %.2f s; %d samples. Export JSON to save data and notes." %
                (result["id"], result["status"], result["actual_duration_s"], result["sample_count"]))
        else:
            self.status.set(name + (" stopped." if self.stop.is_set() else " complete.") +
                            " Measurements show their last sample time; see trace for missing responses.")
        self.update_temperature()
        self.update_controls()

    def draw_graph(self):
        c = self.canvas
        c.delete("all")
        selected = self.readings.selection()
        points = list(self.history[selected[0]]) if selected else []
        valid = [(t, v) for t, v in points if v is not None]
        if not valid:
            c.create_text(18, 24, anchor="w", text="Read a snapshot or start logging to plot a measurement.",
                          fill="#53667a", font=("Segoe UI", 10))
            return
        w, h = c.winfo_width(), c.winfo_height()
        if w < 150 or h < 85:
            return
        values = self.readings.item(selected[0], "values")
        c.create_text(12, 15, anchor="w", text=values[2] + "  [" + values[4] + "] — last 120 samples",
                      fill="#173b57", font=("Segoe UI", 10, "bold"))
        low, high = min(v for t, v in valid), max(v for t, v in valid)
        if low == high:
            low, high = low - 1, high + 1
        left, right, top, bottom = 72, w - 15, 35, h - 27
        for y, val in ((top, high), (bottom, low)):
            c.create_line(left, y, right, y, fill="#ccd8e4")
            c.create_text(left - 7, y, anchor="e", text="%.1f" % val, fill="#53667a")
        times = [datetime.fromisoformat(t).timestamp() for t, v in points]
        span = max(times[-1] - times[0], 1)
        previous = None
        for (t, value), seconds in zip(points, times):
            if value is None:
                previous = None
                continue
            x = left + (right - left) * (seconds - times[0]) / span
            y = bottom - (bottom - top) * (value - low) / (high - low)
            if previous:
                c.create_line(previous[0], previous[1], x, y, fill="#196a9d", width=2)
            c.create_oval(x - 2, y - 2, x + 2, y + 2, fill="#196a9d", outline="")
            previous = (x, y)
        c.create_text(left, h - 10, anchor="w", text=points[0][0][11:19] + " UTC", fill="#53667a")
        c.create_text(right, h - 10, anchor="e", text=points[-1][0][11:19] + " UTC", fill="#53667a")

    def on_close(self):
        self.closing = True
        self.stop.set()
        self.status.set("Closing after the current bounded read request finishes...")
        self.update_controls()


def launch():
    root = tk.Tk()
    Application(root)
    root.mainloop()
