# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

Consolidated 2026-12-08. The full previous handoff (main `1dcc5a7`), including the 0.1.48 and
0.1.49 reviews, detailed "Recently done" entries and earlier verification records, is archived
verbatim in [`HANDOFF_HISTORY.md`](HANDOFF_HISTORY.md). Owner decisions from it are carried
below unchanged and remain in force.

## Reliability checkpoint — 2026-12-12

Current branch imports exact Workbench 0.1.62.1 / Collector 0.7.4.1 tested source, stacked on PR #19's head `e7a3580fc39b5b658cb2487a77040fbc02be159c`. Owner requested GitHub sync after Windows staged regression passed. This authorizes a separate draft development PR only: no merge, stable release, new vehicle operations or live activation. Keep PR #19 and previous review drafts unchanged.

See [RELIABILITY_0621_0741.md](RELIABILITY_0621_0741.md) for the sanitized incident, verification evidence and remaining gates. Linux 644/243 application tests plus 33 release-tool tests passed; Windows 630+14 Workbench and 235+8 Collector tests passed with explicit exit 0 and no skips. Windows GUI tests ran one at a time in independent Python processes. No repeat of original bulk discovery. Prior Collector sidebar failure and timer cleanup verified; Workbench controls, offline callbacks and shutdown passed. VM repair and staged tests completed without a further reported BSOD; kernel cause remains unconfirmed.

Next proposed increment (not yet implemented or separately approved): 0.1.62.2/0.7.4.2 visual refinement, theme-aware scrollbars, responsive navigation and dashboard layout. Sidebar remains default-off; preserve legacy access and staged runner. Preference persistence needs explicit acceptance; no new transport or service capability. Independent review deferred, not waived. Manual usability, separate Windows integrity command output, complete combined release verifier and physical acceptance still open. Keep all prior owner approvals and protected pins; W-01/W-06/protected X-02 remain gated.

## Documents

| Document | Contents |
|---|---|
| [`REVIEW_051_063.md`](REVIEW_051_063.md) | Claude's independent review of Workbench 0.1.51 / Collector 0.6.3 / driver 0.2.3 (current findings, verified results, Windows checklist, roadmap) |
| [`REVIEW_050_062.md`](REVIEW_050_062.md) | ChatGPT's 0.1.50 / 0.6.2 persistent-safety handoff |
| [`HANDOFF_HISTORY.md`](HANDOFF_HISTORY.md) | Archived handoff through PR #9, earlier reviews (C1–C5, R1–R5) |
| [`LINUX_NATIVE.md`](LINUX_NATIVE.md) | Native CachyOS plan, capability matrix, driver roadmap, FU-6 |
| `cachyos-driver/review/` | Driver acceptance gates, owner quickstart, design documents |

## Owner approval and independent review — 2026-12-11

PR #13 merged at `55f2474b0e01887aa9ce7fe5b0f46aac6345b8bd` with explicit owner approval as offline development candidates (Workbench 0.1.59 / Collector 0.7.1). Merged tree matches reviewed `cf1a290`. PR #12 and #14 remain documentation-only drafts. Claude independently reproduced 582/216 application tests, 12 builder tests, real Tk-free 571 passed/11 skipped, and exact archive SHA-256 hashes (review PR #14, `44e105a`). GO for this baseline; not hardware validation.

Owner: “I approve merging PR #13 as offline development candidates. Keep PRs #12 and #14 as documentation-only drafts. Update the shared handoff and proceed with Workbench 0.1.60 and Collector 0.7.2, including the R59 release-builder corrections, shared Tk/ttk design system, diagnostic provenance model and Collector workflow grouping. Preserve all protected service and transport code, existing safety restrictions and legacy interface functionality. Do not implement the x86 worker, host journal, PySide6 migration or new vehicle operations.”

Next: R59-01/02/03/04/06 packaging corrections first; shared design_tokens/tk_design, source/freshness/verification/availability dimensions, incremental adoption, Collector groups with legacy access. R59-05/07 presentation polish; R59-08 generalized job lifecycle deferred to controllers. Keep original runtime imports, protected pins and legacy rollback. Design reference: PR #14's GUI_DESIGN_SYSTEM_SPEC and ROADMAP_060_072. No source implementation merged by this note. Windows manual theme/scale/launcher acceptance and x86 memory measurement pending. No protected edits, service changes or new permissions.

## Owner acceptance and controller milestone — 2026-12-11

PR #15 merged at `6374a54bc290e6f4879518e5546df73c25ece054`; tree matches independently reviewed `babdc45`. Workbench 0.1.60 / Collector 0.7.2 accepted as offline development candidates. Claude's CONDITIONAL GO in documentation-only PR #16 (`3bcfa6dc83a513c84ba1fd5269e9cc683545b399`) reproduced 589/225 application tests on two Tk versions, 15 builder tests, six identical builds matching published hashes, real missing/broken Tk skips and 133 equivalent Collector command/refusal cases (one default filename timestamp ignored). All 17 pins unchanged. Conditions: owner explicitly accepts Workbench 589-tests OK without exit code; Collector exit 0; manual Windows GUI/launcher and x86 memory measurement still open. GUI skips are not full acceptance. No stable or hardware validation.

