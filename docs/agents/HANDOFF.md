# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

## Current milestone — 2026-12-11 (supersedes older version/status entries below)

Owner requested publication of the exact Workbench 0.1.57 and Collector 0.6.9 source, plus independent Claude code review and GUI redesign suggestions. Review branch: `release/workbench-0.1.57-collector-0.6.9`, based on main `1dcc5a7197d3b062bc5fc62c8bfc9987ae2f3436` (0.1.51/0.6.3). Main is not merged by this publication; existing documentation review PR #10 remains separate and unchanged. Historical notes below are retained.

- Both release ZIP manifests verified before import. All 364 application files compared by Git blob identity (223 Workbench, 141 Collector; 92 changed, 272 unchanged; no application deletions). No extra private captures, VINs, serials, SQL dumps, personal database or private analysis JSON added. CachyOS driver stays 0.2.3, experimental acceptance candidate, not hardware validated.
- Prior local Linux Python 3.13.5 regression: 572 Workbench and 208 Collector passed; 21 shared files verified in development. Owner supplied Windows 10 LTSC build 17763 Python 3.14.10 x86 Workbench 572/572 in 24.263s and x64 Collector 208/208 in 2.679s, both unittest OK. Exit codes not supplied; PowerShell NativeCommandError is consistent with unittest stderr redirection. Both static preflights match target, Tk 9.0 / SQLite 3.50.4; known incomplete HKCU registry views remain. No new test execution during publication. Offline Windows regression acceptance only; manual GUI/DPI and physical acceptance of these releases pending.
- Accumulated changes: runtime/launcher and shared integrity, transport acceptance summaries, export discovery and historical archive verification, offline Volvo fault coverage and exact/fallback/near-match variant evidence, SQL-backed descriptions and freeze-frame correlation, identity-gated transmission candidates, retained-run deduplication and timeline graphs, Collector timestamp/path hotfix. See component release notes 052–057 and 064–069.
- Latest evidence constraints: 17 exact variant matches; CEM fallback identities unresolved. D904 candidate 49 C, five further catalog-qualified TCM decoders tested with synthetic values, no qualifying timed runs in Dec 8 export. DA07 representative response payload is 16 bytes versus 2-byte catalog field; do not guess offset. DA00/DA40 all-ones withheld; D912/E310/DF04 unresolved. Sweep-start elapsed time does not establish individual response time or simultaneity. Unknown is not zero. No new live request/write allowlists or service interlock changes.
- Owner has asked for **review and design recommendations**, not implementation, merge, stable release, hardware trial, activation, or dependency migration. Preserve all active service interlocks, W-01/W-06 and three manufacturer-specific restrictions. No new DTC clears, service resets, key programming, raw transmit, firmware/registry changes, or Linux transport bridge. Use synthetic data and approved sanitized summaries only; no private evidence uploads.
- Next proposed milestone: Workbench 0.1.58 / Collector 0.7.0, consolidation and usability. Independently review cumulative changes relative to main; reproduce test suites in a detached or separate review checkout, inspect GUI with synthetic/recorded fixtures, produce prioritized defects and GUI architecture/wireframes, and propose small implementation PRs. Keep Tk/ttk and current runtime requirements as baseline; any alternative toolkit is design-only until dependencies/32-bit support and migration tradeoffs are verified and separately approved. Reconcile existing PR #10 findings without modifying or merging it. Review notes should distinguish verified observations from proposals.

## Historical platform decision and application milestone (2026-12-07)

