# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

Consolidated 2026-12-08. The full previous handoff (main `1dcc5a7`), including the 0.1.48 and
0.1.49 reviews, detailed "Recently done" entries and earlier verification records, is archived
verbatim in [`HANDOFF_HISTORY.md`](HANDOFF_HISTORY.md). Owner decisions from it are carried
below unchanged and remain in force.

## Documents

| Document | Contents |
|---|---|
| [`REVIEW_051_063.md`](REVIEW_051_063.md) | Claude's independent review of Workbench 0.1.51 / Collector 0.6.3 / driver 0.2.3 (current findings, verified results, Windows checklist, roadmap) |
| [`REVIEW_050_062.md`](REVIEW_050_062.md) | ChatGPT's 0.1.50 / 0.6.2 persistent-safety handoff |
| [`HANDOFF_HISTORY.md`](HANDOFF_HISTORY.md) | Archived handoff through PR #9, earlier reviews (C1–C5, R1–R5) |
| [`LINUX_NATIVE.md`](LINUX_NATIVE.md) | Native CachyOS plan, capability matrix, driver roadmap, FU-6 |
| `cachyos-driver/review/` | Driver acceptance gates, owner quickstart, design documents |

## Current baseline and status (`main` at `1dcc5a7`, PR #9)

| Component | Version | Status |
|---|---|---|
| XC90 Workbench | 0.1.51 | **Development candidate. CONDITIONAL GO for further development** (fix W-01 first). Windows acceptance outstanding |
| Diagnostic Data Collector | 0.6.3 | **Development candidate. GO for further development.** Windows acceptance outstanding |
| Mongoose JLR for CachyOS | 0.2.3 | **Experimental acceptance candidate.** Not stable or hardware-validated; owner gates A–E pending; FU-6 deferred to 0.3.1 |

- Windows target: Windows 10 Enterprise LTSC 2019 x64 (build 17763) VirtualBox VM on CachyOS;
  Python 3.14 x86 for direct Mongoose Workbench (the installed `monpj432.dll` is x86, PE `014C`),
  Python 3.14 x64 for Collector and offline Workbench. Python 3.15 is research only.
- **Windows 7 / Python 3.8 legacy support is preserved at the immutable baseline `4841391`**
  (0.1.50 / 0.6.2). Do not edit it.
- Native CachyOS development continues as a separate track (`LINUX_NATIVE.md`).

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

## Current milestone: Workbench 0.1.52 / Collector 0.6.4

Priorities (owner, 2026-12-08), in order:

1. **W-01** — generic clear leaves a permanent false "unresolved" lock when post-reservation
   checks fail (`active_service.py:135-138`). Assigned to ChatGPT **after separate owner approval
   of the source work**; `active_service.py` still requires approval before modification.
2. **Runtime preflight corrections** — W-02 (offline x86), W-03 (partial registry enumeration),
   W-04 (WOW64 redirection reporting). ChatGPT, after the same approval.
3. **Shared-module verification** — X-01 sync test; X-02 single registry-discovery module.
4. **Launcher reliability** — C-01 (pause only on failure), exit-code propagation checks.

Acceptance for 0.1.52 / 0.6.4: synthetic W-01 tests at every post-reservation step (registry
`not sent`, `finished` event, zero transmissions); sync test green; Linux 3.13 / 3.14 suites
pass; three live restrictions unchanged; **logged** Windows runs (output files and exit codes).

### M1: offline Workbench on CachyOS

| Check | State (2026-12-08) |
|---|---|
| Review paths leave the research DB unchanged | Pass (0.1.46; reproduced by Claude) |
| GUI-open paths leave the DB unchanged | Partly re-verified: `maintenance.jobs` leaves the DB unchanged; `reliability` and `service_operations` still run `executescript(SCHEMA)` on open. Open |
| GUI starts offline under Xvfb | Pass on Python 3.14 (Tk 9.0); no files created |
| Tests skip cleanly without Tk | Open: 6 Tk-only import errors on 3.13 without Tk |
| Per-user data under `$XDG_DATA_HOME/xc90-workbench` on Linux | Open |

## Open findings

Details and reproduction steps: `REVIEW_051_063.md`.

| ID | Severity | Summary | Status |
|---|---|---|---|
| W-01 | Medium | Generic post-reservation checks outside `try` → permanent false "unresolved" lock (reproduced, synthetic) | Open; 0.1.52 priority 1 |
| W-06 | Medium | VM snapshot / backup restore removes unresolved registry entries; host I/O cache durability | Open; journal design research approved |
| X-01 | Medium | No automated shared-module consistency test | Open; 0.1.52 |
| W-02, W-03, W-04 | Low | Runtime preflight corrections | Open; 0.1.52 |
| X-02 | Low | Three registry-discovery implementations | Open; 0.1.52 |
| W-05 | Low | Clear button doesn't reflect a missing registry | Open |
| C-01 | Low | Collector launchers always pause | Open; 0.6.4 |
| C-02 | Low | Collector screenshot under display scaling (unverified) | Open |
| W-07, W-08 | Info | Unsalted VIN hashes; launcher-only interpreter policy | Noted |
| R2 | Medium | 5 s deadline / 8 pending are provisional (one VIDA observation: 0.047 s, 1 pending) | Open; evidence list in review |
| R4, R5 | Low/Info | Deadline-edge reply discarded; per-object lock | Accepted |
| Earlier finding 2 | Info | ~109 ms replies mostly the 100 ms J2534 read timeout | Owner decision pending (not required now) |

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

