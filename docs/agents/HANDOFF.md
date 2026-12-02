# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

## Current milestone

**M1: offline Workbench on CachyOS** (see `LINUX_NATIVE.md`).

| M1 acceptance check | State |
|---|---|
| Review paths (search, library, audit, theme read) leave the research DB unchanged | **Pass** (0.1.46; reproduced independently by Claude) |
| GUI tabs leave the DB unchanged when opened | Open: `maintenance.py:22`, `reliability.py:23`, `service_operations.py:14` run `executescript(SCHEMA)` on open |
| Test suites run on CachyOS with `tk` installed; GUI tests skip cleanly without Tk | Open: 6 Tk-only import errors without Tk |
| GUI starts under `xvfb-run` with no adapter; replay and synthetic import work | Not yet run on a CachyOS host |
| Per-user data under `$XDG_DATA_HOME/xc90-workbench` on Linux | Open |
| Collector/Workbench archive-format contract test | Open |

## Recently done

- 2026-12-02, Claude: review of `7a024a2` (Workbench 0.1.46, Collector 0.5.8). Release is safe
  to use: no new vehicle write paths, and new evidence modules are passive. Findings below.
- 2026-12-01, Codex: imported Workbench 0.1.46 and Collector 0.5.8. Read-only review paths;
  passive manufacturer-service evidence; external service evidence tab; readout diff;
  driver-log freshness and size advisories; generic emissions-clear hardening.
- 2026-12-01, owner: VIDA DTC clear captured with the Collector (evidence only), followed by
  post-clear VIDA and Workbench captures. Analysis summarized by ChatGPT; raw data private.
- 2026-12-01, Claude: added the AI assistant kit (`AGENTS.md`, `CLAUDE.md`, `.claude/`,
  `docs/agents/`, `tools/evidence/`).
- 2026-11-30, Claude: review of `c6fe496`; findings reproduced offline.

## Findings from the 0.1.46 / 0.5.8 review (2026-12-02)

1. **Collector driver-log "stale" advisory is likely a false positive.** Health uses
   `os.scandir` directory-entry size/mtime (`collector.py:81`, `:89`, `:240`); on Windows these
   can lag for a file another process holds open. Snapshots use `os.fstat` on a handle
   (`collector.py:173`). Fix: base state on byte growth between checkpoints (`source_size`
   from `read_snapshot`), mtime only as fallback; states growing/idle/unknown. Needs one
   Windows confirmation. Priority before the next capture.
2. **~109 ms reply times are mostly the read timeout.** `_exchange` reads 16 messages with a
   100 ms timeout, so one reply returns as "partial timeout" after ~100 ms. Normal status;
   true ECU latency unknown. Changing it touches `j2534.py` (needs owner approval).
3. **Stop before transmission is reported as "possible transmission".** `_exchange` now
   returns before writing when stopped, but `active_service.execute` still reports
   "Unknown: stopped after possible transmission". Report "not sent" when the request phase is
   `stopped before transmission`.
4. **Exact VIDA clear/reset frames are in `manufacturer_service.py`.** Acceptable as a passive
   matcher. Guardrail: no transmit code may import these tables; extend
   `test_manufacturer046.py` to assert `transport_replay`/`trace_index` reject each frame.
5. **Duplication.** Three readout-diff implementations (Collector, Workbench,
   `tools/evidence`) and two identical `manufacturer_service.py` copies. Add a sync test.

## Verified vs unverified