Owner: “I approve merging PR #15 as offline development candidates and accepting the existing Workbench Windows 589-tests OK log without an explicit exit code. Keep PRs #12, #14 and #16 as documentation-only drafts. Update the shared handoff and proceed with Workbench 0.1.61 and Collector 0.7.3, including the prioritized D-series corrections, view models, golden control-state tests, Overview/Diagnostics/Transmission controllers, offline-only job registry and Collector task controller. Preserve protected service and transport code, existing emissions-clear logic, safety restrictions and legacy functionality. Do not implement the x86 worker, host journal, PySide6 migration or new vehicle operations.”

Implementation references in PR #16: REVIEW_060_072, CONTROLLER_VIEWMODEL_SPEC, ROADMAP_061_073, GUI_REVIEW_060_072. First D-01..07 and D-09; D-08/12 during controller work, D-10/11 as incremental presentation refinements. Golden control-state equivalence before intentionally adding offline-job connect interlock; clear_button, prepare_clear and emissions-clear branches of finish remain unchanged. Bounded offline read-only registry, no adapter/session objects or service calls. Existing notebook and Collector launch pipeline retained. No shell until next accepted milestone. No W-01/W-06/protected X-02 work. No code implementation merged by this handoff.

## Owner acceptance and controller hardening — 2026-12-12

PR #17 merged at `0939ed19c47d30e48a51614ec822e0ca2dba7914`; tree matches independently reviewed `07f86452`. Workbench 0.1.61 / Collector 0.7.3 accepted as offline development candidates, explicitly not stable. Claude's CONDITIONAL GO in draft PR #18 (`00011dca69e239d54e3e045627b65411b5d10955`) reproduced exact ZIP hashes, 603/230 tests on Tk 8.6 and 9.0, 18 builder tests, 160 real-widget states, 324 voltage cases, 146 Collector launch cases and 40 stress rounds. All 17 pins and emissions-clear code unchanged. N-01 event pump stops on offline callback exception; N-02 unexpected worker termination leaves RUNNING indefinitely. Both mandatory fixes before sidebar or stable release. Owner Windows 603/230 OK, exit 0; manual GUI/launcher/keyboard and x86 memory acceptance open.

Owner: “I approve merging PR #17 as offline development candidates, not stable releases, with N-01 and N-02 scheduled for immediate correction. Keep PRs #12, #14, #16 and #18 as drafts. Update the shared handoff and proceed with Workbench 0.1.61.1 and Collector 0.7.3.1 following CONTROLLER_COMPLETION_SPEC.md in PR #18. Include the lifecycle corrections, registry hardening, mode/job models, single voltage advisory rule, VIDA SQL library migration, architecture tests, permanent Collector equivalence matrix and release-verifier negative tests. Collector changes should be tests and version metadata only. Adopt the default-off sidebar plan for 0.1.62, but do not implement the sidebar yet. Preserve protected service and transport code, emissions-clear logic, existing safety restrictions and legacy functionality. Do not implement the x86 worker, host journal, PySide6 migration or new vehicle operations.”

Implementation authority: PR #18 CONTROLLER_COMPLETION_SPEC §7, reproduction evidence scripts and ROADMAP_0611_0731. Only add sql-library to disconnected-only registry; search/audit cooperative cancellation, distinct refusal types, fixed per-kind errors, frozen allowlist, mode/job models, voltage advisory single source, A1–A7/transitive/clear-path tests, real-widget oracle, Collector matrix, verifier negatives. Defer connected-mode readers, research import, richer diagnostic models, D-10/11, sidebar and all protected tracks. Sidebar 0.1.62 default-off, separate acceptance. No implementation merged by this handoff. PRs #12/#14/#16/#18 remain drafts.

## Latest review candidate — 2026-12-12

Owner requested synchronization and work toward the optional sidebar without immediate Claude review (usage exhausted). Review branch `release/workbench-0.1.61.1-collector-0.7.3.1` from main `d76b445afb4433db228c327bf62ef0770b0aa9ee`. Independent review deferred, not claimed or waived. No merge or stable designation authorized by this synchronization. PRs #12/#14/#16/#18 remain drafts.

