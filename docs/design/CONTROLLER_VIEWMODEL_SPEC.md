# Controller and view-model specification: Workbench 0.1.61 / Collector 0.7.3

Claude, 2026-12-12. Design document for implementation by ChatGPT after owner approval. Based on the code at
`babdc45` (Workbench 0.1.60 / Collector 0.7.2). It refines PR #12's architecture proposal and PR #14's roadmap;
where they differ, this document wins for 0.1.61 / 0.7.3.

**Purpose.** Move workflow state, enablement rules and diagnostic presentation out of Tk code into small,
Tk-free, tested modules, so that the existing notebook interface and the 0.1.62 sidebar shell use the **same**
controllers. No new behaviour, request, decoder, Collector operation or dependency. The interface should look and
behave the same after this milestone, apart from the D-01 to D-07 corrections.

## 1. Constraints (apply to every step)

- Standard library only. Python 3.14 x86 and x64 on Windows; Linux 3.13 offline regression. Keep the transitional
  3.8 grammar: `dataclasses` (`frozen=True`), `typing.Optional/Tuple/Mapping`; no `slots=`, `kw_only=`, `match`,
  `X | Y` annotations or walrus in new modules.
- Protected files stay byte-identical (17 pins). Do not move code out of, or into, a protected module.
- `ui.py` keeps the emissions-clear flow exactly as is: the `Prepare emissions clear` branch of `finish()`
  and the "Experimental emissions clear" result branch (`ui.py:1524-1543`), `prepare_clear()` and the `clear_button` enable lines (`ui.py:581-582`). Controllers never
  import `active_service`, `service_operations`, `service_interlock` or `ecm_service_candidate`, and never decide
  whether a service action is available.
- The vehicle path stays on the existing single `ThreadPoolExecutor(max_workers=1)` in `Application.run`. The new
  offline registry is a separate object with its own threads and may never receive a `Session`, transport or
  adapter object.
- View models are display data. Nothing in a view model can authorize an operation; protected code never reads them.
- Every new file is added to `tools/release/layout.json` deliberately; `sync`, `check`, both suites, `build` and
  `verify_build.py` before publishing.

## 2. Current architecture (what exists)

| Area | Where today | Notes |
|---|---|---|
| Control enablement | `Application.update_controls` `ui.py:538-609` | 70 lines mapping (busy, closing, connected, session, source, has_supported, review content, selected interface) to ~60 widget states |
| Mode banner | `selection_changed` `ui.py:529-536` | Hard-coded colours, text chosen from interface index |
| Event dispatch | `pump` `ui.py:1417-1493` | Formats readings, ages rows, updates voltage, temperature, recording status, shutdown |
| Operation results | `finish` `ui.py:1511-1626` | One long `elif name ==` chain; includes the protected emissions-clear confirmation |
| Voltage | `voltage.py` (`VoltageState`) + `poll_voltage` `ui.py:704-716` | `presentation()` added in 0.1.60 |
| TCM temperature | `update_temperature`/`display_temperature` `ui.py:847-879` | Reads `tcm_temperature.latest` and `tcm_recording.captures` (protected module; read-only use) |
| Readings table | `pump` "reading" branch `ui.py:1438-1455` | `%.2f`, "No response", stale rule `max(2.0, interval(pid)*3)` |
| Module inventory | `reset_module_table`/`show_module` `ui.py:686-699` | Status strings `Identified (4/4)`, VIDA variant warning |
| Recording status | `update_recording_save_status` `ui.py:1495-1510` | Pure text from counts |
| Offline research | `research_open`, `vida_db_*`, `definition_audit`, `research_library`, `vida_log_open`, `tcm_*_open` (`ui.py:1095-1240,1357-1392`) | Run **synchronously on the Tk thread**; only `fault_coverage_open` uses `OfflineJob` |
| Offline job | `offline_jobs.OfflineJob` + `offline_review_ui.open_review_form` | One daemon thread per form; not tracked by `on_close` |
| Collector | `research_center.open_center` (closures, `research_center.py:200-344`) | Group/task selection, form rendering, launch policy (`run()` lines 310-327), output reporting (`drain`) |

`review.py`, `compare.py`, `vida_log.py`, `fault_coverage.py`, `catalog_intelligence.py`, `research.py`,
`knowledge.py`, `vida_db.py` and `definition_engine.py` already return data or text without Tk. They are the
"existing domain functionality" and are not rewritten.

