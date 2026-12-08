# Workbench 0.1.51 — Windows runtime migration candidate

Development candidate, not hardware-validated. Baseline: main `4841391` (0.1.50 / Collector 0.6.2). The owner's Windows 10 Enterprise LTSC 2019 build 17763, Python 3.14.10 x86 and x64, Tk and SQLite 3.50.4 are confirmed from their console output. The registered Mongoose `monpj432.dll` PE machine 014C confirms x86. The owner reported both 0.1.50 / 0.6.2 suites passing; console logs were lost during a VM clipboard crash. This is not an independently reproduced Windows result.

## Start here

1. Extract separately; preserve the 0.1.50 archive and back up the local research DB and service interlock/audit history. Never delete, initialize or restore a service registry to bypass an unresolved operation.
2. Disconnect the adapter from the vehicle; close VIDA and J2534 Toolbox. Keep the working vendor driver and firmware unchanged.
3. Run `CHECK_RUNTIME.bat`, or from this directory in PowerShell:
   ```powershell
   py -3.14-32 runtime_preflight.py --role workbench --output workbench-runtime.json
   py -3.14-32 -m unittest discover -s tests 2>&1 | Out-File workbench-tests.txt
   $LASTEXITCODE
   ```
   Inspect the runtime report for Python 3.14, process bits 32, Windows build and the Mongoose x86 header; registry entries are reported separately by hive/view. An inspection-only report is not driver or vehicle acceptance. Use a fresh JSON filename for repeat reports. The test exit code should be 0; expected count 486.
4. `Launch_Workbench.bat` now explicitly selects `py -3.14-32` and checks exact minor version, pointer width, Tk and SQLite imports. No fallback to PATH, 3.15, 3.8 or x64. Launch disconnected. Do not click Connect during offline acceptance.
5. x64 offline CLI is a separate opt-in: `py -3.14-64 main.py --help` and `py -3.14-64 runtime_preflight.py --role offline`. No x64 driver bridge in this release. Windows 7 launchers remain in 0.1.50, not this candidate. Source remains conservative and Linux Python 3.13 offline tests are retained during transition.

## What changed

Static preflight reads registry metadata and bounded PE headers only. It distinguishes missing/unavailable registry views and unknown architectures, reports only Mongoose-label booleans and architecture (no driver paths or names), and provides Tk/SQLite/OS/bitness, VIDA directory and SQLCMD presence checks. It does not check dependencies, load a driver, query SQL, transmit, grant permissions or certify hardware. Registry paths are required to be drive-absolute DLL paths; it does not independently certify local volume provenance. The existing runtime architecture check remains intact. Old historical notes, including the existing transport's Python 3.8 mismatch error, are retained rather than editing protected transport code.

## Validation

Linux Python 3.13.5, Tk/Xvfb: 486 tests pass (480 inherited + 6 new). Windows 3.14 x86/x64 execution, batch behavior, real registry and DLL loading remain pending for this candidate. No vehicle or adapter tests. No new dependencies. The existing persistent interlock and all three ECM live restrictions are unchanged; independent review of 0.1.50/0.6.2, resolution procedures and battery support are still required. No service clearing, dry run or physical test authorized. DPI/Qt changes, driver worker, CANExplorer and new protocol features are deferred.
