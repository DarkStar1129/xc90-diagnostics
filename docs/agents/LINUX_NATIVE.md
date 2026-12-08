# Running Workbench natively on CachyOS / Arch

Goal: use Workbench on CachyOS without Windows, while the Windows 10 Enterprise LTSC 2019 x64 VM remains the reference. The owner confirmed the Mongoose DLL is x86 (014C); Workbench direct J2534 targets Python 3.14 x86, Collector targets Python 3.14 x64. A future x64 UI/isolated x86 worker is research only; no new transport or write capability is approved. Legacy Windows 7 releases remain at `4841391`. Based on the review of commit `c6fe496` (Workbench 0.1.45,
Collector 0.5.7, CachyOS tooling 0.2.1).

## Where things stand

- **Offline features already run on Linux:** replay, report review and comparison, research
  import, and the knowledge library. The Workbench, Collector and CachyOS test suites pass on
  Python 3.13, apart from Tk-dependent tests when Tk isn't installed.
- **Live diagnostics can't run on Linux yet.** The pinned native library (`dgcarr` commit
  `d146b1e`) accepts only 11-bit ISO15765 (`src/j2534.cpp:229-231`, `src/can.cpp:93-94`), and
  the XC90 profile uses 29-bit ISO15765 at 500 kbit/s. The SDK exposes no transmit. Pin-switched
  low-speed CAN (needed for CEM/body reads) is unsupported.

## Scope and driver roadmap (owner, 2026-12-02)

- The CachyOS driver is a **general-purpose Mongoose J2534 driver and SDK**. Vehicle knowledge lives in a
  separate Volvo compatibility layer and is never hard-coded in the native driver. P2 (this XC90) is the
  primary validation target. P1, P3 (upstream's XC60), P80, SPA and CMA are research targets, not
  claims. Design: `cachyos-driver/review/MULTI-VOLVO-ARCHITECTURE.md`.
- Driver roadmap (later items provisional):
  - 0.2.2 corrections; 0.2.3 CachyOS and adapter acceptance;
  - 0.3.0 Windows/Linux comparison (`review/V0.3.0-DESIGN.md`); 0.3.1 reliability;
  - 0.4.0/0.4.1 generic 29-bit ISO15765 research and implementation; 0.4.2 XC90 high-speed validation;
    0.4.3 compatibility registry;
  - 0.5.0/0.5.1 secondary CAN and generic pin switching; 0.6.0 XC90 low-speed validation; 0.6.1 other
    platform profiles;
  - 0.7.0/0.8.0 Collector/Workbench; 0.9.x GUI and external reporting; 1.0.0 explicitly validated
    capabilities only.

  The Workbench milestones below (M3–M7) map onto it: M3 = 0.2.3; M5 is possible after 0.2.3;
  M6 = 0.4.0–0.4.1; M7 = 0.4.2.
- A registry or profile state never enables a live operation. That always needs a recorded owner approval.
- Deferred follow-ups from ChatGPT's final 0.2.2 review (FU-1 to FU-5 in
  `cachyos-driver/review/REVIEW-v0.2.1.md` §0.1):
  - 0.2.3: acceptance verifies the selected native library's identity, including with `--library`
    (**implemented in the 0.2.3 candidate**: `mongoose_j2534/provenance.py`; CachyOS/hardware runs pending);
  - 0.3.1: isolate doctor's library check; keep valid partial data on other terminating errors (after
    confirming upstream's contract); stronger identity at the native boundary (upstream-first); bind only
    the functions the SDK uses.