## 3. Module structure

New Workbench modules (flat, inside `workbench/xc90/`, relative imports, matching the existing style):

| Module | Contents | May import |
|---|---|---|
| `view_models.py` | Frozen dataclasses and enumerations in §4; constructors that validate | stdlib, `design_tokens` |
| `control_state.py` | `ControlInputs`, `compute_controls()` | stdlib, `view_models` |
| `overview_controller.py` | `OverviewController` (mode, connection, voltage, recording status) | stdlib, `view_models`, `control_state`, `voltage`, `design_tokens` |
| `diagnostics_controller.py` | `DiagnosticsController` (readings, module inventory, fault results) | stdlib, `view_models`, `polling`, `obd` (constants `PIDS` only), `volvo_uds` (constants `MODULES` only) |
| `transmission_controller.py` | `TransmissionController` (temperature, TCM recording status, offline timeline model) | stdlib, `view_models`, `tcm_temperature`, `tcm_recording` (`captures` only), `transmission_timeline` |
| `offline_registry.py` | `OfflineJobRegistry` (§6) | stdlib (`threading`, `queue`, `time`, `itertools`), `view_models` |
| `offline_controller.py` | `OfflineResearchController`: allowlisted offline operations (§6.4) | stdlib, `view_models`, `offline_registry`, `fault_coverage`, `catalog_intelligence`, `research`, `knowledge`, `vida_db`, `definition_engine`, `vida_log`, `review`, `compare`, `tcm_evidence`, `tcm_parameters` |

New Collector module: `data-collector/task_controller.py` (§7). It may import stdlib, `task_groups` and
`research_center`'s `TASKS`, `build_args`, `validate_sql_launch` only. To avoid a circular import, `research_center`
imports `task_controller` lazily inside `open_center`.

New tests: `workbench/tests/test_view_models061.py`, `test_control_state061.py`, `test_controllers061.py`,
`test_offline_registry061.py`, `test_architecture061.py`; `data-collector/test_task_controller073.py`,
`test_architecture073.py`.

No new shared-core files in this milestone. Promote `offline_registry.py` to `shared_core` only when the Collector
needs it (not planned for 0.7.3).

## 4. View models (`view_models.py`)

General rules:

- `@dataclass(frozen=True)`; collections are tuples; no mutable defaults. Construct through `from_*` functions that
  validate and raise `ValueError` with a fixed message (never an exception string containing paths or values).
- Unknown is not zero: numeric fields are `Optional[float]`; `None` means unknown, and every model that can lack a
  value carries an `Availability` reason.
- Provenance reuses the existing model. `Provenance` is a thin frozen wrapper whose constructor calls
  `design_tokens.provenance(...)` (same dimensions, same rule that freshness applies only to live values) and whose
  `as_dict()` feeds `design_tokens.present()`. Do not define a second set of origin/freshness/verification strings.
- Freshness is computed when the model is built (from `observed_monotonic` and a supplied `now`), never stored and
  trusted later. Controllers rebuild models on every pump tick, as `poll_voltage` does today.
- Source and evidence references are opaque strings (`source_ref`), such as `"session:live"`, `"report:<basename>"`
  or `"knowledge-db"`. Never a full path, VIN or serial.
- Serialization: none required in 0.1.61. Each model has `as_dict()` for tests and future JSON, using only
  `str/int/float/bool/None/tuple`. Reports and JSON exports keep their existing writers.

```python
class Availability:          # string constants, validated in constructors
    VALUE = 'value'; MISSING = 'missing'; NOT_SUPPORTED = 'not_supported'
    NOT_INTERROGATED = 'not_interrogated'; WITHHELD = 'withheld'

@dataclass(frozen=True)
class Provenance:
    origin: str                  # design_tokens.ORIGINS
    freshness: str               # design_tokens.FRESHNESS
    verification: str            # design_tokens.VERIFICATION
    availability: str            # design_tokens.AVAILABILITY
    reason: str = ''
    source_ref: Optional[str] = None
    # __post_init__ calls design_tokens.provenance(...) and raises ValueError on mismatch

@dataclass(frozen=True)
class Observation:               # one displayed measurement
    label: str
    value: Optional[float]       # finite float or None; bool refused; Decimal/str refused
    unit: str
    provenance: Provenance
    observed_monotonic: Optional[float] = None
    severity: str = 'normal'     # 'normal' | 'advisory' | 'warning' | 'unknown'
    def display(self, fmt='%.2f'): ...   # -> design_tokens.present(formatted or None, unit, provenance.as_dict())
```