- Exact 446-file kit (252 Workbench, 159 Collector, 35 shared/tooling); 440 predecessor files match main, 30 changed (6 new), 416 unchanged, no deletions. Both standalone archives match kit and recorded SHA-256; publication builder check 26 shared and 17 protected. Changed-file VIN-like/serial/email heuristic scan no matches; not complete privacy proof. No raw logs/screenshots imported.
- N-01 pump isolation and rescheduling; N-02 terminal-state guarantee including unexpected worker termination; distinct registry refusals, frozen five-kind allowlist, cooperative SQL cancel, fixed per-kind errors, single voltage advisory rule, mode/job models and VoltageView observation. Only new offline workflow is read-only SQL library; existing connected-mode readers, ingest and vehicle executor untouched. Architecture guards include relative imports, 23-module transitive closure, two narrow grandfathered legacy read-only imports and pinned emissions-clear code. Collector runtime only version metadata; frozen 146-case equivalence matrix.
- Prior Linux final extracted tests 634/234, no skips, exit 0; tooling 33/33; 256 golden/160 real-widget states, 324 voltage, 23 registry tests; 146 Collector cases (41 built/105 refused); two identical builds; 272 Python files transitional grammar. Headless 614+20 skips/230+4 skips; missing/broken-Tk simulations 614+20 each; strict no display fails. Real Tk-free host and independent Tk9 review pending.
- Owner Windows Python 3.14.10, Tk9.0, SQLite3.50.4, build17763: WB x86 634 OK in 35.666s, DC x64 234 OK in 6.174s, both exit0/no skips; 146-case oracle printed. Preflights match, inspection only, HKCU advisory unchanged. Owner says GUI looks good and supplied eight screenshots showing light/dark startup, integrated resource and repair views, Collector task grouping, simulator/unknown indications. Screenshots do not prove all eight individual checklist interactions, cancellation/shutdown timing, launcher or memory; record appearance acceptance only unless separately confirmed. Separate shared-integrity output absent. No hardware validated.
- ZIP SHA-256: Workbench `1f3e7731c636ad4b4e27190c41bd7d337a045b654662b6d2c8dde9d6691bdea9`; Collector `2caebf9e330221a2f3ecc30fb1026939258f1a6db4f07d7e171fce16971482f0`.
- Next local development: optional sidebar 0.1.62 / 0.7.4 according to PR #18 SIDEBAR_INTEGRATION_SPEC; one Application, one existing notebook, no widget reparenting to unrelated containers, no second executor. Persistent mode/source and job indicators; original controls and all tasks retained; default legacy, disconnected/idle switching. Keep shell and hardening distinct, no stable release, new independent review when available. W-01/W-06/protected X-02 remain gated. No new vehicle operations, protected changes, x86 worker, host journal, PySide6, driver/registry/firmware changes or hardware trial.

## Previous review candidate — 2026-12-11 (historical record)

