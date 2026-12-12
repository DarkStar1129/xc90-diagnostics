# Controller completion specification: Workbench 0.1.61.1 / Collector 0.7.3.1

Claude, 2026-12-12. Design document for implementation by ChatGPT after owner approval. Based on PR #17
(`07f86452`, Workbench 0.1.61 / Collector 0.7.3) and the review in `docs/agents/reviews/REVIEW_061_073.md`.
It completes `CONTROLLER_VIEWMODEL_SPEC.md` (PR #16). Where they differ, this document wins for 0.1.61.1 / 0.7.3.1.

**Goal:** close the confirmed defects, add the missing guard tests, and complete only the models that the 0.1.62
shell actually needs. No new behaviour, request, decoder, Collector operation, dependency or service path. The
constraints of the PR #16 spec §1 still apply: stdlib only, 3.8 grammar, 17 pins byte-identical, emissions clear
untouched, one vehicle executor.

## 1. Implemented versus outstanding (PR #16 spec)

| Spec item | Status at `07f86452` | 0.1.61.1 action |
|---|---|---|
| §3 module set | All 7 Workbench modules and `task_controller.py` exist; `test_view_models061.py`, `test_architecture061.py` and `test_architecture073.py` do not | Add the two architecture tests (§5) |
| §4 `Provenance`, `Observation` | Implemented; `Observation` is used only in tests | Keep. Use it in `VoltageView` only (§3.2) |
| §4 `ModeStatus` | `interface`, `banner_text`, `banner_kind` only | **Complete** (§3.1): needed by the mode bar |
| §4 `VoltageView` | Display dict + advisory + age | Make the advisory come from `VoltageState` (N-11) |
| §4 `ReadingRow`, `EcuRow`, `FaultResult`, `TransmissionMeasurement` | Display tuples and strings | **Defer to 0.1.63** (Diagnostics/Transmission workspaces). The legacy notebook does not need more |
| §4 `EcuInventory`, `RecordingSummary`, `Unavailable` | Missing | Defer to 0.1.63 |
| §4 `SessionSummary` | Counts + text | Sufficient for the 0.1.62 status bar |
| §4 `JobStatus` | id, kind, owner, state, progress, error | **Add `title`, `started_s`, `finished_s`** (§3.3) |
| §5.1 control state | Implemented + golden test | Add the adapter test (§6.1) |
| §5.2–5.4 controllers | Implemented as static methods; `age_rows`, `tcm_recording_status`, `timeline()` not extracted | Defer the remaining methods to 0.1.63 |
| §6.1 registry requirements 1–10 | Met, except: distinct refusal types (#3); progress `done/total` (#4); `clock` injection (#11) | §4 |
| §6.4 allowed operations | 4 of the 13 listed | Add `vida_db.library` only; see §4.5 |
| §7 Collector | `LaunchPlan`, `TaskSelection`, `save_extension`, `outcome` match the spec; `FieldSpec`/`TaskInfo`/`required` not implemented | Defer `FieldSpec`/`TaskInfo` to 0.7.4 (Collector shell) |
| §8 A1–A7 | Partial, A1–A3 only (review §10) | §5 |

## 2. Corrections (mandatory)

### C-1 (N-01): isolate offline callbacks in `pump`

`ui.py:1369-1373`. Replace the bare loop with:

```python
try:
    offline_events = self.offline.poll()
except Exception:
    offline_events = ()
    self.status.set("Offline analysis status unavailable; restart before further offline work.")
for event in offline_events:
    callback = self.offline_callbacks.get(event.status.owner)
    if callback is None or self.closing:
        continue
    try:
        callback(event)
    except Exception:
        self.offline_callbacks.pop(event.status.owner, None)
        messagebox.showerror("Offline analysis", "The result could not be displayed. No vehicle operation was affected.", parent=self.root)
```

Also make sure `self.root.after(100, self.pump)` is reached on every path that is not the final `destroy()`. Use a
`try/finally` around the body, but keep the two existing early `return` paths (`root.destroy()` and the drain wait)
exactly as they are. Do not catch exceptions in the vehicle `finish()` path in this increment: that is protected
behaviour. **Tests:** a raising delivery callback → the pump reschedules (`after info` non-empty), a fixed error is
shown (mock `messagebox`), Connect is re-enabled once the job is delivered, and `on_close` destroys the root within
3.5 s.

### C-2 (N-02): always record a terminal state

`offline_registry.py:_run`. Structure:

```python
state, result, error = 'FAILED', None, 'Offline analysis failed'
try:
    result = None if cancel.is_set() else function(inputs, cancel.is_set, progress)
    state, error = 'SUCCEEDED', ''
except Exception as exc:
    result = None
    try: error = self.safe_error(exc)
    except Exception: error = 'Offline analysis failed'
except BaseException:
    result = None                      # SystemExit/GeneratorExit: do not re-raise in the worker
finally:
    with self.lock:
        ...existing generation / cancel logic...
        j.update(state=state, result=result, error=error, dirty=True, inputs=())
```

**Tests:** a worker raising `SystemExit(3)` → `FAILED` with "Offline analysis failed", `drained()` true, `active()`
empty after poll; the same while cancelled → `CANCELLED`.

### C-3 (N-04): per-kind safe messages

`offline_controller.py`. Keep `error_message` for fault coverage and the dashboard, unchanged. Add one fixed table
for the knowledge-DB jobs, using only these exact strings (all fixed; none contains a path or query):

| Exception | Message |
|---|---|
| `ValueError` with text exactly `Enter a search term of 1–200 characters` | same text |
| `ValueError` with text exactly `Select an existing .sqlite3 research library` or `Not a recognized Workbench research library` | same text |
| `sqlite3.Error` | `Cannot read the local research library. Close other Workbench windows and retry.` |
| `OSError` | `Cannot read the local research library. Check the file and permissions.` |
| anything else | `Offline analysis failed. Check the selected inputs and retry.` |

`register(kind, function, safe_error=None)`: the registry uses the per-kind function when one is given.
**Test:** each row, plus an assertion that no message contains the temporary path.

### C-4 (N-11): one low-supply rule

Add `VoltageState.low_supply(key, now, connected) -> bool` (`voltage.py` is not protected), implementing the existing
rule once. Have `display()` and `OverviewController.voltage` both call it. **Test:** the 324-combination table from
the review (values `None, 0.1, 11.99, 12.0, 12.5, 60, 61, nan, True`; sources hardware/simulation/other;
connected/not; ages 0, 4.99, 5.0, 5.01, 100, −1) asserting `low_supply` equals `'LOW: check supply' in display()[1]`.

### C-5 (N-08): checksum line message

`verify_build.py:43`: reject a line without exactly one `"  "` separator, or without a 64-hex digest, with
`ValueError('Malformed SHA256SUMS line')`.

## 3. Model refinements (mandatory: only what the shell needs)

### 3.1 `ModeStatus`

```python
@dataclass(frozen=True)
class ModeStatus:
    interface: str        # 'simulator' | 'hardware'  (selected, not proven)
    connection: str       # 'disconnected' | 'connecting' | 'connected' | 'closing'
    source: Optional[str] # session.source or None; never inferred from the selector
    banner_text: str      # unchanged strings
    banner_kind: str
    link_text: str        # the existing self.link text, passed through unchanged
```

`OverviewController.mode(index, connected, busy, closing, source, link_text)`. `connection` is `'connecting'`
only when `busy and not connected` during Connect; take it from a new `self.connecting` flag set in `connect()` and
cleared in `finish()` for `Connect` (`ui.py`, not a protected branch). Rule: **the mode bar shows `source` when a
session exists and `interface` otherwise**, so a simulator session is never shown as hardware. Test: table over all
combinations; the existing banner strings are unchanged.

### 3.2 `VoltageView`

Add `observation: Observation`, built from the same row; keep `display` for the legacy `ValueCard`. No other change.

### 3.3 `JobStatus`

Add `title: str` (from `register(kind, title, function)`), `started_s: Optional[float]` and
`finished_s: Optional[float]` (from an injected `clock=time.monotonic`). Add no `fraction` until a worker reports
`done/total`; never invent percentages.

### 3.4 Explicitly not added now

`ReadingRow`/`EcuRow`/`FaultResult` structured fields, `EcuInventory`, `RecordingSummary`, `Unavailable`,
`source_ref` and Collector `FieldSpec`/`TaskInfo`. They belong to the workspace milestones that render them (0.1.63
and 0.7.4). Adding them now would duplicate domain dicts with no consumer.

## 4. Registry corrections

1. C-2 (above).
2. **Distinct refusals:** `class RegistryRefused(ValueError)` with subclasses `RegistryClosed`, `RegistryFull`,
   `RegistryGated` and `UnknownOperation`. Callers that catch `ValueError` keep working. `ui.py` shows "Offline queue
   full (5 jobs)" for `RegistryFull`, and the existing text otherwise.
3. **Duplicate submission (N-05):** `submit_offline_review` shows "This search is already running." instead of
   returning silently.
4. **Cooperative cancel for search/audit (N-03):** add an optional `cancel=None` keyword to `vida_db.search` and
   `definition_engine.audit` (neither is protected). Check it once per import row and once per matched definition;
   raise the existing `catalog_intelligence.ReviewCancelled`. Default `None` keeps every existing caller identical.
   Test: cancel after the first row → `CANCELLED`, function returns early.
5. **Allowlist freeze:** after construction, `OfflineResearchController` stores
   `registry.kinds = MappingProxyType(dict(registry.kinds))`. Registration stays closed after the first submit.

### 4.5 One migration: `vida_db_open(history=True)`

| Item | Value |
|---|---|
| Existing function | `ui.Application.vida_db_open(history=True)` → `vida_db.library(db)` |
| Kind | `'sql-library'`, title "VIDA SQL research library" |
| Inputs | `(str(default_path()),)` |
| Output | text; shown through `show_review(content, "OFFLINE VIDA SQL RESEARCH", (db,))` as today |
| Cancellation | none needed (bounded); optional row check as in §4.4 |
| Import path | `vida_db_open(history=False)` (ingest + confirmation) stays synchronous and unchanged |
| Test | synthetic research library with one import → content equal to the synchronous call; missing DB → the existing "No VIDA SQL research imports" text; gate closed at delivery → not shown |

`research_open` two-phase migration: **defer to 0.1.62** unless the owner wants it now (review §6.4). It has a
mid-flow dialog and a DB save. Do **not** migrate `knowledge.library` (it writes) or any workflow that is enabled
while connected.

## 5. Architecture-boundary tests (mandatory)

New `workbench/tests/test_architecture061.py` (replaces `test_controllers061.test_architecture`) and
`data-collector/test_architecture073.py`. All parse with `ast`; nothing is imported.

```python
def imported(tree):                       # every module name a file can bind
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names: yield a.name.split('.')[0], None
        elif isinstance(n, ast.ImportFrom):
            base = (n.module or '').split('.')[0]
            for a in n.names:
                yield (base or a.name.split('.')[0]), a.name   # handles "from . import x"
```

| Rule | Modules | Assertion |
|---|---|---|
| A1 | `view_models, control_state, overview_controller, diagnostics_controller, transmission_controller, offline_registry, offline_controller, design_tokens` | none of `tkinter, _tkinter, tk_design, ui, integrated` or any `*_ui` |
| A2 | same | none of `j2534, session, transport_replay, body_live, mongoose_j2534, ctypes, socket, subprocess`; `obd`/`volvo_uds` only as `from .volvo_uds import MODULES` in `diagnostics_controller`, and via the existing domain chain for `offline_controller` (allowlisted transitive set below); no `concurrent` in `offline_registry` |
| A2-T (transitive) | closure of `offline_controller` following relative imports | equals the 23-module set recorded in the review §6.3; any new member fails the test until it is reviewed and added. No member imports `j2534, session, transport_replay, body_live, ctypes, socket, subprocess` or a service module |
| A3 | all new modules and every `*_ui.py` | none of `active_service, service_operations, service_interlock, ecm_service_candidate` |
| A4 | `ui.py` | `execute` from `active_service` imported exactly once, inside `finish`; exactly one `self.run("Experimental emissions clear"`; SHA-256 of the AST segment of `prepare_clear` and of the two clear branches equals constants recorded in the test (computed at `07f86452`) |
| A5 | controllers, `offline_registry`, `offline_controller` | no names `messagebox, filedialog, simpledialog` |
| A6 | each new module | imports ⊆ the PR #16 §3 "May import" column |
| Allowlist | whole `workbench/xc90` | `.register(` appears only in `offline_controller.py`; the registered kinds equal `{'fault-coverage','transmission-dashboard','sql-search','definition-audit','sql-library'}` |
| A7 | `data-collector/task_controller.py`, `task_groups.py` | none of `tkinter, capture_gui, socket`; no `subprocess` *names used*; `research_center` imported only for `TASKS, build_args, validate_sql_launch, ROOT` |
| Single implementation | `workbench/xc90` | `def error_message` and `def analyze` defined only in `offline_controller.py`; `compute_controls` only in `control_state.py` |

Include self-tests: a synthetic source string `from . import j2534` must be caught.

## 6. Other regression tests (mandatory)

1. **Adapter test** (`test_control_state061.py`): a real `Application` (Xvfb; skipped only in headless mode) runs the
   0.1.60 `update_controls` (copy kept in the test file as the oracle) and the current method over the 160 reachable
   states (connected ⇒ session present), comparing all 68 widget states including `clear_button`. Plus an invariant
   test that `connected` without a session is never produced by `finish()`.
2. **Collector equivalence** (`test_task_controller073.py`): turn the review's 146-case matrix into a permanent test.
   Keep a frozen copy of the 0.7.2 `run()` launch rules in the test as the oracle, use temporary fixtures with spaces,
   and a fixed clock.
3. **Verifier negatives** (`test_verify_build.py`): the 12 cases from review §8 that are not yet permanent, each
   asserting that `subprocess.run` is not called. Add a strict-mode case with a fake runner whose output is
   `OK (skipped=1)` and a Tk skip reason → refused.
4. **Registry:** the review's 16 deterministic scratch tests (adjusted to C-2), plus a seeded stress test bounded to
   about 2 s total.

## 7. Exact 0.1.61.1 / 0.7.3.1 scope

Workbench 0.1.61.1, one commit per line:

1. C-1 pump isolation + tests.
2. C-2 terminal-state guarantee + tests.
3. Registry refusals, duplicate message, allowlist freeze (§4.2, 4.3, 4.5).
4. C-3 per-kind safe messages.
5. N-03 cooperative cancel for search/audit.
6. C-4 single low-supply rule.
7. `ModeStatus` / `JobStatus` completion (§3.1, 3.3) + `VoltageView.observation`.
8. `vida_db.library` migration (§4.5).
9. Architecture tests (§5), adapter test (§6.1), registry tests (§6.4).
10. C-5 and the verifier negatives (§6.3).
11. Release notes, layout inventory, `sync`, `check`, `build` ×2, `verify_build` strict and `--headless`.

Collector 0.7.3.1: **tests only** (§5 A7, §6.2), plus version strings. No runtime change.

Out of scope: the sidebar, new workspaces, D-10/D-11 styling, structured diagnostics models, `research_open` and the
connected-mode readers, removal of `offline_jobs.py` (keep it until 0.1.62), and anything protected.

## 8. Acceptance and rollback

Acceptance: `check` ok with 17 pins unchanged; tooling tests pass; two builds byte-identical; `verify_build` strict on
Linux (Tk 8.6 and 9.0) with **zero skips**; `--headless` on a Tk-free 3.13 with only Tk-reason skips; owner Windows
runs (x86 Workbench, x64 Collector) with exit 0 and no skips; owner manual check of: the "Cancel offline work" flow,
and close during a running SQL search (≤3.5 s). The forced display-failure case is covered by the C-1 unit test;
do not add a debug hook to the application for it.

Rollback: the 0.1.61 / 0.7.3 archives (hashes in the review §3.1). There is no runtime switch. Each commit reverts on
its own; C-1 and C-2 have no dependencies.
