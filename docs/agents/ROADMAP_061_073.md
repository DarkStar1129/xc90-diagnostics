# Roadmap: Workbench 0.1.61 / Collector 0.7.3 and the path to the sidebar shell

Claude, 2026-12-12. Proposal for owner approval; replaces `ROADMAP_060_072.md` (PR #14) from 0.1.61 onwards.
Inputs: [`reviews/REVIEW_060_072.md`](reviews/REVIEW_060_072.md),
[`../design/GUI_REVIEW_060_072.md`](../design/GUI_REVIEW_060_072.md),
[`../design/CONTROLLER_VIEWMODEL_SPEC.md`](../design/CONTROLLER_VIEWMODEL_SPEC.md).

## 1. Is the sequence still right?

Yes, with one change: start 0.1.61 / 0.7.3 with a short corrections increment, because two of the defects
(D-03 dialog width, D-04 viewport scrolling) would otherwise be inherited by the shell.

| Workbench / Collector | Milestone | Change from the previous plan |
|---|---|---|
| 0.1.60 / 0.7.2 | Release hardening and design system | Review: CONDITIONAL GO |
| **0.1.61 / 0.7.3** | **(a)** corrections D-01–D-07; **(b)** view models, controllers, offline job registry, Collector task controller | (a) is new |
| 0.1.62 / 0.7.4 | Sidebar shell, mode bar, job indicator; legacy notebook reachable | Requires 0.1.61 acceptance |
| 0.1.63 / 0.7.5 | Diagnostics and Transmission workspaces | Unchanged |
| 0.1.64 / 0.7.6 | Remaining workspaces (Sessions, Offline research, Settings) | Unchanged |
| 0.2.0 / 0.8.0 | Legacy-interface removal and stabilization | Only after independent review **and** owner acceptance of every replacement workflow |

## 2. Immediate corrections (0.1.61-a / 0.7.3-a)

Presentation and tooling only. No protected file, request, decoder, task or service change.

| ID | Change | Test to add |
|---|---|---|
| D-01 | Theme the module-table tags (`ui.py:688-689`) and re-apply on theme change | Dark: tag foreground vs `surface` ≥ 4.5 |
| D-02 | `verify_build.py --require-gui` (default on) fails if any test skipped; `XC90_REQUIRE_TK=1` turns `require_tk()` skips into failures; print skip counts | Verifier exits non-zero without a display; Windows acceptance doc requires "OK" with no skips |
| D-03 | Offline review form: width from screen size, clamp and centre on parent | 200 % on 1366 × 768: dialog fits, Browse buttons on screen |
| D-04 | `ScrollViewport`: wheel routing, reveal bound on `winfo_toplevel()`, cleanup on destroy, tall-widget reveal | Four Xvfb tests listed in the GUI review §4.3 |
| D-05 | `verify_build.py`: check every hash/inventory/content before running any suite; refuse unexpected files in the output directory; add `-s`; add `tools/release/test_verify_build.py` with the 14 negative cases from the review | All cases refused with clear messages |
| D-06 | Builder: refuse missing/invalid/non-object contracts with "Invalid generated contract <path>; restore it from git or run sync --discard-mirror-edits after review" | Three contract cases plus the partial-sync recovery case |
| D-07 | Provenance: `UNVERIFIED` when verification is unknown for replay/historical/unknown origins; accept only finite non-bool `int`/`float` or `None` as numeric values (strings only through an explicit pre-formatted path); malformed input → `ValueError` | Table test over the 31 combinations in the review |
| D-09 | Legacy task list in original order | Equality with `tuple(TASKS)` |

D-08 (timeline margins, sequence-gap markers, legend), D-10/D-11 (unthemed canvases, hit targets, focus ring,
input borders) and D-12 (explicit severity) move into 0.1.61-b where the controllers produce the data they need
(`RecordingSummary.sequence_gaps`, `VoltageView.low_supply_advisory`), or into 0.1.62 for styling.

## 3. Exact 0.1.61 / 0.7.3 scope

In scope (details in the controller specification):

1. Corrections in §2.
2. `workbench/xc90/view_models.py`, `control_state.py`, `overview_controller.py`, `diagnostics_controller.py`,
   `transmission_controller.py`, `offline_registry.py`, `offline_controller.py`.
3. `ui.py` uses them for: control enablement (except the clear button), mode banner text, voltage cards, readings
   rows and ageing, module inventory, generic fault results, TCM temperature, recording status, offline research.
4. `offline_review_ui.py` submits through the registry; synchronous offline operations move to the registry one
   per commit; `on_close` drains the registry; Connect disabled while offline jobs are active.
5. `data-collector/task_controller.py`; `research_center.open_center` uses it for selection, launch planning,
   save extensions and outcome messages.
6. Architecture tests (rules A1–A7) for both applications.
7. Inventory, release notes `RELEASE_061.md` / `RELEASE_073.md`, version bumps, `sync`, `check`, builds, verification.

Out of scope: sidebar shell; new workspaces; removing any legacy control; any new vehicle request, decoder, service
action or Collector task; x86 J2534 worker; host-side service journal; PySide6; native driver, firmware or registry
changes; Windows DPI-awareness changes; service-voltage requirements; W-01, W-06 and the protected part of X-02.

## 4. Acceptance criteria

Offline, reproduced by the reviewer:

- Both suites pass from the extracted archives on Linux 3.13/3.14 with Tk under Xvfb with **zero skips**, and on a
  Tk-free interpreter with only the existing GUI skips; new model/controller/registry tests never skip.
- Golden control-state test passes for all 256 input combinations.
- Collector equivalence test: `plan_launch().command == build_args()` for every task and synthetic case.
- Architecture tests pass; `active_service.execute` referenced exactly once.
- Builder `check`; 17 protected pins unchanged; two builds byte-identical; `verify_build.py --require-gui` passes.
- Transitional 3.8 grammar check passes.

Owner, on Windows 10 LTSC (Python 3.14.10):

- Workbench x86 and Collector x64 suites: "OK", no skips, explicit `$LASTEXITCODE` 0 for **both**.
- Manual: themes × 100/150/200 %, keyboard-only pass through the main window and the offline form, wheel scrolling,
  closing the main window during an offline analysis (closes within ~3 s, no error dialog), launchers on normal and
  error exit, x86 memory reading during a large offline review.

## 5. Dependencies

```
corrections (D-01..D-07, D-09)
   ├─▶ view_models ─▶ control_state ─▶ OverviewController ─┐
   │                └▶ DiagnosticsController ──────────────┤
   │                └▶ TransmissionController ─────────────┤
   ├─▶ offline_registry ─▶ OfflineResearchController ──────┼─▶ architecture tests ─▶ release
   └─▶ Collector task_controller (independent of Workbench) ┘
```

- The Collector work depends only on D-09 and can be done in parallel or released separately (0.7.3 alone).
- No shared-core change is planned. If D-04/D-07 fixes land in `shared_core/modules/tk_design.py` /
  `design_tokens.py`, both applications must be rebuilt and tested together (shared contract).

## 6. Smaller, independently testable increments

| # | Increment | Size | Can ship alone |
|---|---|---|---|
| 1 | D-02 + D-05 + D-06 (tooling) | small | yes (tooling only, no version bump needed) |
| 2 | D-01, D-03, D-04, D-07, D-09 (presentation) | small | yes |
| 3 | `view_models` + `control_state` (golden test) | medium | yes |
| 4 | Overview + Diagnostics controllers | medium | yes |
| 5 | Transmission controller + timeline data model (+ D-08) | small | yes |
| 6 | Registry, offline controller, form migration, shutdown | medium | yes |
| 7 | Synchronous offline operations → registry | small each | yes |
| 8 | Collector task controller | small | yes |
| 9 | Architecture tests, inventory, release | small | — |

## 7. Risks and rollback

| Risk | Mitigation | Rollback |
|---|---|---|
| Enablement behaviour drifts during extraction | 256-case golden oracle copied from 0.1.60 | Revert the step's commit |
| Clear-button gating accidentally moved | Excluded from `ControlState`; rule A4 | Revert; owner review |
| Registry grows into a general worker | Allowlist in one module; import rules A2/A3; no transport parameter | Revert registry steps; `OfflineJob` remains until 0.1.62 |
| Background jobs outlive the window | Generation token, owner cancellation, shutdown drain with deadline | Previous ZIP |
| Threading flakiness in tests | Injected thread factory and clock; no sleeps | — |
| Collector launch semantics change | Equivalence test against `build_args`; confirmations table test | Previous 0.7.2 ZIP |
| Shared-core edits break the other application | Edit only in `shared_core`, `sync`, both suites, both builds | Revert shared commit |

Release rollback: keep the immutable 0.1.60 / 0.7.2 ZIPs (hashes in the review). Packages are standalone, so rollback
is reinstalling the previous ZIP. No settings migration is introduced; theme and scale settings remain readable by
0.1.60 / 0.7.2.

## 8. Preparing 0.1.62 / 0.7.4 (sidebar shell)

Prerequisites (all must hold before shell work starts):

1. 0.1.61 / 0.7.3 accepted by the owner, including the Windows manual checks above.
2. `ScrollViewport` fixes (D-04) and dialog sizing (D-03) merged.
3. Every workflow the shell shows has a controller from 0.1.61; the shell adds **no** new workflow logic.
4. Job status exists as `JobStatus` from the registry (drives the job indicator).
5. `ModeStatus` exists (drives the always-visible mode bar).
6. Hardware/simulator banner token pair (`hardware_bg`/`hardware_fg`) defined.

Shell acceptance (preview): legacy notebook reachable from the sidebar until 0.2.0; mode bar visible in every
workspace and scale; keyboard navigation between sidebar and workspace (F6 or Ctrl+Tab); no service action added to
the shell; same controllers used by both renderers (test that the shell module imports no domain module directly).
