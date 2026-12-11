# Data Collector 0.6.4 — Runtime and release-integrity candidate

Development candidate based on main `1dcc5a7197d3b062bc5fc62c8bfc9987ae2f3436` (PR #9). Windows 10/11 Python 3.14 x64 remains the target. Collector is passive: no new vehicle commands, changes to SQL queries or archive formats, DLL loading, firmware, or interlock actions. The corresponding Workbench W-01 correction is still held for explicit approval of protected source.

## Changes

- W-02/W-03/W-04: same `runtime_preflight.py` as Workbench 0.1.52. The offline role accepts either bitness; the Collector role remains x64. Schema `xc90-runtime-preflight-2` distinguishes partial/limited registry inventory and records counts and per-entry errors. Potential System32/Sysnative redirection is not inspected from x86; no path resolution or driver loading. Existing `CHECK_ENVIRONMENT.bat` can perform read-only SQL probes; `CHECK_RUNTIME.bat` is the static no-SQL check.
- C-01: launchers no longer unconditionally pause on success or failure. A defined `XC90_PAUSE_ON_EXIT` opts in to the pause. Original interpreter pins, arguments, fixed research wrappers and child exit codes are retained. Failure to change to the script directory returns nonzero instead of running from an unintended location. Windows execution pending.
- X-01: matching `shared_integrity.py` and `SHARED_MODULES.json` check 15 declared shared files. The original 13 identical modules, verifier and matching test are checked against SHA-256 digests. Standalone and pair verification are supported. Tests compare a normal repository sibling package when present. `body_variants.py`, `readout_diff.py` and `service_bundle.py` are intentionally excluded because they have package-specific wrappers/loaders/imports; do not auto-sync them. This is an unsigned drift detector, not a trust or safety gate; check exact archive bytes, not a line-ending-converted checkout. No automatic repair or rewrite.
- Existing producer version fields and GUI title advance to 0.6.4; no changes to capture processing, SQL or existing diagnostic archive schemas.

## Windows offline acceptance

Extract separately. Disconnect the adapter from the vehicle, close VIDA and J2534 Toolbox. From this directory in PowerShell:

```powershell
py -3.14-64 shared_integrity.py --role collector
py -3.14-64 runtime_preflight.py --role collector --output dc-runtime-064.json
py -3.14-64 -m unittest discover 2>&1 | Out-File dc-x64-064.txt
$LASTEXITCODE
.\CHECK_RUNTIME.bat --output dc-launcher-runtime-064.json
$LASTEXITCODE
```

Expected: 15 files checked, `ok: true`, 119 tests, exit 0, runtime matches x64. Fresh report names only; preflight is not hardware acceptance. Run `START_RESEARCH_CENTER.bat` disconnected and check UI. Run from a console so errors remain visible. For optional pause use `$env:XC90_PAUSE_ON_EXIT='1'`; remove with `Remove-Item Env:XC90_PAUSE_ON_EXIT` before scripted checks. Save logs to host after privacy review. For both packages, optionally run `py -3.14-64 shared_integrity.py --role collector --peer "C:\path\to\XC90-Workbench-0.1.52"` and expect `ok: true`.

## Validation and deferred work

Linux Python 3.13.5: 119 tests passed (106 inherited + 13 new). Workbench: 499 tests passed. Registry, PE, launcher structure and shared-file checks use synthetic fixtures. Actual Windows 3.14, batch exit codes, screenshot DPI (C-02), real registry/DLL/SQL environment and independent candidate review still pending. Shared module check reports missing/mismatched bytes without changing anything. Registry discovery consolidation (X-02), CANExplorer passive export, log rotation, export association, screenshot DPI and new diagnostic intelligence are separate future work. No hardware tests and no source publication in this local package round. No new privacy or live-operation permissions.
