# Sidebar integration specification: Workbench 0.1.62 / Collector 0.7.4

Claude, 2026-12-12. Design document only. Do not implement it until 0.1.61.1 / 0.7.3.1 is accepted
(`CONTROLLER_COMPLETION_SPEC.md`). This document refines the shell plan in PR #16 (`ROADMAP_061_073.md` §8) against the
controller APIs that actually exist at `07f86452`.

**Principle:** the shell is a second *renderer* of the same `Application` state. It adds no diagnostic request, decoder,
service action, worker or vehicle executor. The legacy notebook stays complete and reachable, and the emissions-clear
workflow stays where it is, in the legacy notebook.

## 1. What can be reused as is

| API (at `07f86452`) | Shell use |
|---|---|
| `control_state.compute_controls(ControlInputs)` → `ControlState` | The shell's buttons use the **same keys** (`'scan_button'`, …). One mapping drives both renderers |
| `OverviewController.mode(index)` | Mode bar text (after §3.1 of the completion spec adds connection and source) |
| `OverviewController.voltage(state, key, now, connected)` → `VoltageView` | Mode-bar voltage chips and the Overview cards (`ValueCard.show(display, severity)`) |
| `OverviewController.session_summary(...)` → `SessionSummary` | Status-bar "N recording(s) not yet exported" |
| `OverviewController.should_sample_voltage` | Unchanged; sampling stays in `poll_voltage` |
| `DiagnosticsController.reading/age/empty_inventory/module/faults` | 0.1.63 Diagnostics workspace; in 0.1.62 the legacy tabs are embedded instead (§5) |
| `TransmissionController.temperature/display/series` | Overview TCM-temperature tile (display only); 0.1.63 workspace |
| `OfflineJobRegistry.active()/status()/cancel()/cancel_owner()` | Persistent job indicator and cancel (§4) |
| Collector `TaskSelection`, `plan_launch`, `save_extension`, `outcome` | Collector shell 0.7.4: group list = sidebar, task form = workspace |

## 2. What blocks the shell (must exist first)