- Claude, 2026-12-02, Linux Python 3.13, commit `7a024a2`: Collector 75, CachyOS tooling 56,
  evidence helper 13 tests pass. Workbench 371 run, 6 errors, all from missing `tkinter`
  (consistent with Codex's 431 passing with Tk). Both manifests and Python 3.8 grammar pass.
  DB hash unchanged after search/library/audit; theme read creates no DB; tiny non-SQLite
  file rejected unmodified. Test VINs changed in this commit are synthetic (invalid check
  digits).
- Codex, 2026-12-01: Workbench 431 and Collector 75 pass (with Tk).
- Not verified: Tk GUI on CachyOS, real Python 3.8 / Windows 7 runs of 0.1.46 / 0.5.8,
  `makepkg`/CTest, USB adapter, any vehicle behaviour of new code.

## Regression test counts and standard commands

Claude counted 371 Workbench tests; Codex reported 431. Both are correct for their
environments:
- Without Tk, 5 modules fail to import: `test_additional_faults`, `test_inventory_voltage`,
  `test_readout_failure`, `test_tcm_parameters` and `test_tcm_recording`.
- Each failed module counts as one placeholder error in place of its tests (5 + 15 + 11 +
  16 + 18 = 65 tests).
- The 6th error is `test_tcm_temperature`'s GUI test, which imports Tk inside the test.
- 371 − 5 placeholders + 65 real tests = 431.

Standard commands; always report the environment and whether Tk was present:

| Suite | Command (from repo root) | Expected on 0.1.46 / 0.5.8 |
|---|---|---|
| Workbench, with Tk (reference) | `(cd workbench && python3 -m unittest discover -s tests)` | 431 run, OK |
| Workbench, no Tk | same | 371 run, 6 errors, all `No module named 'tkinter'` |
| Collector | `(cd data-collector && python3 -m unittest discover)` | 75, OK |
| CachyOS tooling | `(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health)` | 56, OK |
| Evidence helper | `(cd tools/evidence && python3 -m unittest -v test_xc90_evidence)` | 13, OK |
| Python 3.8 grammar | see `AGENTS.md` | ok |

- On CachyOS install Tk (`sudo pacman -S --needed tk`). For headless GUI tests, prefix the
  Workbench command with `xvfb-run -a`.
- M1 will make GUI tests skip cleanly without Tk, with a visible skip count, so both
  environments report the same total.
- Regression fixtures stay synthetic-only. Use format-valid synthetic VINs such as
  `YV1TEST0000000001`, never real captures.

## Vehicle state notes (from the owner's December 1 captures; summary only)

- Post-clear VIDA readouts reported one DTC (UEM). No drive since the clear; repairs and
  monitor completion are not established.
- Adapter supply during the captures was below the existing 12.2 V minimum, even with a
  charger connected. Check voltage at the battery posts with the charger on and off. Do not
  lower the guard.
- REM alarm history decoded offline (candidate). Times are on the module's clock, not
  calendar dates.

## Planned next releases: Workbench 0.1.47 / Collector 0.5.9 (proposed by ChatGPT)

Scope: no new vehicle write paths.

1. Resolve the 2026-12-02 review findings:
   - "not sent" status after a pre-send stop (finding 3);
   - frame-rejection replay test (finding 4);
   - J2534 read timing is documented only, unless the owner approves a change (finding 2).
2. **Explicit transport capabilities.** Transports declare capabilities, defaulting to none.
   The existing emissions-clear guard checks class and capability instead of attributes.
   This restricts an existing path; it adds no new write path.
3. **Driver-log health monitoring** from byte growth between checkpoints (finding 1).
4. **Read-only REM alarm-history and DIM decoding.** Identity and exact-length checks, raw
   unknown values kept, REM times as module-clock days.
5. **Maintenance mileage integration.** Offline records only; no SRI reset.
6. **Remaining M1 read-only database work**: GUI tabs open the database without writing to it.
7. **Consistency tests**: shared-module sync check (finding 5), and replay rejecting the
   frames in the passive matchers.

## Proposed later milestone: ECM-only manufacturer DTC clear (owner approval PENDING)

- **Status: proposed only. Not approved, not scheduled, not implemented.**
- No code for it may be written until the owner records approval under "Owner decisions".
- Comes after 0.1.47 / 0.5.9, because it depends on item 2 there (explicit capabilities).
- Scope if approved: ECM only, one physical UDS clear on the high-speed bus, under all of the
  acceptance requirements below.
- Excluded: all-module clearing; low-speed body modules; the DIM service-reminder reset
  (no verifiable before/after counters yet).
- Prerequisite on the vehicle side: adapter and ECM supply inside the existing 12.2–14.8 V
  window.

## Open questions for the owner

1. Approve the ECM-only manufacturer DTC clear milestone above? (Pending.)
2. Approve changing the J2534 read strategy (finding 2)? Not required now.

## Acceptance requirements for any manufacturer write operation

None of this is approved. These must all hold before a physical trial:

1. Written owner approval of the exact module and operation, recorded under "Owner decisions".
2. Explicit capability: transports declare capabilities, defaulting to none; only the Windows
   `J2534` class may declare a write capability. The guard checks class and capability, never
   attributes. Tests: simulator, replay, Linux transports and an attribute-copying fake refused.
3. Fixed operation table: one constant frame per (module, operation) with expected ack,
   pending and negative replies. No arbitrary bytes; payloads never from files, logs or UI;
   transmit code doesn't import evidence matchers or replay code.
4. Two-phase prepare/execute like the existing emissions clear:
   - fresh VIN and module identity read against a variant allowlist;
   - before-state read from that module;
   - new audit file flushed before arming;
   - 120 s expiry; one attempt per connection;
   - typed confirmation naming the module;
   - Stop before transmission reported as "not sent".
5. Preconditions: engine off, speed zero, adapter and module voltage within 12.2–14.8 V.
6. One frame, no retries. Bounded "response pending" (maximum count and deadline).
   Stop, timeout or driver error means unknown. Post-read the same module and verify engine
   OBD replies.
7. Synthetic-driver tests under 32-bit Python 3.8 on Windows 7:
   - every refusal condition;
   - exact frame bytes;
   - ack, pending, negative and timeout replies;
   - Stop at every phase;
   - audit order, and an interrupted run leaving "armed" without "finished";
   - second attempt refused;
   - replay still rejects these frames.
8. Physical trial:
   - dry run first (prepare only, nothing sent);
   - then a single module with the Collector capturing;
   - Workbench's exchange matches VIDA's captured exchange for that module byte for byte;
   - a VIDA readout confirms the result.

## Owner decisions

- 2026-12-01: raw scans, screenshots and exports stay out of git.
- No vehicle-write work is approved. A VIDA-performed DTC clear may be captured as evidence
  only.

## Next suggested steps (in order)

The steps below make up the 0.1.47 / 0.5.9 scope above.

1. Collector: driver-log health from byte growth (finding 1). Files:
   `data-collector/driver_preflight.py`, `collector.py`; test with synthetic checkpoint stats.
2. Read-only REM alarm-history and DIM decoders. Requirements:
   - match module identity and exact length;
   - assemble frames and map enumerations;
   - keep raw unknown values;
   - show times as "days on module clock", never calendar dates;
   - synthetic tests only.
3. Owner: normal drive, then a fresh VIDA readout; compare with the `fault-history` skill.
4. Owner: battery and supply check (see vehicle state notes).
5. M1: stop GUI tabs writing the DB on open; Tk-optional tests; XDG data path.
6. Small fixes: "not sent" status (finding 3); frame-rejection test (finding 4).