Owner requested GitHub synchronization and Claude review. Review branch `release/workbench-0.1.61-collector-0.7.3` from main `4d23f3ebc4a89487afaefda9cb6eb08fcd8105e0` (merged PR #15 plus owner approval handoff). No merge or stable release authorized by synchronization. PRs #12, #14 and #16 remain documentation-only drafts. All owner decisions below remain in force.

- Workbench 0.1.61 / Collector 0.7.3 are initial controller-increment candidates, not completion of the entire controller specification. 440 development-kit files (248 Workbench, 157 Collector, 35 shared/tooling), all 425 preceding kit blobs match main, 50 added/updated (15 new), 390 unchanged, zero deletions. Both standalone archives match kit sources and recorded SHA-256; manifests pass; publication builder check 26 shared files and 17 protected pins. Changed-file VIN-like/serial/email heuristic scan found no hits (not proof of privacy). No private evidence or driver changes.
- Prior Linux final extracted-archive tests: Python 3.13.5/Tk 8.6/Xvfb, Workbench 603/603 in 36.252s, Collector 230/230 in 8.242s, both exit 0 and zero skips; tooling 18/18 in 9.133s; 268 files transitional Python grammar; two identical builds. Headless compatibility 588 passed/15 skips and 226 passed/4 skips; strict default fails without display. Linux GUI smoke at 1366x768, all three themes and 100/150/200%, scrollable dialog, nested wheel/focus and binding cleanup. Real owner CachyOS broken-Tk not tested. No full suite rerun during synchronization.
- Owner Windows logs: Python 3.14.10, Tk 9.0, SQLite 3.50.4, Windows build 17763; Workbench x86 603 tests OK in 27.947s, Collector x64 230 tests OK in 6.285s, both EXIT_CODE=0 and no skips. Static runtime preflights match intended targets, inspection only, not hardware validated or live authorized; HKCU advisory unchanged. Manual Windows GUI/launcher, x86 memory measurement, separate shared-integrity output and hardware acceptance remain open. No exception to exit-code acceptance needed.
- D-01/03/04: theme-aware module tags, screen-clamped scrollable review dialog, toplevel focus reveal and nested wheel routing with cleanup. D-02/05: full verifier defaults to zero skips, explicit headless mode only known Tk-unavailable skips, prevalidate both archives and exact output inventory, isolate user site and APPDATA; additional mutation tests still pending. D-06 invalid shared-contract remediation; D-07 explicit finite numeric provenance and uncertainty, missing not LIVE; D-08 sequence gaps marked at observed sweep boundary, scaled timeline margins; D-09 original task order; D-12 explicit voltage advisory severity. D-10/11 remaining accessibility/theming deferred.
- Initial frozen presentation models, control-state extraction (256 golden combinations, source supplied separately for impossible session-absent combinations), Overview/Diagnostics/Transmission controllers. Models still contain legacy display tuples; report writers unchanged. Preserve clear-button expression, prepare_clear and both emissions-clear result branches exactly. Prior development compared these to accepted baseline. No controller authorization or new decoder.
- Offline registry: one worker, up to four queued jobs, generation/delivery gates, coalesced progress, cooperative cancellation, pruning and shutdown drain up to 3s, separate from vehicle executor. Only inert tuple inputs, allowlisted fault coverage, transmission dashboard, SQL search and definition audit; remaining synchronous actions intentionally retained pending read/write and connected-mode review. Main pump delivery, cancel offline work control, Connect disabled during active/pending jobs, legacy standalone OfflineJob path retained. Richer status/progress fields and complete architecture rules not yet implemented.
- Collector task controller extracts selection/launch plan/outcomes, delegates unchanged TASKS/build_args/validate_sql_launch. Prior source equivalence check passed and 32 default-input cases tested with fixed clock; prior 133-case matrix not yet reproduced for this release. Keep existing subprocess pipeline, confirmations, presets, legacy order and task semantics.
- Release SHA-256: Workbench `82d26ef1f9f36d36c54bf37c7fc7ea002112a6203a5bd840e798233c9662bc2f`; Collector `e24a51e5ec966009afada27fe8f9477894f0425f02c2afd53cffc217c93b9a26`.
- Next: independent review of D-series fixes, registry races/gates/result ownership/shutdown, controller equivalence, original emissions-clear logic, Collector 133-case matrix, strict/headless verifier and architecture rules. Proposed 0.1.61.1/0.7.3.1 controller completion/hardening increment before 0.1.62/0.7.4 shell; scope subject to review and explicit owner approval. No sidebar yet. W-01/W-06, protected X-02 and all service restrictions unchanged; no new vehicle operations, protected edits, host journal, x86 worker, PySide6, registry/firmware/driver changes or physical trials. Use synthetic fixtures only.

## Previous review candidate — 2026-12-11 (historical record)

Owner requested synchronization and independent Claude review. Review branch `release/workbench-0.1.60-collector-0.7.2` from main `781b6bf1cd54453e63505538706a95bb27985a18` (merged PR #13 plus owner approval handoff). Publish source only, no merge or stable release. PRs #12/#14 remain documentation-only drafts at their reviewed heads. Existing decisions below remain in force.

- Workbench 0.1.60 / Collector 0.7.2: 425 development-kit files (237 Workbench, 154 Collector, 34 shared/tooling); all 408 preceding kit blobs match main, 48 files added/updated, 377 unchanged, no deletions. The standalone archives match kit application files exactly, SHA-256 checksums and manifests pass, builder check reports 26 shared and 17 unchanged protected pins. Changed-file VIN/serial/email heuristic scan found no hits; this is not proof of privacy. No private logs or runtime data imported; driver unchanged.
- R59-01/02/04: reject unlisted application/canonical files, explicit cache exclusions, reject edited generated mirrors absent explicit discard flag, preserve permissions; reserved Windows names/trailing dots and case collisions refused; staged archive pair not published on second ZIP failure. New `tools/release/verify_build.py` checks hashes, contents and independent extracted-package tests. R59-03 missing/broken Tk and root-creation handling; R59-06 GUI launchers pause only on failure unless overridden. R59-05 graph hierarchy/gaps/theme redraw; R59-07 offline form keyboard and close/cancel polish. R59-08 job registry deferred.
- Shared `design_tokens.py`, `tk_design.py` and tests: light/dark/legacy-style palettes, named fonts and 100–200% scaling, metric-based row heights, measurement/status presentation, provenance origin/freshness/verification/availability. Legacy palette approximates old light appearance, not a separate engine; viewport scrolling preserves legacy controls at larger scale. Existing voltage validity and warnings preserved (zero invalid specifically for voltage; general measured zero distinct from missing). Collector grouping via category/task selectors, 32 primary tasks, eight groups and Transmission alias, All tasks (legacy); existing forms and arguments retained. No new operations.
- Prior Linux development Python 3.13.5/Tk 8.6/Xvfb: final extracted archives 589/589 Workbench (25.865s), 225/225 Collector (5.767s), exit 0; release tooling 15/15 (3.447s); reproducible ZIPs; 255 Python files parsed under transitional grammar. Missing/broken Tk simulations each 575 passed/14 skips before final minor theme polish; final graphical suite rerun. Manual Linux GUI smoke covered disconnected startup, themes, dark 150%, viewport, offline review, graph gaps and group switching. Actual CachyOS broken-Tk host unverified.
- Owner Windows build 17763, Python 3.14.10, Tk 9.0, SQLite 3.50.4: Workbench x86 589 tests OK (27.774s), explicit exit code absent; Collector x64 225 tests OK (6.517s), EXIT_CODE=0. Separate Collector file contains only exit 0, not Workbench proof. Both static preflights matched targets, inspection only, not hardware validated/live authorized, incomplete HKCU views unchanged. Offline regression passes accepted per prior standard; manual GUI/launcher, real x86 memory, Windows builder/shared-integrity results not established. No full suites rerun during publication; builder check repeated.
- Exact release SHA-256: Workbench `2ed4ec7e3f02fe9c62de8a50ba197efdd55c48dd1850e643fbc5cd02bec1f896`; Collector `af8af6b26b9b839f5d981f73f6623c36dc0548684f2dbdb98f2d26591129794f`.
- Next: independent review R59 corrections, inventory/verify-build and failure cases, provenance integrity, contrast and styling, scale/scroll access, graph gaps, Collector task mapping and legacy equivalence. Proposed 0.1.61/0.7.3: presentation-independent Overview/Diagnostics/Transmission controllers, immutable view models, offline-only application job registry and shutdown, Collector task controller, no Tk in domain logic; preserve legacy workflows. Shell later 0.1.62/0.7.4, workspace increments 0.1.63–64/0.7.5–6, stabilization 0.2.0/0.8.0. Review/design only until owner approves the next implementation scope.
- W-01/W-06, protected X-02, R2 and all existing service gates unchanged. No protected edits, new vehicle requests or operations, host journal, x86 adapter worker, native driver/registry/firmware changes, Qt migration or physical trials. Use synthetic fixtures and approved sanitized summaries.

## Previous review candidate — 2026-12-11 (historical record)

Owner requested GitHub synchronization and a Claude review prompt. Review branch `release/workbench-0.1.59-collector-0.7.1` from merged main `380e709f0f5f604b236e52c2d6afc24f3ec31fda` (0.1.57/0.6.9). Publish source only; no merge, stable tag, hardware trial, or new operation approval. PR #12 remains open/draft at `b462723`; retain its four design/review documents as references. Prior owner decisions below remain unchanged.

- Workbench 0.1.59 / Collector 0.7.1: Windows offline regression-accepted development candidates. Intervening 0.1.58/0.7.0 retained as release notes and validation records. All 408 development-kit files (232 Workbench, 147 Collector, 29 shared/release engineering) verified against the exact ZIP sources; 86 additions/updates, 322 unchanged, no deletions. All 364 baseline application files matched main. Driver 0.2.3 unchanged.
- 0.1.58/0.7.0: F-01 launcher pause and exit propagation (no args/failure, explicit opt-out); F-04 out-of-window export warning/retry; F-02 streamed bounded catalog with hash/count validation and offline background analysis; F-03 single evidence form/safe errors; F-05 theme-aware graph. Linux 582/216 passed, owner Windows 582/216 passed (29.159/6.307 s), exit 0 each. Manual launcher/GUI and real x86 memory acceptance pending. Generalized background processing, registry consolidation and permanent workspace still open.
- 0.1.59/0.7.1: canonical `shared_core/modules` and `shared_core/tests` (17 modules + 5 tests), generated compatibility copies and `tools/release/` builder. Runtime imports preserved; 22 shared files and 17 protected pins verified. Same-environment reproducibility tested; explicit inventory, check/sync/build, no private runtime data. Static import checks are direct-only, pins are not signatures, sync is not transactional across files; trusted checkout/no concurrent edits. Three divergent platform adapters stay distinct.
- Prior local Linux Python 3.13.5/Tk 8.6/Xvfb: source 582/216, standalone extracted ZIPs 582/216, release tooling 12/12; simulated missing-Tk Workbench 582 discovered, 571 passed, 11 skipped, no errors. Actual Tk-free host untested. Owner Windows build 17763 Python 3.14.10/Tk 9.0/SQLite 3.50.4: Workbench x86 582/582 in 27.765 s; Collector x64 216/216 in 6.325 s; both OK and EXIT_CODE=0, runtime target checks true, unchanged incomplete HKCU views. No Windows builder or manual GUI acceptance established. No regression tests rerun during publication; local builder check passed.
- Next: independently review cumulative 0.1.58/0.7.0 and 0.1.59/0.7.1, especially bounded streaming parity, cancellation/lifetime, launchers, skipped exports, release builder validation and fail-closed behavior, generated copies and missing-Tk coverage. Proposed 0.1.60/0.7.2: shared Tk/ttk tokens, accessible font fallback and text scaling, provenance labels, theme-aware graphs/tables and initial Collector task grouping. Controller separation before shell migration. No new dependency without approval.
- W-01/W-06, X-02 protected portion, R2 and current service gates remain open/unchanged. No protected service/transport edits, host journal, x86 adapter worker, new request or write paths, driver/registry/firmware changes, PySide6 migration or physical operations. Independent review and Windows GUI acceptance still pending. Use synthetic fixtures and approved sanitized summaries only.

## Historical baseline and status (PR #11, reviewed at `d24e96e`)

| Component | Version | Status |
|---|---|---|
| XC90 Workbench | 0.1.57 | Offline development candidate; Windows x86 regression accepted by owner |
| Diagnostic Data Collector | 0.6.9 | Offline development candidate; Windows x64 regression accepted by owner |
| Mongoose JLR for CachyOS | 0.2.3 | Experimental acceptance candidate, not stable/hardware-validated; gates A–E pending |

Windows 10 LTSC 2019 build 17763; Python 3.14 x86 for direct Mongoose Workbench, x64 for Collector/offline Workbench. Python 3.15 research only. Legacy Windows 7/Python 3.8 baseline `4841391` immutable. Native CachyOS separate track. PR #10 merged at `f7925205faa7881ff0c3c432335c955d3af7b962`; PR #12 remains draft at `b462723` (review/design reference only).

## Vehicle-operation restrictions (all in force)

- ECM clearing approval covers **development and synthetic-driver testing only** (generic and
  Volvo-specific ECM scope). Live activation, physical dry runs and trials, other modules, SRI
  reset, key programming, Linux writes and arbitrary commands each need a separate recorded approval.
- **The three manufacturer-specific live restrictions stay in place.** Each one alone blocks live use:
  1. `RELEASE_APPROVED = False` in `workbench/xc90/ecm_service_candidate.py`;
  2. the shipped `J2534` class does not declare the `ecm_manufacturer_clear` capability;
  3. the candidate refuses any non-injected (real) driver (`_injected_driver`).
- The existing generic emissions clear remains experimental, behind its own guard, and must not
  reach new backends.
- The 12.2–14.8 V service-operation voltage window must not be lowered.
- Not approved: live activation, interlock unlocking, service-registry initialization, firmware
  changes, physical vehicle testing, new vehicle transports, changes to the working VIDA
  installation. Replay and evidence tools stay read-only.
- History of the ECM candidate (66c43d8 → PR #2 removal → PR #4 restoration): see
  `HANDOFF_HISTORY.md`.

## Previous milestone: Workbench 0.1.58 / Collector 0.7.0

Owner approved Tk/ttk modernization, reliability and architectural consolidation. First scope: F-01 launcher pause/exit codes; F-04 skipped export warnings; F-02 bounded streaming catalog analysis and cancellable offline jobs; F-03 consolidated inputs/safe errors; F-05 theme-aware graphs; X-02 unprotected registry discovery only; explicit Tk-absent test skips. Stage changes separately; review and test. No changes to protected service/transport code, x86 worker, live operations or journal implementation. W-01/W-06 stay open. Design documents in draft PR #12; follow controllers before shell, shared source build and legacy fallback. No toolkit dependency migration.

### M1: offline Workbench on CachyOS

| Check | State (2026-12-08) |
|---|---|
| Review paths leave the research DB unchanged | Pass (0.1.46; reproduced by Claude) |
| GUI-open paths leave the DB unchanged | Partly re-verified: `maintenance.jobs` leaves the DB unchanged; `reliability` and `service_operations` still run `executescript(SCHEMA)` on open. Open |
| GUI starts offline under Xvfb | Pass on Python 3.14 (Tk 9.0); no files created |
| Tests skip cleanly without Tk | Simulated missing-Tk 0.1.59: 571 passed / 11 skipped; actual host pending |
| Per-user data under `$XDG_DATA_HOME/xc90-workbench` on Linux | Open |

## Open findings

See REVIEW_051_063.md and draft PR #12's REVIEW_057_069.md for detailed evidence.

| ID | Status |
|---|---|
| W-01, W-06 | Open; protected source/journal implementation not approved |
| X-01, W-02/W-03/W-04 | Resolved (21 shared files; runtime checks) |
| X-02 | Open; protected j2534.py untouched |
| W-05, C-02, R2 | Open; previous constraints unchanged |
| C-01/F-01 | Pause overcorrected; restore interactive behavior |
| F-02 | Synthetic 36 MiB catalog increased peak RSS by 576 MiB; streaming/off-thread priority |
| F-03/F-04/F-05 | Dialog chains, silent skipped exports, theme mismatch |
| A-01/A-02/A-04 | UI coupling, mirrored sources, UI-thread analysis |
| W-07/W-08, R4/R5, earlier finding 2 | Prior review disposition unchanged |

## Acceptance requirements for any manufacturer write operation

All must hold before a physical trial; none is waived by a closed gate:

1. Written owner approval of the exact module and operation, recorded under "Owner decisions".
2. Explicit capability declared only by the Windows `J2534` class and checked at class level;
   simulator, replay, Linux transports and attribute-copying fakes refused.
3. One constant frame per (module, operation) with expected ack, pending and negative
   replies. No arbitrary bytes; no imports of evidence matchers or replay code.
4. Two-phase prepare/execute:
   - fresh VIN and module identity;
   - before-state read;
   - audit flushed before arming;
   - 120 s expiry; one attempt per connection;
   - a shared service-write attempt flag across operation types (R3);
   - a persistent unresolved-operation interlock across connections and application
     restarts, cleared only by recorded independent diagnostic evidence (R1);
   - typed confirmation naming the module;
   - Stop before transmission reported as "not sent".
5. Engine off, speed zero, adapter and module voltage within 12.2–14.8 V.
6. One frame, no retries; bounded pending (count and deadline), provisional until validated by
   authorized acceptance testing (R2); unknown on Stop, timeout or driver error; post-read only
   after an acknowledgement, then verify engine OBD replies.
7. Synthetic-driver tests under 32-bit Python 3.14 on Windows 10/11 with Tk, retained output and
   exit code, including audit order (armed, then sent immediately after adapter acceptance, then
   finished) and interrupted runs.
8. Dry run (prepare only), then a single physical trial with the Collector capturing;
   Workbench's exchange matches VIDA's captured exchange byte for byte; a VIDA readout
   confirms the result.

Additional prerequisite before any live consideration: W-01 fixed, and the host-side journal
(W-06) able to detect snapshot rollback, with missing or inconsistent journal evidence failing
closed.

## Verified vs unverified

- Claude independently reproduced 572 Workbench / 208 Collector tests on Linux Python 3.14.6 with Tk 9.0/Xvfb. No-Tk Python 3.13: Workbench 512 run, 6 import errors; Collector 208 passed. Evidence helper 13 passed; driver 174 run, 168 passed, 6 skipped. Both manifests and 21 shared files verified; protected files unchanged; offline GUI startup passed.
- Owner Windows Python 3.14.10: Workbench x86 572/572 (24.263 s), Collector x64 208/208 (2.679 s); logs end OK. Explicit process exit codes absent; owner accepts logs for offline regression acceptance on 2026-12-11. Static preflights match target. No manual GUI/DPI, new physical acceptance, or x64 Workbench acceptance established.
- Prior development Linux Python 3.13.5 572/208 passed. No new tests run during merge. Earlier records in HANDOFF_HISTORY.md and REVIEW_051_063.md.
- Recorded diagnostic constraints: exact variants 17; two CEM fallbacks not exact. D904 candidate 49 C; five further decoders synthetic value tests. DA07 payload 16 bytes vs catalog 2; D912/E310/DF04 unresolved; all-ones ratios withheld; sweep-start not simultaneous. Unknown is not zero.

## Regression commands

Workbench: `(cd workbench && python3 -m unittest discover -s tests)` (572 with Tk); Collector: `(cd data-collector && python3 -m unittest discover)` (208). Windows use explicit `py -3.14-32` Workbench and `py -3.14-64` Collector; retain logs and exit codes on future runs. Driver/evidence commands in AGENTS.md. Do not report skipped tests as passed.

## Vehicle state notes (summary only; raw data private)

- ECM-U012087 recurs across recorded reports (present, absent, present). UEM-0004 was the only
  VIDA DTC after the Dec 1 clear; UEM is not covered by Workbench's post-drive comparison.
- Supply voltage in all three recent sessions fails the 12.2 V preflight (adapter about
  11.4–11.9 V, ECM about 11.7–12.0 V). Check at the battery posts with the charger on and off.
  Do not lower the guard.
- REM alarm-history times are module-clock days, not calendar dates.
- Dec 1 VIDA ECM clear timing (0.047 s, 1 pending) is one historical observation, not a limit.

## Open questions for the owner

W-01 protected-source approval, W-06 journal storage/implementation, VM snapshot policy, x86 worker implementation, PySide6 migration, J2534 timing changes and any physical trial remain separate decisions. CachyOS gates A–E and battery checks remain outstanding.

## Owner decisions

- **2026-12-11, owner:** “I approve merging PR #10, reconciling HANDOFF.md, accepting the existing Windows OK logs for offline regression acceptance, and merging PR #11 as development candidates. Keep PR #12 as a draft. Proceed with Workbench 0.1.58 and Collector 0.7.0 using the Tk/ttk modernization roadmap. Do not modify protected service or transport code, implement the x86 worker, or enable new vehicle operations.”

- **2026-12-08, owner (on Claude's 0.1.51 / 0.6.3 review):**
  1. Workbench 0.1.51 remains a development candidate with a CONDITIONAL GO for further
     development. Collector 0.6.3 receives a GO for further development. The CachyOS driver
     remains an experimental acceptance candidate.
  2. Prioritize W-01, runtime preflight corrections, shared-module verification and launcher
     reliability for Workbench 0.1.52 and Collector 0.6.4.
  3. Preserve every existing vehicle-operation restriction. No live activation, interlock
     unlocking, registry initialization, firmware changes or physical vehicle testing is approved.
  4. ChatGPT will be responsible for the W-01 implementation and initial runtime corrections after
     the owner separately approves that source work. The project rule requiring approval before
     modifying `active_service.py` remains in force.
  5. Approved: architectural research and documentation for a host-side service-operation journal
     that can detect VirtualBox snapshot rollback. Missing or inconsistent journal evidence must
     eventually cause service operations to fail closed. Not approved yet: implementing the journal,
     choosing a permanent storage location, or modifying VirtualBox settings.
  6. Approved: design research for an isolated 32-bit J2534 worker supporting a future 64-bit
     Workbench — documentation and threat modeling only, not implementation or activation of a new
     transport.
  7. PySide6 is the preferred future GUI framework, subject to verification of Python 3.14 x64 and
     Windows 10 Enterprise LTSC 2019 compatibility and licensing requirements.
  8. Preserve Windows 7 legacy support at the existing immutable baseline (`4841391`) and continue
     native CachyOS development as a separate track.
  9. Retain the verified review results, distinguish actual test passes from skipped tests, and
     state clearly that Windows and hardware acceptance remain outstanding.
  10. Consolidate the active handoff without losing previous owner approvals, unresolved safety
      findings or historical evidence references (done: `HANDOFF_HISTORY.md`).

The following earlier decisions are carried verbatim from the archived handoff:

- 2026-12-07, owner: "update the shared handoff directions and work towards the next versions of workbench and data collector" after reporting successful baseline offline tests. Adopt modern Windows 10/11 and Python 3.14 x86/x64 per verified environment; no additional vehicle write, service registry initialization/unlock, hardware trial, new backend or firmware approval implied.

- Owner: "I approve merging PR #5 into main as Mongoose JLR CachyOS v0.2.3, an experimental acceptance candidate. Do not publish it as stable or hardware-validated. Record the remaining worker-step validation observation for v0.3.1. Proceed with preparing native CachyOS and adapter-only acceptance." Executed merge `542e832`. Acceptance preparation only by ChatGPT; actual testing belongs to the owner. No firmware changes, vehicle operations, new protocols, automatic recovery, or stable publication authorized.

- 2026-12-03 (CachyOS driver): approved the FU-1 production integration (Claude's F1–F3 and the
  lower-severity corrections), O_PATH busy-drill design and hardware-independent testing, and v0.2.3
  candidate packaging, with push to `feature/mongoose-v0.2.3-acceptance` and a draft PR. No merge,
  stable release, `core.py` change, upstream change, new protocol, simulated adapter, hardware or vehicle
  work, firmware change or automatic recovery.

- 2026-12-02, owner: "I approve merging PR #3 into main as Mongoose JLR CachyOS v0.2.2, an experimental development release. Do not publish it as hardware-validated or stable. Proceed with preparing v0.2.3 Native CachyOS and Adapter Acceptance." Executed merge `ff606a5`; no stable release, vehicle operation or firmware change authorized.

- 2026-12-02 (CachyOS driver, ChatGPT final review of `eb612c6`): **CONDITIONAL GO** for 0.2.2 as a
  development baseline only.
  - GPT-MJ-01..05 accepted through source review; the multi-Volvo architecture is accepted in principle.
  - Reconcile PR #3 with main by a normal merge (no force-push, no merge of the PR, no release).
  - FU-1 to FU-5 are deferred to later milestones.
  - The registry must keep implementation status, evidence provenance, hardware validation and
    live-operation authorization separate.
  - The XC90 stays the primary physical reference.
  - Merging PR #3 needs ChatGPT's verification of the reconciliation and then the owner's authorization.

- 2026-12-02 (CachyOS driver, after ChatGPT's PR #3 review):
  - approved the GPT-MJ-01..05 corrections, including `core.py`;
  - kept the split package and standard site-packages with documented rebuilds; **no strict Python
    upper-bound dependency**;
  - v0.3.0 uses `-devtools` and upstream's harness, with the runner enforcing the adapter-only allowlist;
  - comparison differences are observed discrepancies, not automatic defects;
  - the driver is general-purpose with a separate Volvo layer: P2 primary; P1, P3, P80, SPA and CMA are
    research targets only;
  - roadmap revised (`LINUX_NATIVE.md`); no merge, no release, no vehicle testing.

- 2026-12-02 (CachyOS driver): approved pushing `claude/gifted-dirac-74nn8r`; approved the MJ-01 change
  to `cachyos-driver/mongoose_j2534/core.py`; retained MJ-02/MJ-03; default package without transmit tools
  or auto-restarting root services; 0.2.2 as a development release only; draft PR, no merge. No physical
  or vehicle testing authorized in that session; never update adapter firmware because a version differs.

- 2026-12-03, owner: plan Workbench 0.1.50 / Collector 0.6.2 as above. Preserve the existing
  authorization for development and synthetic testing only. Keep all three
  manufacturer-specific live restrictions. No live clearing, voltage-requirement changes or
  additional modules. Windows acceptance and physical-testing requirements remain. The Dec 1
  ECM timing (0.047 s, 1 pending) is historical evidence only; keep conservative provisional
  bounds.

- 2026-12-01: raw scans, screenshots and exports stay out of git.
- Earlier restriction: no new vehicle-write development was approved; VIDA clearing captures
  were evidence only.
- 2026-12-02: earlier choice (b): remove the ECM-only candidate through PR #2 and preserve it
  at `66c43d8`. The removal remains the clean starting baseline.
- 2026-12-02: subsequent explicit owner approval (supersedes choice (b) for development only):

  > I approve development of generic and Volvo-specific ECM DTC clearing in Workbench, including restoration and correction of the ECM candidate, implementation of Claude's review findings, and synthetic-driver testing.
  > Keep the new manufacturer-specific live activation gate closed until independent review and Windows acceptance testing are completed.
  > Physical vehicle testing and expansion to additional control modules will require separate approval.
  > Record this decision in HANDOFF.md.

  The approved scope is source development and synthetic tests, not hardware transmission.
  Keep the new live gate closed; do not grant a shipping ECM capability or expose a live
  UI/CLI route. Maintain the existing voltage safeguard, privacy rules and read-only replay.
  Independent review and Windows acceptance are prerequisites, not automatic authorization.

## Recently done

- 2026-12-11, ChatGPT: imported 0.1.58/0.7.0 and 0.1.59/0.7.1 in one review branch, including canonical shared source and release tooling; verified source hashes and retained Windows exit-code acceptance. No merge approval in this request.

- 2026-12-11, ChatGPT: PR #10 merged; reconcile PR #11 with consolidated handoff; preserve previous approvals verbatim; owner accepted Windows OK logs. PR #12 remains draft. No application change in reconciliation.

- 2026-12-08, Claude: independent review of Workbench 0.1.51 / Collector 0.6.3 / driver 0.2.3 at
  `1dcc5a7` (`REVIEW_051_063.md`); consolidated this handoff (history archived). Documentation only.
- 2026-12-07, ChatGPT: PR #9 — Workbench 0.1.51 / Collector 0.6.3 Windows runtime migration
  candidates (merged `1dcc5a7`).
- 2026-12-07, ChatGPT: PR #8 — Windows 10/11 and Python 3.14 development baseline (merged `9901155`).
- 2026-12-05, ChatGPT: PR #7 — Workbench 0.1.50 / Collector 0.6.2 persistent service safety (merged
  `4841391`, the Windows 7 legacy baseline).
- 2026-12-03, Claude: PR #6 — 0.1.49 review (C1–C5 fixed; R1–R5), ECM timing evidence, 0.1.50 plan.
- 2026-12-03, ChatGPT: PR #5 merged — CachyOS driver 0.2.3 acceptance candidate (`542e832`).
- Earlier entries (PRs #1–#4, driver 0.2.2, FU-1, Codex imports, Dec 1 capture): `HANDOFF_HISTORY.md`.

## Next suggested steps

1. Review the stacked reliability candidate; no merge without explicit owner approval.
2. Preserve accepted offline regression evidence; do not repeat completed tests merely for sync.
3. Complete manual usability checks, Windows integrity output and independent review; plan visual-only 0.1.62.2/0.7.4.2 after owner approval.
4. Keep separate isolated GUI acceptance for future Windows candidates; no bulk discovery.
5. Protected service work, journal/worker, toolkit migration and physical trials require separate approvals.
