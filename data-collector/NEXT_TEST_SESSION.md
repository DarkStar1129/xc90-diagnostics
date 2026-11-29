# Next test (0.4.1)

No vehicle required. Close VIDA and Workbench, disconnect Mongoose, keep SQL Server (VIDA) running. Run START_VIDA_RESEARCH.bat and type YES after reviewing vida_export.ps1. Use the known five variant IDs if invoking via command line. Upload the resulting ZIP even if optional extra queries fail. Use the SQLCMD backend only as an alternative. Then import into Workbench 0.1.31 and run Definition audit. No extra vehicle tests are required at this stage.

# Next vehicle test session — XC90 3.2 AWD

## Before collecting
- Fully charge the battery overnight using equipment appropriate for the installed battery. Check terminal voltage with a multimeter after charging and before extended ignition-II diagnostics. Do not use a small maintainer as a substitute for sufficient battery support. Stop if voltage falls substantially or warnings appear. The Workbench <12.0 V advisory is not an OEM programming threshold.
- Park on level ground, transmission in Park, parking brake applied. Engine-running testing outdoors only. Keep clear of moving parts and the cooling fan. Do not drive or shift through gears during this capture. Do not run output activations, clear DTCs, reset adaptations, or program modules.
- Use only one vehicle diagnostic application at a time. Start the collector and wait for its baseline checkpoint BEFORE starting VIDA or Workbench. Close the diagnostic application before stopping the collector. If an older session is still open, close it normally first; do not delete logs.

## Four separate ZIP captures (recommended)
1. VIDA engine off, ignition II, cold: save voltage and a full DTC readout; ECM coolant/intake/ambient temperatures; TCM oil temperature; DEM temperature and voltage; CCM available supply and blower-request measurements; REM status. Prioritize individual named measurements, only where VIDA offers normal live readouts.
2. Workbench engine off: connect, standard OBD and existing module identification, existing TCM checks if conditions permit. Save JSON and CSV into a selected export directory or the collector Intake folder AFTER baseline. Disconnect and close.
3. VIDA idling: outdoors, Park, collect ECM RPM, charging voltage, coolant, airflow and TCM oil temperature, then CCM/DEM available passive measurements. Record warm-up time. Do not command pumps or actuators.
4. Workbench idling: existing read-only measurements and recordings where their stated prerequisites are met; export JSON and CSV and disconnect.

If time or voltage is limited, prioritize #1 and #3; the existing Workbench cold scan is already useful. Do not intentionally provoke faults or repeat the same full scan multiple times. Keep each test reasonably short. Record any changes to door, tailgate, blower, radio, battery support, ignition and temperature. A single label/value/unit with 15–20 seconds of polling can be more informative than another large unlabeled trace.

## Collector commands
`m ECM voltage begins` marks a checkpoint.
`p ECM|Control module voltage|12.4|V` records a MANUALLY observed value and unit; example only, use the real display. It does not read the ECU.
`s ECM voltage display` waits five seconds; switch to VIDA for a primary-screen screenshot.
`c idle engine running, P, doors unchanged` records a changed engine state and notes (prefer separate ZIPs for distinct conditions).
`q` finalizes and CRC-checks the ZIP. Review before sharing.

Manually save XPS/PNG to Intake if needed. Raw logs and screenshots may include VIN, adapter serial and session information; keep private. Collector v0.3 records new/changed files, not every old log; if a pre-existing VIDA cumulative log changes, the full bounded snapshot is preserved so the importer can split its sessions. Files larger than 32 MiB may be tail-only; save a complete copy separately if required. A captured log is not proof of an active fault or of validated scaling.