Validation for `Observation`: `value` must be `None` or a finite `int`/`float` that is not `bool`; if `value is None`
then `provenance.availability != 'value'` (constructor rewrites to `missing` with reason "value unavailable"); if
`availability` is `withheld` or verification is `withheld`, `value` must be `None` (refuse rather than hide).
D-07 fix: `display()` adds `UNVERIFIED` when verification is `unknown` and origin is `replay`/`historical`/`unknown`.

| Model | Fields (types) | Built from (existing code) | Rules |
|---|---|---|---|
| `ModeStatus` | `interface: str` ('simulator','hardware'); `connection: str` ('disconnected','connected','closing','failed'); `busy: bool`; `banner_text: str`; `banner_kind: str`; `link_text: str`; `source: Optional[str]` | `selection_changed`, `finish` Connect/Disconnect/error branches | Banner text copied verbatim from today's strings. `simulator` whenever interface index is 0, regardless of connection. |
| `ControlState` | `enabled: Mapping[str,bool]` (immutable `MappingProxyType`), `readonly: Mapping[str,bool]` | `update_controls` | See §5. Excludes `clear_button`. |
| `VoltageView` | `key: str`; `title: str`; `observation: Observation`; `low_supply_advisory: bool`; `age_s: Optional[float]` | `VoltageState.rows` + `display()` | Valid range and the 5 s rule unchanged; advisory only for `hardware`, recent, `< 12.0`. Zero voltage is `missing` (voltage-specific rule kept); generic `Observation` still allows measured zero. |
| `ReadingRow` | `iid: str`; `responder: str`; `pid: str`; `name: str`; `observation: Observation`; `time_utc: str`; `age_text: str`; `state: str` ('Sampled','No response','Recent','Stale') | `pump` "reading" branch and ageing loop | `value None` → "No response", never 0. Stale threshold `max(2.0, interval(pid)*3)` kept. Origin `live` for `hardware`, `synthetic` for `simulation`, else `unknown`. |
| `EcuRow` | `target: str` ('%02X'); `module: str`; `status: str`; `identified: bool`; `variant_warning: bool`; `part_number: str`; `software: str` | `reset_module_table`, `show_module` | `identified` only for exactly `Identified (4/4)`. Missing fields stay `''` (display "—"). |
| `EcuInventory` | `rows: Tuple[EcuRow,...]`; `checked: int`; `identified: int` | `MODULES` + module events | Rows in `MODULES` order; unknown targets refused. |
| `FaultResult` | `module: str`; `code: str`; `status_text: str`; `provenance: Provenance`; `description: Optional[str]` | existing scan results / `fault_coverage` output | Descriptions only when present in source data (no invented text). "No reply" is `availability='missing'`, not "no faults". |
| `SessionSummary` | `source: str`; `started_utc: Optional[str]`; `responders: Optional[int]`; `recordings: int`; `unexported_recordings: int`; `tcm_runs: int`; `unexported_tcm_runs: int`; `status_text: str` | `update_recording_save_status`, Connect branch | `status_text` identical to today's strings. |
| `TransmissionMeasurement` | `observation: Observation`; `fahrenheit: Optional[float]`; `raw_hex: str`; `status: str`; `state_text: str` | `display_temperature` | Simulation prefix kept; "Disconnected / historical" when not connected; stale after 5 s. |
| `RecordingSummary` | `run_id: str`; `sweeps: int`; `series: Tuple[SeriesSummary,...]`; `gaps: Tuple[float,...]`; `sequence_gaps: Tuple[Tuple[int,int],...]` | `transmission_timeline.series_segments`, run dicts | Gaps from `None` values **and** sequence breaks (fixes D-08 marking). Elapsed values are sweep-start times only; field name `sweep_start_s`. DA07 and other withheld definitions never appear as series. |
| `JobStatus` | `job_id: str`; `kind: str`; `title: str`; `state: str`; `progress_text: str`; `fraction: Optional[float]`; `error_text: str`; `started_s: Optional[float]`; `finished_s: Optional[float]` | registry | `fraction` only when the operation reports a real count; otherwise `None` (indeterminate). `error_text` is always a fixed safe message. |
| `Unavailable` | `label: str`; `availability: str`; `reason: str` | any controller | For whole panels with nothing to show ("Not connected", "Not interrogated"). |

