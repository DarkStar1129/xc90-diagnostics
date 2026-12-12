# Implementation roadmap from Workbench 0.1.60 / Collector 0.7.2

Claude, 2026-12-12, after reviewing `cf1a290` (PR #13). Refines `docs/agents/NEXT_RELEASE_ROADMAP.md` (PR #12).
Each milestone needs the owner's go-ahead. None authorizes live vehicle operations, new transports, service
activation, protected-file edits, PySide6, or hardware testing.

## 1. Immediate corrections (first PR of 0.1.60 / 0.7.2)

These fix the release pipeline before the design system adds new files.

| ID | Change | Files | Test |
|---|---|---|---|
| R59-01 | `check` refuses files present under package directories but not inventoried (explicit `excluded` list, empty today); documented `verify-build` step running both suites from extracted archives | `tools/release/release_builder.py`, `layout.json`, `README.md` | unlisted `.py` / test file refused; excluded pattern accepted |
| R59-02 | `sync` refuses hand-edited mirrors unless `--discard-mirror-edits` | `release_builder.py` | hand edit refused; flag overwrites |
| R59-03 | Tk skip helper also treats `ImportError(name='_tkinter'/'tkinter')` and root-creation `TclError` as unavailable; second simulation mode | `workbench/tests/tk_test_support.py`, `tools/release/run_without_tk.py` | both modes: 571 passed / 11 skipped |
| R59-04 | preserve file mode on `sync` | `release_builder.py` | mode unchanged after sync |
| R59-06 | GUI launchers pause only on failure | `Launch_Workbench.bat`, `START_RESEARCH_CENTER.bat` | static batch test; Windows manual step |

## 2. Workbench 0.1.60 / Collector 0.7.2 — design system foundation

Scope (as specified in `docs/design/GUI_DESIGN_SYSTEM_SPEC.md`):
1. Release-pipeline corrections above (separate commit, reviewed first).
2. `design_tokens.py` and `tk_design.py` in `shared_core` (mirrored), with the import-boundary rules.
3. Both existing theme functions delegate to `tk_design.apply`; font resolution; text scale setting (100–200 %);
   focus ring; table row heights.
4. Provenance model and `present()` with tests (no screen-wide adoption yet).
5. First adopters only:
   - Workbench voltage cards → `ValueCard`;
   - offline review form → `EvidenceSelector`/`InlineError`/`JobProgress` + keyboard bindings (R59-07);
   - timeline graph → `graph_style` (R59-05);
   - Collector status line → `StatusLine`.
6. Collector grouped navigation with "All tasks (legacy)" and `task_groups.py` + mapping test.

**Not in scope:** sidebar shell, controllers, removal of any window, Collector capture checklist, live-graph
rewrite, Qt.

Acceptance:
- all existing tests pass; new tests pass with and without Tk (skips visible);
- `check` passes, including the unlisted-file rule;
- builds are reproducible; the archives run independently when extracted;
- owner Windows runs of the **built archives** in both themes at 100 % and 150 % scale, with exit codes;
- three manufacturer restrictions, W-01/W-06 status and protected pins unchanged.

Risks and rollback:
- *Style changes break readability on Windows Tk 8.6:* the theme toggle keeps the old palette in a `legacy` theme
  for one release; revert = select legacy.
- *Font metrics differ on Windows:* row heights are computed from metrics, not constants.
- *DPI awareness misbehaves:* guarded by a setting that defaults off until verified in the VM.

## 3. Later milestones

| Release | Focus | Depends on | Key acceptance |
|---|---|---|---|
| 0.1.61 / 0.7.3 | Controllers + view models for Overview, Diagnostics, Transmission; generalise `OfflineJob` into a job registry (owned by the application, cancelled on shutdown, never used for adapter I/O) | 0.1.60 | Controller tests without Tk; identical outputs to legacy paths |
| 0.1.62 / 0.7.4 | Sidebar shell + mode indicator + status bar with job progress; legacy layout switch; Collector capture checklist | 0.1.61 | Every legacy action reachable; keyboard navigation; switchable back to legacy |
| 0.1.63 / 0.7.5 | Diagnostics and Transmission workspaces replacing their pop-up windows | 0.1.62 | Not interrogated vs no faults always distinct; no interpolation; badges everywhere |
| 0.1.64 / 0.7.6 | Remaining workspaces (Maintenance, VIDA Research, Session Review, Reports, Settings) | 0.1.63 | Window count reduced to dialogs only; legacy layout still selectable |
| 0.2.0 / 0.8.0 | Remove legacy layout after one accepted release; consolidate docs | 0.1.64 | Owner acceptance on Windows; no regressions |

**Change from the current sequence:** keep the order, but (a) put the release-pipeline corrections at the start of
0.1.60, (b) add 0.1.64 so that 0.1.63 is not "all workspaces at once", and (c) make 0.2.0 a removal-and-
stabilisation release rather than a feature release. Each step stays independently testable and reversible
through the legacy-layout switch.

Separately approved tracks (unchanged): W-01 source fix; host journal (W-06) design → implementation; x86
worker design → implementation; native CachyOS driver gates; PySide6 only after worker + controllers.

## 4. Division of work

| Work | Owner |
|---|---|
| Release-pipeline corrections (R59-01..04, R59-06) | ChatGPT |
| `design_tokens.py`, `tk_design.py`, first adopters, Collector grouping | ChatGPT |
| Independent review of 0.1.60 / 0.7.2, contrast/visual review via screenshots, design documents for 0.1.61 controllers | Claude |
| Windows acceptance of built archives, theme/scale/keyboard walkthrough, CachyOS run without `tk` | Owner |
| Approvals for W-01, journal, worker, PySide6 | Owner |

Rule: one assistant edits a given file per release; hand-offs through `docs/agents/HANDOFF.md`. Claude makes no
production source changes unless the owner approves a defined implementation milestone.