1. N-01 / N-02 fixed: the shell adds more delivery callbacks to the pump.
2. `ModeStatus` with `connection`, `source` and `link_text` (completion spec §3.1).
3. `JobStatus.title` and `started_s` (§3.3), for the indicator.
4. Architecture tests A1–A7, including `*_ui.py` coverage. The new `shell_ui.py` and `workspaces/*_ui.py` fall under A3.
5. Distinct registry refusals (for the indicator's "queue full" message).

Not blocking: structured `ReadingRow`/`EcuInventory`/`FaultResult`/`RecordingSummary` (0.1.63), D-10/D-11 (the shell
restyles the banner and indicators itself), or the `research_open` migration.

## 3. One application state

```
Application  (ui.py, unchanged ownership)
 ├─ session, busy, connected, closing, has_supported, review_content   ← single source of truth
 ├─ executor (ThreadPoolExecutor(max_workers=1))                       ← the only vehicle worker
 ├─ offline (OfflineJobRegistry)                                       ← the only offline worker
 ├─ voltage_state, events queue, pump()                                ← unchanged
 ├─ legacy: notebook widgets (all existing attributes)                  ← unchanged names
 └─ shell: ShellView (new, optional)                                   ← reads state, calls existing methods
```

- `ShellView(app)` receives the `Application` and **calls existing methods** (`app.connect`, `app.scan_codes`,
  `app.fault_coverage_open`, …). It never calls `session`, `executor` or the registry's `submit` directly.
- `Application.update_controls()` computes `ControlState` once and applies it to the legacy widgets, then calls
  `self.shell.apply(state, mode, jobs)` when a shell exists. Shell widgets are registered as
  `shell.controls[key] -> [widget,...]`; keys must exist in `ControlState.enabled`/`readonly` (tested).
- The clear button exists **only** in the legacy notebook. The shell has no key for it (test: `'clear_button'` is
  not in `shell.controls`, and no shell module references `prepare_clear`).
- `pump()` stays the single 100 ms loop. The shell refreshes in `update_controls` and from pump events (readings,
  voltage), never from its own `after` loop, apart from purely visual timers.

## 4. Operating mode and job indicators

Mode bar (always visible, every workspace, every scale):

```
┌───────────────────────────────────────────────────────────────────────────────────┐
│ SIMULATOR · fictional data │ Disconnected │ Adapter — V UNKNOWN │ ECM — V │ ⏳ 1 job │
└───────────────────────────────────────────────────────────────────────────────────┘
```

- First segment: `ModeStatus.source` when a session exists, otherwise `interface` with "(selected)". Simulator uses
  the banner palette plus the text "SIMULATOR"; hardware shows "HARDWARE". Colour is never the only cue.
- Voltage chips: `VoltageView.display['text']` + badges; warning style only when `low_supply_advisory`.
- Job chip: `len(registry.active())`; clicking opens a popover listing `JobStatus.title`, `state`, `progress_text`
  and "Cancel" per job (`registry.cancel(job_id)`), plus "Cancel all" (`app.cancel_offline`). This replaces the
  legacy bar's off-screen button (N-07); keep the legacy bar too.
- Unexported-recordings chip: `SessionSummary.unexported_recordings` when > 0.

## 5. Navigation and workspace boundaries (0.1.62)

| Sidebar item | 0.1.62 content | Owner of logic |
|---|---|---|
| Vehicle Overview | New view: mode, connection, both voltage cards, TCM temperature tile, session summary, Connect/Disconnect | `OverviewController`, `TransmissionController.display` |
| Diagnostics | **Legacy tabs re-parented**: Engine readings, Engine codes, Volvo diagnostics, CEM/Body, Modules | existing `ui.py` methods |
| Transmission | Legacy TCM controls + "Open recorded timeline" | existing |
| Sessions | Legacy Session review tab + export buttons | existing |
| Offline Research | Buttons for the existing offline workflows (fault coverage, dashboard, SQL search/library, audit, research import, events, replay…) | existing methods; registry for the allowlisted ones |
| Settings | Theme, text size, interface selector, speed | existing `toggle_theme`, `change_text_scale` |
| Legacy interface | The full original notebook, unchanged, including **Experimental emissions clear** | unchanged |

Re-parenting rule: in 0.1.62 the shell shows the **same widget objects** (it does not copy them). The notebook tab
frames are created once, and a workspace frame `pack`s/`grid`s them, or the notebook is shown filtered to that tab.
If re-parenting a Tk widget is impractical, show the legacy notebook selected on the relevant tab inside the
workspace. Never build a duplicate widget that calls a different code path.

Navigation while an offline job is active: allowed. Jobs belong to owners (`review:<kind>`, `fault-form:<path>`),
not to workspaces, so switching does not cancel them. Results go to `show_review`, and the shell then navigates to
Sessions, highlighting "New result". The offline review form stays a `Toplevel`, as today.

Navigation while a vehicle operation is busy: allowed. Controls stay disabled through `ControlState`. The Stop
button lives in the mode bar while `busy`.

## 6. Lifecycle

- `Application.__init__` builds the legacy UI first (unchanged), then `ShellView` if the setting
  `interface_style == 'sidebar'` (default **legacy** in 0.1.62; the owner flips it after acceptance).
- Switching style at runtime: allowed only while `not busy and not connected and not registry.active()`. It hides
  one container and shows the other, without recreating the `Application`.
- `on_close` is unchanged: shell widgets are children of the root and are destroyed with it. The shell registers no
  root-level bindings except through `ScrollViewport` (which cleans up).

## 7. Responsive layout

- Root: `[sidebar | workspace]` with the mode bar above both. Sidebar width = max(label width) + padding, collapsing
  to icons with text tooltips below 1100 px of window width. Text labels stay visible at ≥1100 px at all scales.
- Every workspace sits inside a `ScrollViewport`. Minimum window 800×540 (unchanged).
- Keyboard: Ctrl+1…7 selects a sidebar item; F6 cycles mode bar → sidebar → workspace; focus reveal via
  `ScrollViewport`; visible focus ring (D-11) fixed for the new widgets.
- Test matrix (Xvfb, Tk 8.6 and 9.0): 1024×768, 1366×768 and 1920×1080 × Light/Dark/Legacy × 100/150/200 %. Assert
  that the mode bar is fully visible (no horizontal scroll needed for it), each sidebar item reachable by keyboard,
  the job chip visible, and the Connect button visible without scrolling at ≥1366×768 and 150 %. Screenshots for owner
  review.

## 8. Collector 0.7.4 shell

Sidebar = `task_groups.names()`; workspace = the existing task form rendered from `TASKS`; run/consent unchanged via
`plan_launch`; output pane unchanged. "All tasks (legacy)" stays. The 146-case equivalence test and A7 guard it.
`FieldSpec`/`TaskInfo` (PR #16 §7) are added here, as display metadata only.

## 9. Prerequisites checklist

- [ ] 0.1.61.1 / 0.7.3.1 accepted (independent review + owner Windows runs)
- [ ] N-01, N-02 fixed, with tests
- [ ] `ModeStatus`, `JobStatus` completed
- [ ] A1–A7, allowlist and single-implementation tests in place
- [ ] Owner decision: shell default off in 0.1.62 (recommended), on in 0.1.63 after acceptance
- [ ] No new diagnostic or service functionality in the shell (A3 + review)

## 10. Shell acceptance tests

`test_shell062.py` (Xvfb): every `shell.controls` key is in `ControlState`; for the 160 reachable states, shell and
legacy widgets with the same key have the same state; `clear_button` absent from the shell; switching style refused
while busy, connected or with active jobs; job chip count equals `len(active())`; cancel from the popover cancels the
right job; navigation during a job leaves the job running; mode bar shows SIMULATOR for a simulation session even if
the selector says hardware; `on_close` with a running job closes within 3.5 s. Plus the responsive matrix (§7).