- **FU-6 (0.3.1, owner-approved deferral after PR #5): strict worker operational-step validation.**
  Provenance schema validation is present, but the separate `steps` payload and cleanup evidence are
  not comprehensively validated by the parent. Require a well-typed, finite, nonnegative duration and
  boolean result for each expected unique ordered operation; validate required library/open/version/
  battery_mv/close values, reject missing/duplicate/unexpected steps, contradictory success/cleanup,
  malformed errors, timeouts and incomplete sequences without exceptions or false acceptance. Keep
  expected-refusal and no-adapter outcomes separate; no new adapter operations. Add targeted regression
  tests for missing or malformed steps despite eligible provenance, failed or absent close, contradictory
  `ok`/exit/result, and malformed timing data. Until then, manually inspect every cycle and require
  explicit successful open, version, battery_mv, close, all provenance checkpoints, and
  `cleanup_confirmed: true` before gate E. No aggregate-only hardware acceptance.

## Capability matrix

| Capability | Windows backend | Linux SDK 0.2.3 candidate / pinned library | Linux status |
|---|---|---|---|
| Offline replay, review, import | Python | n/a | Available |
| Adapter discovery | Registry | `mongoose-doctor`, `mongoose-health report` (identity-checked bench; `acceptance` block) | Available (unit tests and packaging tests); real USB unverified |
| Adapter version, voltage | `ReadVersion`, `READ_VBATT` | `read_version()`, `read_battery_mv()` | Available; adapter unverified |
| Raw CAN receive | 29-bit with one transmit | Receive only; loss and validation reported per batch (`complete`, `data_lost`) | Receive only; Workbench raw capture unavailable; 29-bit receive from a real 29-bit bus untested upstream |
| ISO15765 29-bit request/response | `request()`, `uds_request()` | Not exposed; library is 11-bit only | **Unavailable**: needs native work |
| Pin-switched CAN 125k (CEM) | `body_live` | No pin switching | **Unavailable** |
| Emissions clear | Guarded, Windows only | n/a | **Unavailable by policy** |

## Milestones

Each is one or more single-purpose PRs (`workbench-change` skill), recorded in `HANDOFF.md`.

| # | Milestone | Acceptance checks |
|---|---|---|
| M1 | **Offline Workbench on CachyOS.** Read-only research database for review paths; Tk-optional tests; XDG data path; backend capability declaration with an "offline only" banner; Collector/Workbench archive-format contract test | All suites pass on CachyOS with `tk`, and on Windows 10/11 with Python 3.14 (Workbench x86 and x64 offline; Collector x64). GUI starts under `xvfb-run` with no adapter. Database hash unchanged after search, library view and audit. Replay and synthetic import work |
| M2 | **Integrity hardening.** Keep raw-capture frames when OBD restore fails; atomic exports; close watchdog for hung native calls; explicit Windows-only capability for the emissions clear | New tests for each; existing emissions-clear mocked tests unchanged and passing |
| M3 | **Driver package and USB.** Clean `makepkg` build with checks (container build done for the 0.2.3 candidate; CachyOS pending); FU-1 package/library/SDK provenance (implemented in 0.2.3); doctor uses the same absolute library path as the SDK (done in 0.2.2); Python-upgrade handling accepted on CachyOS (0.2.2 keeps standard `site-packages` plus rebuild guidance; acceptance pending); USB-only and adapter-only runs | Build/CTest/ABI/SDK logs kept; doctor, report, bench and watch JSON reviewed; failure drills (root, busy tty, unplug) behave |
| M4 | **Visual refresh (Tk/ttk).** Font tokens (Atkinson Hyperlegible, then Segoe UI, then Noto Sans); status strip with HARDWARE/SIMULATION/REPLAY/OFFLINE badge; four main screens; scalable tables; keyboard shortcuts | Usable at 1366×768 and 1280×720 at 100% and 150% scale; keyboard-only walkthrough; Windows 10/11 screenshots |
| M5 | **Linux adapter status in Workbench.** Lazily imported, subprocess-isolated backend for discovery, version and voltage only | Capability tests; no request/UDS/raw methods; Windows never imports the SDK |
| M6 | **29-bit ISO-TP in the native library** (separate approval). Implement and verify against Windows captures of the same read-only requests, upstream if possible | Byte-for-byte comparison with Windows traces for one read-only request; no writes |
| M7 | **First read-only live reads on Linux** (separate approval). Adapter voltage with OBD connected and no CAN channel, then one established read-only request at a time | Written test plan; single runs; traces kept; Windows/VIDA setup untouched |

Until M6 and M7 are done, keep the Windows setup as the reference for any live work.