Partial or conflicting evidence: a controller never merges two sources into one value. If two sources disagree
(for example adapter voltage from two sessions), it keeps the one from the current session and drops the other
(today's `session is self.session` rule). For offline research, conflicts stay in the domain output text, which
is unchanged.

## 5. Controllers

All controllers are plain classes, constructed by `Application.__init__`, holding no Tk objects. Methods take
plain data (dicts as emitted on `self.events` today, counts, booleans, `now`) and return view models. Tk code
renders them. A controller that would only forward one call is not created.

### 5.1 `control_state.compute_controls(inputs) -> ControlState`

```python
@dataclass(frozen=True)
class ControlInputs:
    busy: bool; closing: bool; connected: bool; session_present: bool
    source: Optional[str]          # 'hardware' | 'simulation' | None
    has_supported: bool; review_available: bool; hardware_selected: bool
```

Move the whole body of `update_controls` except the `clear_button` line into a table:
`idle = not busy and not closing`, `ready = idle and connected`; every `enable(self.X_button, expr)` becomes
`'X_button': expr`. `update_controls` becomes a loop that applies the mapping, plus the unchanged
`clear_button` line using `active_service.available(...)`.

Golden test (Tk-free): build `Application` with `__new__` and `Mock` widgets as `test_inventory_voltage.py` does,
run the **0.1.60** `update_controls` logic (copied verbatim into the test as the oracle) and the new mapping for all
2⁸ input combinations, and assert identical states for every widget. Keep this oracle test until 0.2.0.

### 5.2 `OverviewController`

| Method | Replaces | Returns |
|---|---|---|
| `mode(interface_index, connected, busy, closing, source, failed)` | `selection_changed` text, link text in `finish` | `ModeStatus` |
| `voltage(state: VoltageState, now, connected)` | `poll_voltage` card loop, `VoltageState.presentation` | `Tuple[VoltageView, VoltageView]` |
| `session_summary(counts...)` | `update_recording_save_status` | `SessionSummary` |
| `should_sample_voltage(connected, busy, closing, pending, now, next_at)` | condition in `poll_voltage` | `bool` (scheduling only; the call itself stays in `ui.py`) |

`VoltageState` stays the source of truth; `presentation()` is kept for one release as a wrapper for compatibility,
then removed in 0.1.62.

### 5.3 `DiagnosticsController`

| Method | Replaces | Returns |
|---|---|---|
| `reading(event: dict, now)` | `pump` "reading" formatting | `ReadingRow` |
| `age_rows(rows, now)` | `pump` ageing loop | `Tuple[ReadingRow,...]` (only changed rows) |
| `empty_inventory()` | `reset_module_table` values | `EcuInventory` |
| `module(event: dict, inventory)` | `show_module` | new `EcuInventory` |
| `faults(scan_result)` | code-tree population in `finish` (generic OBD scan branch) | `Tuple[FaultResult,...]` |

The ECU-voltage side effect of PID 42 (`voltage_state.update("ecu", …)`) stays in `ui.py`'s pump, next to the
other `VoltageState` update; the controller returns the row only.

### 5.4 `TransmissionController`

| Method | Replaces | Returns |
|---|---|---|
| `temperature(report_parts: dict, previous_signature, connected, now, when)` | `update_temperature` + `display_temperature` | `(TransmissionMeasurement, signature, when)` |
| `tcm_recording_status(record: dict)` | TCM branch of `pump` | `str` (identical text) |
| `timeline(result: dict)` | `timeline_ui.open_timeline` data preparation | `Tuple[RecordingSummary,...]` |

`timeline_ui.py` keeps drawing; it receives `RecordingSummary` instead of walking raw sweeps.

### 5.5 Session review controller: not created

`review.py`, `compare.py` and the CEM/fault review functions already return text; `show_review` only displays it.
A controller would duplicate them. Revisit in 0.1.63 if the Sessions workspace needs structured review data.

### 5.6 `OfflineResearchController`

Owns the allowlist of offline operations (§6.4), submits them to the registry, maps results to "show review"
payloads `(content: str, title: str, paths: Tuple[str,...], timeline: Optional[dict])`, and enforces the existing
gate `not (busy or connected or closing)` at submit and at delivery. File dialogs, confirmations ("Save research
evidence?", "Import SQL research?") and the knowledge-DB writes stay in `ui.py` for 0.1.61.

## 6. Application-owned offline job registry (R59-08)

### 6.1 Requirements

1. Unique job IDs: `'job-%d' % next(counter)` per registry; never reused.
2. Explicit states: `QUEUED → RUNNING → (SUCCEEDED | FAILED | CANCELLED)`; `QUEUED/RUNNING → CANCELLING → CANCELLED`;
   any terminal result whose gate token no longer matches becomes `DISCARDED`. No other transitions (tested).
3. Submission only for registered kinds; refused when closed (`RegistryClosed`), when full (`RegistryFull`), or when
   the gate function returns false.
4. Cancellation by job, by owner, or all. Cancellation is cooperative: the function receives `cancel()` (callable
   returning bool) and `progress(text, done=None, total=None)`; existing `catalog_intelligence.check_cancel` and
   `ReviewCancelled` work unchanged.
5. Progress: only the **latest** progress per job is kept (coalesced), so a chatty worker cannot grow memory.
6. Stale-result rejection: each job records the registry's `generation` at submit. `invalidate()` increments it
   (called on Connect, on Disconnect and when closing). Results from an older generation become `DISCARDED`.
7. Ownership: `owner` is a string chosen by the controller (for example `'fault-form:3'`). `cancel_owner(owner)` is
   called when that window closes. The registry stores no widget or callback.
8. Controlled shutdown: `begin_shutdown()` stops submissions, invalidates and cancels everything;
   `drained()` reports whether all workers have returned; the application waits up to a deadline (3 s), then
   destroys the root anyway. Worker threads are daemons and read-only, so abandoning them at the deadline is safe.
9. Bounded resources: `max_workers=1` (default), `max_queued=4`, one result slot per job, finished jobs pruned after
   `keep_finished=20`. No unbounded queues.
10. Safe errors: worker exceptions are converted by an injected `safe_error(exc) -> str` (the existing
    `offline_review_ui.error_message` moves here unchanged with `SAFE_ERRORS`). Raw exception text never reaches Tk.
11. Deterministic tests: thread creation and clock are injectable (`thread_factory`, `clock`). Tests use a factory
    that records targets and runs them on demand, so no test sleeps.

### 6.2 Interface

```python
class OfflineJobRegistry:
    def __init__(self, safe_error, gate, max_workers=1, max_queued=4, keep_finished=20,
                 clock=time.monotonic, thread_factory=threading.Thread): ...
    def register(self, kind: str, title: str, function) -> None    # only at startup; duplicate kinds refused
    def submit(self, kind: str, inputs: tuple, owner: str) -> str  # returns job_id
    def cancel(self, job_id: str) -> None
    def cancel_owner(self, owner: str) -> None
    def invalidate(self) -> None
    def poll(self, limit=50) -> Tuple[JobEvent, ...]               # Tk thread only
    def status(self, job_id: str) -> JobStatus
    def active(self) -> Tuple[JobStatus, ...]
    def begin_shutdown(self) -> None
    def drained(self) -> bool

@dataclass(frozen=True)
class JobEvent:
    status: JobStatus
    result: object = None        # only on SUCCEEDED and only if the generation matches
```

`gate` is a zero-argument callable supplied by the application (`lambda: not (app.busy or app.connected or
app.closing)`); it is evaluated at submit and again in `poll()` before a result is delivered.

### 6.3 Tk integration

- No new `after` loop. `Application.pump` (already every 100 ms) calls `self.offline.poll()` and hands each
  `JobEvent` to the owning view through a dict `owner -> callback` held by `ui.py`, not by the registry.
- Workers never touch Tk: the function runs in a worker thread and returns data; `poll()` runs on the Tk thread.
- `on_close`: `self.offline.begin_shutdown()`; the existing `if self.closing and not self.busy` branch also waits
  for `self.offline.drained()` or the 3 s deadline before `root.destroy()`.
- Connect: `update_controls` disables Connect while `registry.active()` is non-empty, and the job indicator offers
  "Cancel offline work". Connecting therefore never races an offline job. `connect()` also calls `invalidate()`.

### 6.4 Allowed operations

Allowed (read-only, existing functions, offline gate): `offline_review_ui.analyze` (fault coverage and catalog
intelligence), `research.load`/`baseline` + `render`, `vida_db.search`, `vida_db.library`, `knowledge.library`,
`definition_engine.audit`, `vida_log.load_log` + `render_log_review`, `tcm_parameters.load_parameter_summary`,
`tcm_evidence.load_evidence`, `review.load_report` + `render_review`, `compare.render_comparison`.

Not allowed in 0.1.61: anything that writes (`knowledge.save`, `vida_db.ingest`), exports, `subprocess`, network,
and anything touching `Session`, `J2534`, `transport_replay`, `body_live`, `volvo_uds` operations or any service
module. The architecture test enforces this by import rules and by checking that `register()` is only called in
`offline_controller.py` with functions from the allowed modules.

The registry must not become an adapter worker: it has no method that accepts a transport, it is created with the
offline gate, and `test_architecture061.py` fails if `offline_registry.py` or `offline_controller.py` imports
`j2534`, `session`, `transport_replay`, `body_live`, `volvo_uds`, `active_service`, `service_*`, `ecm_service_candidate`
or `concurrent.futures`.

### 6.5 Migration from `OfflineJob`

1. Add `offline_registry.py` and its tests; no callers yet.
2. Change `open_review_form(root, dashboard, on_result, allowed, jobs=None)`: when `jobs` (the controller) is given,
   submit through it with `owner='fault-form:<id>'`; when `None`, keep `OfflineJob` (old tests keep passing). The
   form's keyboard, cancel-then-close and error display stay as they are. Closing the form calls `cancel_owner`.
3. `Application.fault_coverage_open` passes the controller. Remove the form's own `after(75, poll)` in that path.
4. Move the synchronous offline operations in §6.4 one at a time (one commit each), starting with `vida_db.search`
   and `definition_engine.audit` (short), then `research.load`.
5. Keep `offline_jobs.py` until 0.1.62, then delete it with its tests in one commit.

### 6.6 Registry tests (deterministic)

Unique IDs; every allowed and refused state transition; submit refused when closed, full or gated; unregistered kind
refused; progress coalescing (1,000 progress calls → one event); cancel before start → `CANCELLED` and the function
never runs; cancel while running → result discarded; `invalidate()` → result `DISCARDED`; gate false at delivery →
`DISCARDED`; worker exception → `FAILED` with the safe message only (assert no path text); `cancel_owner` affects only
that owner; `begin_shutdown` + `drained`; finished-job pruning; architecture import rules.

## 7. Collector task controller (`task_controller.py`)

Pure functions and one small state class. `research_center.open_center` keeps all Tk code and calls these.

```python
@dataclass(frozen=True)
class FieldSpec: key: str; label: str; kind: str; default: object; required: bool
@dataclass(frozen=True)
class TaskInfo: name: str; script: str; description: str; fields: Tuple[FieldSpec,...]; group: str
@dataclass(frozen=True)
class LaunchPlan:
    command: Tuple[str,...]               # exactly build_args(...) output
    confirmations: Tuple[str,...]         # ids: 'sql_private', 'powershell_bypass'
    windows_only: bool
    output_parent: Optional[str]          # directory to create before launch
@dataclass(frozen=True)
class TaskOutcome: message: str; severity: str   # 'success' | 'warning' | 'error'

class TaskSelection:                       # replaces select_group / select_task closures
    def __init__(self, tasks, group='VIDA SQL', task='VIDA SQL research'): ...
    def choose_group(self, group) -> 'TaskSelection'
    def choose_task(self, name) -> 'TaskSelection'     # switches to the primary group if needed
    @property
    def task_names(self) -> Tuple[str,...]

def task_info(name) -> TaskInfo
def plan_launch(task, values, os_name, root=ROOT, exe=sys.executable) -> LaunchPlan
def save_extension(task) -> str            # moves the extension table from choose()
def outcome(kind, value) -> TaskOutcome    # moves the message logic from drain()
```

Rules:

- `plan_launch` calls `validate_sql_launch` (for VIDA SQL research) and `build_args` unchanged, then derives
  `windows_only`, `confirmations` and `output_parent` from the same sets used in `run()` today (lines 313-319). The
  Tk layer asks each confirmation with the existing dialog text, refuses when `windows_only and os.name != 'nt'`,
  creates `output_parent`, and starts the same worker. No change to the worker, the event queue or `remember()`.
- `outcome` returns exactly today's messages for exit 0, 2, other codes and launch failures.
- `TaskSelection.task_names` for "All tasks (legacy)" returns `tuple(TASKS)` in the original order (D-09).
- `required` comes from today's `build_args` behaviour, documented per field. It is metadata for display (marking
  required fields); validation stays in `build_args`.
- Presets: `load_preset` uses `TaskSelection.choose_task('VIDA SQL research')`, then applies values exactly as today.

Tests (`test_task_controller073.py`): the 133-case equivalence harness from the review, turned into a unit test
that compares `plan_launch(...).command` with `build_args(...)` for every task and synthetic input (temporary files
created in a temp directory); every task's confirmations equal the 0.7.2 rules; group switching never changes the
task when it is already in the new group and never launches anything; legacy order; outcomes; `save_extension`
table equality.

## 8. Dependency boundaries (enforced by tests)

Direction: **presentation → controllers / view models → existing domain functionality.**

`test_architecture061.py` parses each module with `ast` (no import side effects) and checks:

| Rule | Modules | Check |
|---|---|---|
| A1 Tk-free | `view_models`, `control_state`, `*_controller`, `offline_registry`, `design_tokens` | no `tkinter`, `_tkinter`, `tk_design`, `ui`, `*_ui`, `integrated` |
| A2 No transport | same, plus `offline_controller` | no `j2534`, `session`, `transport_replay`, `body_live`, `obd`¹, `volvo_uds`¹, `cachyos-driver`/`mongoose_j2534` |
| A3 No service | every new module and every `*_ui.py` | no `active_service`, `service_operations`, `service_interlock`, `ecm_service_candidate`, except the existing imports in `ui.py` |
| A4 Single clear path | `ui.py` | `active_service.execute` is referenced exactly once, in `finish()`, as today |
| A5 Controllers don't call presentation | controllers | no `messagebox`, `filedialog`, `simpledialog` names |
| A6 Allowed imports | each new module | imports ⊆ the "May import" column in §3 |
| A7 Collector | `task_controller`, `task_groups` | no `tkinter`, `subprocess`, `socket`, `capture_gui` |

¹ `diagnostics_controller` may import the constants `PIDS` (from `obd`) and `MODULES` (from `volvo_uds`) by name
only; the test allows exactly `from .obd import PIDS` and `from .volvo_uds import MODULES` there.

Pure model and controller tests must pass on the Tk-free interpreter with **zero skips** (they import no Tk).

## 9. Legacy compatibility and the shell

- The existing notebook stays the default interface in 0.1.61. Each extraction keeps widget names, texts and
  order; only the source of the values changes.
- The 0.1.62 shell imports the same controllers. Rule: **a workflow has one controller**; the legacy notebook
  and the shell are two renderers of it. No "v2" controllers.
- Rollback for 0.1.61: the previous release ZIP (0.1.60 / 0.7.2). There is no runtime switch between old and new
  logic, because the golden tests prove equivalence; adding a switch would double the code paths.

## 10. Testing strategy

| Layer | Tests | Runs on |
|---|---|---|
| View models | constructor validation, unknown-not-zero, withheld refusal, freshness from time, D-07 badges, `as_dict` | Tk-free |
| Control state | 256-combination golden oracle | Tk-free |
| Controllers | table tests against 0.1.60 strings for readings, modules, voltage, temperature, recording text | Tk-free |
| Registry | §6.6 | Tk-free |
| Collector | §7 | Tk-free |
| Architecture | §8 | Tk-free |
| Tk integration | existing GUI tests plus: pump renders `ReadingRow`; form submits through registry; close during job; theme fixes D-01/D-04 | Xvfb / Windows |
| Release | `check`, release tests, `build` ×2 (hash equality), `verify_build.py` with zero skips | Linux Xvfb and Windows |

## 11. Implementation sequence

Each step is one commit with tests; the suite passes after every step.

1. Corrections D-01 to D-07 (roadmap §2).
2. `view_models.py` + tests.
3. `control_state.py` + golden test; `update_controls` uses it.
4. `OverviewController` (mode, voltage, session summary); `poll_voltage`, `selection_changed`, recording status use it.
5. `DiagnosticsController` (readings, ageing, modules, faults); pump branches use it.
6. `TransmissionController` (temperature, TCM status, timeline model); `timeline_ui` uses `RecordingSummary`.
7. `offline_registry.py` + tests (no callers).
8. `OfflineResearchController`; `fault_coverage_open` migrated; then the synchronous offline operations, one per commit.
9. Shutdown integration in `on_close`/`pump`; Connect disabled while jobs are active.
10. Collector `task_controller.py` + tests; `open_center` uses it.
11. Architecture tests for both applications; layout inventory, `sync`, release notes, `check`, `build`, `verify_build`.