Owner requests modernizing both applications and updating shared directions. Verified from owner console output: Windows 10 Enterprise LTSC 2019 x64 build 17763; Python 3.14.10 x86 and x64; Tk imports and SQLite 3.50.4; Python 3.15 x64 also installed. VIDA 2014D, J2534 Toolbox and USB passthrough are owner-reported working. Registered Mongoose DLL PE `014C` is x86; no x64 Mongoose registry entry. Keep the vendor installation, firmware, and VIDA intact. Target Python 3.14 x86 direct Workbench; x64 offline CLI/tests and Collector. Python 3.15 optional, not accepted. Windows 7/Python 3.8 legacy reference is immutable main commit `4841391` (PR #7); source grammar remains conservative during initial migration. Linux offline tests remain supported on 3.13. No bridge or Qt migration in the first runtime PR.

Owner reported both baseline 0.1.50 / 0.6.2 suites passing on the new VM; console output lost during a VM crash while copying. Counts and exact exit codes were not retained, so classify as owner-reported passes, not independent Windows acceptance logs. For next runs save test output to local files and capture `$LASTEXITCODE`; transfer via shared folder. Cause of VM crash unverified.

Published source review candidates on `release/workbench-0.1.51-collector-0.6.3`: **Workbench 0.1.51 / Collector 0.6.3**. First focused change: explicit Python 3.14 x86/x64 launchers, static registry/PE/runtime preflight, current launch docs, synthetic regression tests. Local development result: 486 Workbench tests and 106 Collector tests (Linux Python 3.13.5, Tk/Xvfb for Workbench); 184 Python files parsed with transitional 3.8 grammar. Windows launcher execution and new candidate acceptance still pending. The 34 changed application blobs and both component manifests match the verified local release ZIPs exactly; 336 other tracked files were unchanged before this metadata update. The source review PR remains separate from merged documentation PR #8. No regression suite was rerun during publication. No new adapter communication, driver or firmware changes, SQL modifications, permissions, service activation or unlock. CANExplorer passive export, GUI refresh and subprocess driver bridge remain separately reviewed later milestones.

## ECM clearing: current state (history through PR #7)

- History:
  - `66c43d8` (0.1.48) added an ECM candidate without approval;
  - PR #2 removed it (owner choice (b)) and recorded the later development-only approval;
  - PR #4 (`6725dfb`, Workbench 0.1.49 / Collector 0.6.1) restored and corrected it for
    synthetic development.
- The approval covers **development and synthetic-driver testing only**. Live activation,
  physical dry runs and trials, other modules, SRI reset, key programming, Linux writes and
  arbitrary commands each need a separate recorded approval.
- **The three manufacturer-specific live restrictions stay in place.** Each one alone blocks
  live use:
  1. `RELEASE_APPROVED = False` in `workbench/xc90/ecm_service_candidate.py`;
  2. the shipped `J2534` class does not declare the `ecm_manufacturer_clear` capability;
  3. the candidate refuses any non-injected (real) driver (`_injected_driver`), so activation
     requires a source change, not a setting.
- The existing generic emissions clear remains experimental, behind its own guard.
- The 12.2–14.8 V development voltage window is unchanged and must not be lowered.

## Current milestones

**M1: offline Workbench on CachyOS** (see `LINUX_NATIVE.md`).

| M1 acceptance check | State |
|---|---|
| Review paths (search, library, audit, theme read) leave the research DB unchanged | Pass (0.1.46; reproduced by Claude) |
| GUI tabs leave the DB unchanged when opened | Reported addressed in 0.1.47/0.1.48; not yet re-verified by Claude |
| Test suites pass on CachyOS with `tk`; GUI tests skip cleanly without Tk | Open: 6 Tk-only import errors without Tk |
| GUI starts under `xvfb-run` with no adapter; replay and synthetic import work | Codex reports a Linux Tk/Xvfb smoke of new viewers; full GUI not certified |
| Per-user data under `$XDG_DATA_HOME/xc90-workbench` on Linux | Open |

**Generic and Volvo-specific ECM DTC clearing: development approved; live activation held.**
Workbench 0.1.50 / Collector 0.6.2 are on main via PR #7 at `4841391`. Claude independently reviewed 0.1.49 (C1–C5); R1/R3 implemented in 0.1.50, pending independent review and resolution design. R2 remains provisional. The owner-reported new-VM baseline regression passes are not approval for live testing. All three restrictions remain in place; see `REVIEW_050_062.md` and component release notes.

## Current component versions (application main baseline `4841391`, PR #7)

| Component | Version | Status |
|---|---|---|
| XC90 Workbench | 0.1.51 candidate | Linux 486 tests reported at development; new Windows acceptance and review pending; main baseline 0.1.50 until merge |
| Diagnostic Data Collector | 0.6.3 candidate | Linux 106 tests reported at development; new Windows acceptance and review pending; main baseline 0.6.2 until merge |
| Mongoose JLR for CachyOS | **0.2.3 acceptance candidate** on main | PR #5 merged with owner approval; FU-1 and GPT-FU1-01..04 accepted through independent source review; container software tests reported by Claude. Native CachyOS and USB-only hardware acceptance pending. Not stable or hardware-validated |

## Recently done

- 2026-12-07, ChatGPT: imported exact 0.1.51/0.6.3 application release source on a review branch from `9901155` after verifying both archive manifests and 34 changed Git blob IDs. Updated version metadata and handoff only outside component trees. Owner requested source publication, not merge or hardware/vehicle testing. No new test execution or activation approval.

- 2026-12-07, ChatGPT: reconciled Claude's documentation PR #6 with merged PR #7; updated platform rules and legacy reference. 0.1.51 / 0.6.3 local migration candidates tested offline; no new source imported with these docs. Preserve review and all owner safety decisions.
- 2026-12-05, ChatGPT: PR #7 merged on explicit owner instruction, merge commit `4841391`. Verified source blobs and three closed manufacturer-specific gates; no independent approval/hosted CI, no new hardware testing.

- 2026-12-03, Claude: independent review of Workbench 0.1.49 / Collector 0.6.1 on `main`
  (`6725dfb`, current `c11c9f3`). C1–C5 fixed; no false-success path found; findings R1–R5
  below. Documentation only; no application code changed.
- 2026-12-03, ChatGPT: ran Collector 0.6.1's passive manufacturer-service analyzer on the
  original Dec 1 VIDA clearing capture. VIDA's ECM clear: `elapsed_s` 0.047, `pending_count` 1.
  One historical operation; not a validated limit (see the review section).

- ChatGPT: verified PR #5 at `eacd62b936567a3ffe118b51f68f1b4675350ab4`, accepted the four final corrections through source review, then merged with the owner's explicit approval at `542e832429015c381fcfcf0b96fd0a6e9acccdbc`. No tag or release published. Prepared `cachyos-driver/review/V0.2.3-OWNER-QUICKSTART.md` for gates A–D, separate reviewed checkout and private evidence; all actual host/adapter testing remains pending. Recorded FU-6 (strict worker operational-step schema and consistency) for 0.3.1 in `LINUX_NATIVE.md`. Manually verify each cycle's operation list and cleanup in gate E until fixed. No new runtime/packaging/vehicle code, tests, hardware operations, firmware or live vehicle approval.

- 2026-12-03, Claude: **GPT-FU1-01..04 acceptance-review corrections** on `feature/mongoose-v0.2.3-acceptance`
  (PR #5; implementation `99261a2`, docs follow; version stays 0.2.3; not merged).
  - FU1-01: README step 2 runs the verifier from the reviewed checkout and fails closed (digest format,
    `git diff`, printed `step2-exit`). The digest is checked before bsdtar starts, there is a verifier
    self-check, and exit codes are 0/1/2/3.
  - FU1-02: the parent passes its fingerprint to each worker, which refuses before load and open on a
    change; the parent re-checks the file between cycles.
  - FU1-03: health schema 3 with an `acceptance` block (environment / provenance / operation / outcome /
    passed); exit code and `ok` equal `passed`; `bench --expect-refusal busy`.
  - FU1-04: strict `validate_report` that never raises.
  - Verified here (Ubuntu container):
    - 174 driver tests; 15/15 mutants caught; ASan+UBSan;
    - reproducible tarball; makepkg of all three packages;
    - throwaway install and removal;
    - real-tool E2E: step 2 positive plus 4 fail-closed cases; SDK and health outcomes; negatives.
    The repo suites equal main's. Not run: CachyOS, adapter, vehicle. Details: `cachyos-driver/TEST-RESULTS.txt`.
- 2026-12-03, Claude: **FU-1 production integration → CachyOS tooling 0.2.3 acceptance candidate** on
  `feature/mongoose-v0.2.3-acceptance` (implementation `fd68ec4`; docs follow; draft PR opened, not merged).
  - `mongoose_j2534/provenance.py` implements F1–F3 and F4–F12: a reference from the retained makepkg
    archive plus the build-time digest (never computed); exact archive members; bounded tools; SDK
    source, bytecode and entry-point integrity; stray-artifact rejection; `/proc/self/maps` identity
    after load, before open and after close; redacted reports.
  - `mongoose-health report|bench` and `mongoose-sdk exports|probe` gain `--package`/`--package-sha256`
    acceptance mode: no load on a pre-load failure, no open on a post-load failure, and a failure after
    close fails the run. The parent validates every worker report.
  - The README busy-port drill now uses an O_PATH holder (screen removed); its USB behaviour is unverified.
  - Verified in an Ubuntu container: 149 driver tests (5 native skips without a library), upstream builds,
    `makepkg -C` of all three packages, throwaway install and removal, and real-tool end-to-end runs on an
    installed 0.2.3 package (positive and 11 negative scenarios). The repo suites equal main's.
  - **Not verified:** CachyOS, adapter (gates C–D), vehicle. `core.py`, the upstream pin, Workbench and the
    Collector are unchanged. See `cachyos-driver/CLAUDE_HANDOFF_MONGOOSE_JLR.md` and `TEST-RESULTS.txt`.

- 2026-12-02, ChatGPT: accepted Claude's independent FU-1 prototype review (reported 16/16 tests, real bsdtar 3.7.2/zstd archive extraction and pacman 6.0.2 ownership scenarios in a disposable environment; no CachyOS or hardware runs). Updated `cachyos-driver/review/V0.2.3-ACCEPTANCE.md` with F1 SDK integrity, F2 mapped device/inode verification, F3 independent build-time pin, fail-closed shell checks, and O_PATH-only holder-drill candidate. Gate B shell changes have not been run against real tools here. All findings are to be implemented in one focused integration change; propose Claude perform it in its verified build environment upon owner instruction, then ChatGPT independently reviews. Prototype remains unintegrated, package version 0.2.2; no SDK or native transport code changes in this documentation update. No hardware or vehicle approval, firmware changes, new protocol work or stable publication.

- 2026-12-02, ChatGPT: accepted Claude's four FU-1 review notes. Offline provenance prototype and 16 passing synthetic-file tests are in `cachyos-driver/review/proposed/` with `FU1-REVIEW.md`; checked Git blob IDs against tested local files. **Not integrated or packaged**. Direct clone DNS, bsdtar/pacman/makepkg unavailable here; no native or hardware tests run. Next: independent prototype review, then health/SDK integration before and after load, README busy-port correction, tarball/checksum rebuild and full regression on a verified checkout. Do not use screen for the v0.2.3 busy-port drill; even tty open can issue CDC control-line requests. No vehicle tests or firmware changes authorized.

- 2026-12-02, ChatGPT: verified final PR #3 head `f1831d4`, marked it ready and merged normally with owner approval (`ff606a5`); no tag or release published. Prepared `feature/mongoose-v0.2.3-acceptance`: `cachyos-driver/review/V0.2.3-ACCEPTANCE.md` records clean native build, independent package/library hash checks, adapter-only gates, evidence rules and FU-1 implementation criteria. Documentation only; no new software tests or hardware tests run. FU-1 remains open. All existing vehicle/write gates remain closed.

- 2026-12-02, Claude: **reconciled PR #3 with main** by a normal merge of `ce97551` (Workbench 0.1.49,
  Collector 0.6.1). No rebase and no force-push.
  - Only conflict: this file's "Recently done"; both sides' entries kept.
  - `workbench/` and `data-collector/` are identical to main; `cachyos-driver/` is identical to the
    accepted `eb612c6`.
  - Follow-ups FU-1 to FU-5 recorded for 0.2.3 and 0.3.1. Version rows in AGENTS.md and README.md
    updated to 0.2.2.
  - Regression results after the merge match main's baseline (see the table below and
    `cachyos-driver/TEST-RESULTS.txt`).
