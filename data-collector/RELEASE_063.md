# Collector 0.6.3 — Windows runtime migration candidate

Development candidate based on main `4841391`, Collector 0.6.2. Windows 10/11 Python 3.14 x64 is the new target; no change to VIDA, its SQL database, installed vendor driver or firmware. All direct batch launchers select `py -3.14-64`, verify minor version, pointer width and Tk/SQLite imports, and retain the original tool/arguments (including SQL script confirmation). The child exit code is preserved; expanded/service research wrappers retain their fixed selections. Do not use old Python 3.8 launchers for this version; retain 0.6.2 for legacy deployment.

## Offline acceptance

Extract in a separate directory and disconnect the adapter from the vehicle. From the directory in PowerShell:

```powershell
py -3.14-64 runtime_preflight.py --role collector --output collector-runtime.json
py -3.14-64 -m unittest discover 2>&1 | Out-File collector-tests.txt
$LASTEXITCODE
```

Expected test count 106 and exit 0. Save output to a shared folder after inspecting for private information. `CHECK_RUNTIME.bat` is the new static no-SQL inspection; it records Python, process architecture, Tk, SQLite, Windows build, VIDA directory presence and SQLCMD on PATH plus registry-view and PE architecture summaries. It never loads a DLL or opens a vehicle connection. It is distinct from the retained `CHECK_ENVIRONMENT.bat`, which can perform read-only local SQL probes. Missing SQLCMD on PATH or missing VIDA directory means investigate; no automatic installation or database changes. Existing SQL instance discovery already examines both registry views. `START_RESEARCH_CENTER.bat` launches the existing GUI with x64 Python. Use existing capture/SQL workflows only with their normal safeguards. The existing archive formats and readers remain unchanged; only producer version strings are advanced.

## Validation and remaining work

Linux Python 3.13.5: 106 tests pass (100 inherited + 6 new). The preflight module and synthetic test bodies match Workbench byte-for-byte. New batch files, Windows 3.14 x64 actual execution, legacy SQLCMD integration, real VIDA log discovery and GUI acceptance are pending. Owner-reported 0.6.2 Windows suite passed, but the console log was lost during a VM crash. No new vehicle requests, replay permissions, registry unlock, SQL changes or private data access. CANExplorer export, large archive changes and additional capture discovery are deferred to separately reviewed passive milestones.