- **Claude, 2026-12-08, `1dcc5a7`, Linux (actual runs, not adjusted):**
  - Workbench: **486 passed** on Python 3.14.6 and 3.15.0b4 (Tk 9.0, Xvfb); on 3.13.18 without Tk,
    426 run with **6 errors** (all missing `tkinter`).
  - Collector: **106 passed** on 3.13, 3.14 and 3.15. Evidence helper: 13 passed on each.
  - CachyOS driver: 174 run, **168 passed, 6 skipped** (5 need `MONGOOSE_TEST_LIBRARY`, 1 needs
    `bsdtar`).
  - No warnings under `-W default`; manifests verify; Python 3.8 grammar passes; 13 shared modules
    identical (3 intentionally diverged); offline GUI starts; interlock `status` refuses without
    creating a file; preflight imports only the standard library; live restrictions and replay
    allowlists unchanged.
- **Owner-reported, not logged:** 0.1.50 / 0.6.2 suites passed on the Windows 10 VM (console
  output lost in a VM crash).
- **Outstanding:** Windows acceptance of 0.1.51 / 0.6.3 (32-bit and 64-bit Python 3.14, launchers,
  real registry, DLL loading, Tk on Windows, GUI at VM scaling); CachyOS native build and
  adapter-only gates; any adapter or vehicle behaviour; real J2534 timing (R2).
- Earlier verification records: `HANDOFF_HISTORY.md`.

## Regression test counts and standard commands

| Suite | Command (from repo root) | Expected on 0.1.51 / 0.6.3 |
|---|---|---|
| Workbench, with Tk | `(cd workbench && python3 -m unittest discover -s tests)` | 486 passed |
| Workbench, no Tk | same | 426 run, 6 errors (`No module named 'tkinter'`) |
| Workbench, Windows | `py -3.14-32 -m unittest discover -s tests` (also `-3.14-64`) in `workbench\` | 486 passed; not yet logged on Windows |
| Collector | `(cd data-collector && python3 -m unittest discover)`; Windows `py -3.14-64 …` | 106 passed |
| CachyOS driver | `(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance)` | 174 run, 168 passed, 6 skipped |
| Evidence helper | `(cd tools/evidence && python3 -m unittest -v test_xc90_evidence)` | 13 passed |

Without Tk, five Workbench modules (65 tests) fail to import and count as one error each; never
report an adjusted total as a pass. Always state the interpreter, architecture and whether Tk was
present. Regression fixtures stay synthetic-only (format-valid synthetic VINs such as
`YV1TEST0000000001`). Windows checklist: `REVIEW_051_063.md` §8.

## Vehicle state notes (summary only; raw data private)

- ECM-U012087 recurs across recorded reports (present, absent, present). UEM-0004 was the only
  VIDA DTC after the Dec 1 clear; UEM is not covered by Workbench's post-drive comparison.
- Supply voltage in all three recent sessions fails the 12.2 V preflight (adapter about
  11.4–11.9 V, ECM about 11.7–12.0 V). Check at the battery posts with the charger on and off.
  Do not lower the guard.
- REM alarm-history times are module-clock days, not calendar dates.
- Dec 1 VIDA ECM clear timing (0.047 s, 1 pending) is one historical observation, not a limit.

## Open questions for the owner

1. **Source work for 0.1.52 / 0.6.4:** approve ChatGPT's W-01 and runtime-correction source changes
   (required before `active_service.py` is modified).
2. **CachyOS driver:** run gates A–C per `cachyos-driver/review/V0.2.3-OWNER-QUICKSTART.md`, then
   gate D (USB only, OBD disconnected) with manual worker-step checks; gate E sign-off pending.
3. **Host journal (W-06):** permanent storage location and VirtualBox settings — decide later,
   after the design research.
4. **x86 J2534 worker:** implementation or activation of a new transport needs a separate approval.
5. **VM snapshot policy** around any future service operation.
6. Approve changing the J2534 read strategy (finding 2)? Not required now.
7. R2 bounds stay provisional; revisit only with evidence from separately authorized acceptance.

## Owner decisions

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

## Next suggested steps (in order)

1. Owner: Windows acceptance of 0.1.51 / 0.6.3 with logged output and exit codes
   (`REVIEW_051_063.md` §8).
2. Owner: decide on the 0.1.52 / 0.6.4 source work; then ChatGPT implements W-01 and the runtime
   corrections; Claude reviews independently. Shared-module verification and launcher fixes follow,
   sequenced so two assistants don't edit the same files at once.
3. Claude (approved research): host-side journal design (W-06) and x86 J2534 worker design with
   threat model — documentation only.
4. Owner: CachyOS driver gates A–E; battery and supply checks.
5. Later, each needing its own recorded approval: journal implementation, worker implementation,
   resolution procedure, activation, dry run, physical trial. No physical operation is approved by
   this handoff.
6. M1 completion, passive CANExplorer-compatible export, Collector log rotation and export
   association, and read-only Volvo diagnostics remain on the roadmap (`REVIEW_051_063.md` §7).
