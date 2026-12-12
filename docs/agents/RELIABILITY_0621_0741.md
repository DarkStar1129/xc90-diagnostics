# Reliability acceptance — 0.1.62.1 / 0.7.4.1

2026-12-12. Owner-supplied Windows logs reviewed; Linux development results from the tested kit. Development candidates only. No hardware, stable, or independent-review claim.

## Incident and repair

The previous Workbench 0.1.62 bulk unittest discovery triggered two guest bugchecks 0x109 (subclasses 0x18, 0x1D). Collector 0.7.4 had one sidebar mapping error and orphaned drain callback diagnostics. No symbol-resolved cause established. VMware Tools 11.3.5 removed after narrow MSI uninstall repair; VirtualBox Guest Additions aligned to host 7.2.22, VBoxSVGA and 128 MB VRAM retained, 3D acceleration disabled. Remaining VMware driver packages backed up and retained after PnPUtil refused normal deletion; no forced removal. Do not reinstall VMware Tools on VirtualBox. Keep private backups/dumps/logs out of git. No repeat BSOD reported during staged tests; this does not establish root cause or future stability.

## Scope and evidence

- Sidebar prototype from 0.1.62/0.7.4 included in this checkpoint. Default-off, same legacy controls and operation guards.
- Core prevents native Tk creation in test process; real-widget tests isolated, logs explicit test IDs and exit codes, Windows bulk GUI refused. Collector persistent sidebar control and owned timer cleanup verified.
- 17 protected source pins and 28 shared files verified in development; existing vehicle execution and live permissions unchanged.
- Linux Python 3.13.5 / Tk 8.6 / Xvfb: Workbench 630 core + 14 GUI; Collector 235 core + 8 GUI; release tooling 33. All completed suites passed with zero skips. Initial parallel WB core timed out, independent retry passed. Two builds byte-identical. Combined verifier and missing/broken Tk simulations not repeated.
- Windows build 17763, Python 3.14.10 x86 WB and x64 DC, Tk 9.0, SQLite 3.50.4. Both runtime targets true, VIDA directory and SQLCMD present. Mongoose HKLM x86 registration identified, HKCU unavailable entries unchanged. Inspection only, hardware_validated/live_authorized false.
- Windows Workbench 630 core in 34.017s, Collector 235 core in 7.247s; 14 and 8 separate one-test GUI logs respectively, unique IDs, all exit 0, zero failures/errors/skips. 865 core + 22 GUI = 887. Core START/END sequences checked. Collector command oracle 41 built/105 refused, 146 equivalent. 160-state real-widget and sidebar control checks passed. Bounded shutdown 3.213s. Collector previous mapping regression passed 0.478s; timer cleanup 0.152/0.178s.
- Windows GUI resource readings available in all 22 logs. Maximum observed post-test working set WB 42.434 MiB, DC 50.320 MiB; max post-test GDI/USER 31/16 for both. Separate processes, not cumulative or sustained leak testing.
- Workbench screenshots show legacy and sidebar rendering; full manual navigation/usability, ordinary VIDA/J2534 smoke and separate shared-integrity output not established by this evidence.

## Exact application archive hashes (SHA-256)

Workbench: `12cc9f214f2fbf87baf3b315984a56d90e15aae0e8fbf59a1af6ece9611d92cf`
Collector: `997d5dffb95f744821689caebb4cfa18a59f232f047aa5e01622de8c3a35f53b`

## Disposition

GO for offline development checkpoint; independent review deferred, not waived. No merge or stable release authorization. No new service/transport operations, key programming, activation gates, x86 worker, host journal, Qt migration, driver/registry/firmware changes. Preserve all earlier approvals and legacy fallback. Next proposed visual-only increment 0.1.62.2/0.7.4.2; no implementation yet. Raw evidence retained privately; this record is a summary.