- 2026-12-02, Claude: **PR #3 acceptance corrections** after ChatGPT's review of `1c54de8`, in `f538467`;
  docs follow.
  - Fixes GPT-MJ-01 (batch completeness), GPT-MJ-02 (keep valid frames after a malformed one),
    GPT-MJ-03 (wrappers `python3 -I` + `acceptance` block), GPT-MJ-04 (adapter identity checked before
    and after open) and GPT-MJ-05 (stale staging, reproduced then fixed).
  - Verified: 105 driver tests (5 native skip without a library), upstream builds, `makepkg -C` plus the
    rebuild drill, throwaway install. Not verified: CachyOS, adapter, vehicle.
  - Design only: `cachyos-driver/review/MULTI-VOLVO-ARCHITECTURE.md` (layers and compatibility registry)
    and the refined `review/V0.3.0-DESIGN.md` (observed discrepancies, not verdicts).
- 2026-12-02, Claude: **CachyOS driver tooling 0.2.2** (reliability, packaging and safety corrections).
  Branch `claude/gifted-dirac-74nn8r`, draft PR
  https://github.com/DarkStar1129/xc90-diagnostics/pull/3 (not merged). Review commits `f42d53c`,
  `1407b36`, `35e01b1`; implementation `0bd8b06`; docs `befcc07`. Details:
  `cachyos-driver/CLAUDE_HANDOFF_MONGOOSE_JLR.md`.
  - MJ-01 (owner-approved `core.py` change): `read_can` keeps frames on overflow (`ReadLossError.batch`)
    and validates native counts.
  - Health worker runs in `python -I`; doctor and health check the same absolute library.
  - Split package: the default has no transmit tools and no service; `-devtools` and `-socketcan` are
    optional, with `Restart=no`.
  - Verified: 81 driver tests; upstream GCC, Clang `-Werror` and ASan+UBSan builds; `makepkg` of all three
    packages (on Ubuntu with pacman 6.0.2, not CachyOS); throwaway-root install and remove.
  - **Not verified:** CachyOS build and install, adapter, vehicle, Python-upgrade acceptance.
  - v0.3.0 design only: `cachyos-driver/review/V0.3.0-DESIGN.md` (reuses upstream's step-script harness).
- 2026-12-02, Codex: prepared Workbench 0.1.49 and Collector 0.6.1 on the PR #2 baseline.
  Linux offline suites passed (465 Workbench and 93 Collector). Both manifests and Python
  3.8 grammar verified. No Windows acceptance or physical trial.

- 2026-12-02, ChatGPT: recorded owner approval for generic/ECM clearing development only in
  PR #2; no application code changed, no new tests run, no live activation authorized.

- 2026-12-02, Claude: review of `66c43d8` (Workbench 0.1.48, Collector 0.6.0). See below.
- 2026-12-02, Codex: imported Workbench 0.1.48 / Collector 0.6.0 (0.1.47 / 0.5.9 not committed
  separately):
  - ECM candidate (disabled), explicit transport capabilities, connection epoch;
  - "not sent" reporting for a generic clear stopped before transmission;
  - post-drive recurrence review, export association, recorded REM/DIM review;
  - driver-log health changes.
- 2026-12-02, Claude: review of `7a024a2` (0.1.46 / 0.5.8). Findings 1–5 from that review are
  addressed in 0.1.48 (finding 2, J2534 read timing, intentionally unchanged).
- 2026-12-01, owner: VIDA DTC clear captured as evidence; post-clear captures Dec 1 and Dec 2.
- 2026-12-01, Claude: AI assistant kit.

## Review of 0.1.49 / 0.6.1 (Claude, 2026-12-03)

Reviewed on `main` (`6725dfb`; current `c11c9f3`).
- The candidate is reachable only through `J2534._clear_ecm_candidate_once`; no UI or CLI
  path imports it.
- `ecm_acceptance.py` is passive and its summaries carry no raw payloads or VIN.

| Earlier finding | Status in 0.1.49 |
|---|---|
| C1 "sent" written too late | Fixed: `on_accept` fsyncs `sent` immediately after `PassThruWriteMsgs` acceptance, before tracing or reading. Remaining window (crash between the native write and the fsync) is documented |
| C2 post-read while the ECM may be busy | Fixed: no automatic post-read after uncertain, negative, timeout, pending-limit or conflicting results; the transport object is quarantined (close only); no guessed settling time |
| C3 hidden acknowledgement | Fixed: "acknowledged; post-read failed" preserved |
| C4 shared guard and flag | Fixed: dedicated ECM guard and `_ecm_clear_attempted` flag; quarantine blocks both paths |
| C5 per-object capability | Fixed in both paths (`type(t).service_capabilities`) |

No false-success path found. Success requires exactly `{18DAF110: 54}` from the single
expected responder. The receive queue is cleared first, and conflicting final replies,
the pending limit and the deadline all end as "unknown".

New findings:

- **R1 (medium; blocks activation): uncertainty is not persisted.** Quarantine and attempt
  flags live on the `J2534` object, and each Connect creates a new one. After an "unknown"
  result, or a crash leaving an audit with only `armed`, a reconnect or restart allows a fresh
  prepare and execute; earlier audits are not checked. Fix: a persistent unresolved-operation
  interlock, scoped by VIN hash, that refuses preparation until an evidence-based resolution
  is recorded (e.g. an independent VIDA readout).
- **R2 (medium; needs evidence): pending and deadline bounds are provisional.** 8 pending
  replies and a 5 s overall deadline are engineering bounds, not measurements.
  - Evidence so far: VIDA's Dec 1 ECM clear completed in 0.047 s with 1 pending reply
    (ChatGPT, Collector 0.6.1 analyzer).
  - That's one historical operation through VIDA's own driver path, not a validated maximum
    for Workbench.
  - Keep the conservative provisional bounds until further authorized acceptance testing.
    Don't tighten or relax them from this single sample.
- **R3 (low): two writes possible on one connection.** After a successful ECM clear, the
  generic emissions clear is still allowed on the same connection (separate flags). Fix: a
  shared service-write attempt flag, so any second write needs a new connection and a new
  preparation.
- **R4 (low; accepted):** a valid final reply arriving in the same read batch as the deadline
  is discarded, giving "unknown". Conservative; document it.
- **R5 (information):** the per-transport lock refuses rather than queues and is not a security
  boundary; `_injected_driver` is a source-level restriction, not a sandbox. Fits the
  single-worker UI; confirm in the Windows Tk run.

Acceptance requirements status for 0.1.49:

| # | Requirement | Status |
|---|---|---|
| 1 | Written owner approval | Met for development and synthetic testing only |
| 2 | Class-level, Windows-only capability | Met |
| 3 | Fixed frame, no arbitrary bytes | Met |
| 4 | Two-phase flow, interlocks | Met per connection; persistent interlock missing (R1, R3) |
| 5 | Engine off, speed 0, 12.2–14.8 V | Met; window unchanged |
| 6 | Bounded pending, unknown on failure | Met with provisional bounds (R2) |
| 7 | Synthetic tests on 32-bit Python 3.8 / Windows 7 | Code met; Windows run pending |
| 8 | Dry run, single physical trial, VIDA byte comparison and readout | Not started; requires separate approval |

## Review of 0.1.48 / 0.6.0 (Claude, 2026-12-02)

Candidate review (applies to `66c43d8`; removed here by earlier decision (b)). As shipped, it could not run: the release gate and the capability are both closed.
Only the candidate module calls `_clear_ecm_candidate_once`; no UI or CLI path imports it.

| # | Acceptance requirement | Status |
|---|---|---|
| 1 | Written owner approval recorded | **Met for development and synthetic testing only**; physical trial and live activation not approved |
| 2 | Explicit Windows-only capability, never attributes | Mostly. Base guard requires `type(t) is J2534`, but reads the per-object `t.service_capabilities`, which any code can override. Fix: check `type(t).service_capabilities` |
| 3 | One fixed frame; no arbitrary bytes; no replay/matcher imports | Met (`14 FF FF FF` to `18DA10F1`) |
| 4 | Two-phase flow, VIN and identity, evidence hashes, expiry, one attempt, typed confirmation, "not sent" on Stop | Met; adds connection epoch and exact software identity |
| 5 | Engine off, speed 0, 12.2–14.8 V | Met; the window is unchanged |
| 6 | No retry, bounded pending, unknown on failure, post-read | Partly; see C2, C3 |
| 7 | Audit order armed, then sent, then finished; crash behavior | Partly; see C1 |
| 8 | Dry run, single physical trial, byte comparison with VIDA, VIDA readout | Not started (correct) |

Candidate findings, to fix in the approved separate development PR:

- **C1 (medium):** `sent` is written only after the whole exchange, up to 5 s later
  (`ecm_service_candidate.py:101`). A crash while waiting for the reply leaves only `armed`,
  indistinguishable from a crash before transmission. Fix: `_exchange` writes and fsyncs
  `sent` immediately after `PassThruWriteMsgs` accepts the frame.
- **C2 (medium; needs a real adapter):** when the pending limit (8) or the 5 s deadline is
  reached, `execute` reads the ECM again at once (line 107), possibly while it is still
  processing. Fix: report "unknown, ECM may still be processing", wait a settle period, and
  mark the post-read as not authoritative. Measure real "response pending" duration first.
- **C3 (low):** an acknowledgement (`0x54`) followed by a failed post-read gets the status
  "unknown; possible transmission", hiding the acknowledgement. Fix: "acknowledged; post-read
  failed".
- **C4 (low):** the ECM guard reuses the generic emissions guard, capability and attempt flag.
  Removing the generic capability would silently disable the ECM path. Give it its own guard
  and flag.
- **C5 (class-level capability check):** requirement 2 above.
- False success: no path found. Success requires exactly `{18DAF110: 54}` from the one
  expected responder; the receive queue is cleared first; conflicting final replies rejected.

Other 0.1.48 / 0.6.0 notes:

- Shared modules (`postdrive`, `export_association`, `recorded_body`, `manufacturer_service`)
  are byte-identical between Workbench and Collector.
- The post-drive comparison stores the VIN only as a hash; new outputs are created
  exclusively and never overwrite.
- Open, as noted by Codex: UEM is not covered by the post-drive comparison; live export
  attachment and the VIDA log-rotation fix are not done.

## Verified vs unverified

- Claude, 2026-12-03, Linux Python 3.13, no Tk, `main` at `c11c9f3` (Workbench 0.1.49,
  Collector 0.6.1):
  - Workbench 405 run, 6 Tk-only errors. Adjusted (405 − 5 + 65) = 465, matching Codex.
  - Collector 93 and evidence helper 13 pass.
  - Both manifests verify; Python 3.8 grammar passes.
  - Shared modules (`ecm_acceptance`, `postdrive`, `export_association`, `recorded_body`,
    `manufacturer_service`) are byte-identical.
- Claude, 2026-12-02, Linux Python 3.13, no Tk, commit `66c43d8`:
  - Workbench 394 run, 6 Tk-only errors. Adjusted (394 − 5 + 65) = 454, matching Codex.
  - Collector 88, evidence helper 13: pass.
  - Both manifests verify; Python 3.8 grammar passes.
- Claude, 2026-12-02, after removing the candidate (this branch): Workbench 386 run, the same
  6 Tk-only errors (= 446 with Tk); Collector 88 and evidence helper 13 pass; both manifests
  regenerated and verified; Python 3.8 grammar passes; shared `postdrive.py` still identical.
- Codex, 2026-12-02: Workbench 454 and Collector 88 pass with Tk; Linux Tk/Xvfb smoke of new
  forms.
- **Not verified:**
  - historical Windows 7/Python 3.8.10 run (legacy; never completed); new baseline targets Windows 10/Python 3.14;
  - real J2534 behaviour of the candidate (pending timing, deadlines);
  - `makepkg`/CTest, USB adapter, and any vehicle behaviour of new code.

## Regression test counts and standard commands

Without Tk, five Workbench modules (`test_additional_faults`, `test_inventory_voltage`,
`test_readout_failure`, `test_tcm_parameters`, `test_tcm_recording`; 65 tests) each count as
one import error, and `test_tcm_temperature` has one Tk-dependent test.
Reported total = with-Tk total − 65 + 5.

| Suite | Command (from repo root) | Historical reference, 0.1.49 / 0.6.1 (not current main) |
|---|---|---|
| Workbench, with Tk (reference) | `(cd workbench && python3 -m unittest discover -s tests)` | 465, OK (0.1.49; reported by Codex, confirmed by Claude via the no-Tk adjustment; 446 on 0.1.48) |
| Workbench, no Tk | same | 405 run, 6 errors, all `No module named 'tkinter'` (0.1.49; verified by Claude on main and after the merge) |
| Workbench, Windows 7 (legacy historical) | `py -3.8-32 -m unittest discover -s tests` in `workbench\` | 465 expected; not run on Windows 7 |
| Collector | `(cd data-collector && python3 -m unittest discover)` | 93, OK (0.6.1) |
| CachyOS tooling | `(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance)` | 174 run, OK; 5 native tests skip unless `MONGOOSE_TEST_LIBRARY` names a built `.so` (0.2.3 candidate on main, PR #5; previous 0.2.2: 105; Claude reported, not rerun by ChatGPT) |
| Evidence helper | `(cd tools/evidence && python3 -m unittest -v test_xc90_evidence)` | 13, OK |
| Python 3.8 grammar | see `AGENTS.md` | ok |

Always report the environment and whether Tk was present. On CachyOS: `sudo pacman -S --needed
tk`; headless GUI tests with `xvfb-run -a`. Regression fixtures stay synthetic-only; use
format-valid synthetic VINs such as `YV1TEST0000000001`.

## Vehicle state notes (summary only; raw data private)

- ECM-U012087 recurs across recorded reports (present, absent, present). UEM-0004 was the only
  VIDA DTC after the Dec 1 clear; UEM is not covered by Workbench's post-drive comparison.
- Supply voltage in all three recent sessions fails the 12.2 V preflight (adapter about
  11.4–11.9 V, ECM about 11.7–12.0 V). Check at the battery posts with the charger on and off.
  Do not lower the guard.
- REM alarm-history times are module-clock days, not calendar dates.

## Open questions for the owner

0. CachyOS driver: PR #5 merged. Next: owner runs gates A–C on CachyOS per `cachyos-driver/review/V0.2.3-OWNER-QUICKSTART.md`, then reviews preflight before gate D (USB only, OBD disconnected), with recorded build-time package digest and manual worker-step checks; gate E sign-off pending. Share sanitized summaries only. Vehicle communication and all existing write gates remain closed.
1. Approve changing the J2534 read strategy (~109 ms replies are mostly the 100 ms read
   timeout)? Not required now.
2. Live activation and physical testing remain separate owner decisions after independent
   review, Windows acceptance and the R1/R3 fixes. Do not infer approval from passing tests.
3. R2: the pending and deadline bounds stay provisional. Revisit them only with evidence from
   separately authorized acceptance testing.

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
7. Synthetic-driver tests under 32-bit Python 3.14 on Windows 10/11 with Tk, retained output and exit code, including audit order
   (armed, then sent immediately after adapter acceptance, then finished) and interrupted runs.
8. Dry run (prepare only), then a single physical trial with the Collector capturing;
   Workbench's exchange matches VIDA's captured exchange byte for byte; a VIDA readout
   confirms the result.

## Historical plan: Workbench 0.1.50 / Collector 0.6.2 (2026-12-03; merged as development candidates in PR #7)

Scope: development and synthetic testing only, under the existing approval. Gate, capability
and injected-driver restrictions unchanged. No live clearing, no voltage change, no new modules.

1. **Persistent unresolved-operation interlocks** across connections and application restarts
   (R1).
2. **Crash and interrupted-operation recovery:** detect audits with `armed` or `sent` but no
   `finished`, and report them as unresolved. Never retry automatically.
3. **Shared service-write attempt flag** across the generic and ECM paths (R3).
4. **Resolution from independent diagnostic evidence:** an unresolved operation is cleared only
   by recorded independent evidence (for example a VIDA readout), never by Workbench's own
   retry.
5. **Passive recovery and acceptance reports** in Workbench and Collector (no transport imports).
6. **Synthetic regression tests** for all of the above, including restart, crash and
   reconnection scenarios.

Still required after 0.1.50 / 0.6.2:
- independent review;
- logged Windows 10/11 Python 3.14 x86 Workbench and x64 Collector acceptance; owner-reported baseline passes do not substitute for new candidate logs;
- battery support within 12.2–14.8 V;
- separate recorded approvals for activation, a prepare-only dry run and a physical trial.

## Owner decisions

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

## Next suggested steps (in order)

Driver: complete native CachyOS and adapter-only acceptance (gates A–E) before starting 0.3.0 Windows/Linux comparison. The owner guide is `cachyos-driver/review/V0.2.3-OWNER-QUICKSTART.md`; FU-6 is deferred to 0.3.1. The following application tasks are separate and retain their existing gates.

1. Review the published 0.1.51 / 0.6.3 runtime migration on `release/workbench-0.1.51-collector-0.6.3`. Retain legacy commit `4841391`; expect Linux 486/106 based on local development results. Do not reapply source patches. Merge requires owner direction.
2. Owner: offline Windows candidate acceptance: `py -3.14-32 -m unittest discover -s tests` in Workbench and `py -3.14-64 -m unittest discover` in Collector; save logs/exit codes, run new static preflight and disconnected GUI smoke. Also test x64 offline Workbench CLI; no new DLL/adapter operations.
3. Independent Claude review of 0.1.50/0.6.2 persistent interlock and new runtime changes; resolution procedure still held. Do not initialize a real service registry.
4. Subsequent focused passive work: CANExplorer-compatible export with provenance and no replay authorization; then UEM/charging/TCM diagnostics and UI modernization. Keep native CachyOS driver milestone separate.
5. Battery/supply checks still required. Only after independent review, logged acceptance, resolution and adequate voltage, each with its own recorded approval: activation, prepare-only dry run, single physical trial. No physical operation approved by this handoff.
6. M1 (Tk-optional tests, XDG path, GUI DB re-verification) and Collector reliability (UEM coverage, log rotation, export attachment) remain open.
