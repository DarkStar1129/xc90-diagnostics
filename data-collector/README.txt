XC90 Diagnostic Data Collector 0.7.4.1 — GUI reliability candidate

See RELEASE_0741.md (current), RELEASE_071.md (shared-source baseline). Shared research modules are generated from an authoritative development tree; standalone execution is unchanged. Windows regression acceptance pending. Earlier sections are historical.

Reliability increment: see RELEASE_070.md. Launchers pause on failure or no-argument invocation (including Explorer double-click); set XC90_PAUSE_ON_EXIT=0 for unattended use, or =1 to force a pause. Original exit code is preserved. Windows behavior still requires acceptance.

New: retained TCM timelines and VIDA raw-shape inventory in SQL-backed diagnostic intelligence. Workbench Offline TCM dashboard opens a per-run plot when timed evidence is available. See RELEASE_069.md for acceptance and evidence limits.
Read RELEASE_068.md. Extended SQL-backed diagnostic intelligence. Retains 0.6.7.1 Windows hotfix. Windows acceptance pending.

XC90 Diagnostic Data Collector 0.6.7.1 — Windows compatibility hotfix candidate
Read RELEASE_0671.md. Offline timestamp and path-test corrections. Windows acceptance pending.

XC90 Diagnostic Data Collector 0.6.7 — SQL-backed diagnostic intelligence candidate
Read RELEASE_067.md. New offline catalog review task. Windows acceptance pending; no vehicle commands. Earlier sections are historical.

XC90 Diagnostic Data Collector 0.6.6 — Volvo fault coverage candidate
Read RELEASE_065.md. Dedicated Workbench export folder, structural export validation, historical archive verification and VIDA filename recognition. Windows acceptance pending. Earlier sections are historical.

XC90 Diagnostic Data Collector 0.6.4 — Runtime and release-integrity candidate
Read RELEASE_064.md. Windows Python 3.14 x64. Shared-source drift check and static preflight v2. Launchers pause on no-argument invocations or failure; XC90_PAUSE_ON_EXIT=0 suppresses pauses for automation, =1 forces a pause. Earlier sections are historical.

XC90 Diagnostic Data Collector 0.6.3 — Windows runtime migration candidate
Python 3.14 x64; CHECK_RUNTIME.bat; START_RESEARCH_CENTER.bat. Read RELEASE_063.md. Earlier sections are historical.

XC90 Diagnostic Data Collector 0.6.2 — Passive service recovery review
Read RELEASE_062.md. START_RESEARCH_CENTER.bat. No vehicle commands or registry unlocking.

XC90 Diagnostic Data Collector 0.6.1 — ECM candidate acceptance and evidence review
Read RELEASE_060.md. START_RESEARCH_CENTER.bat.

XC90 Diagnostic Data Collector 0.5.9 — Evidence reliability
Read RELEASE_059.md. START_RESEARCH_CENTER.bat.

XC90 Diagnostic Data Collector 0.5.8 — Manufacturer service research

0.5.8: Research Center adds Manufacturer service evidence and VIDA readout comparison. Capture checkpoints report driver log freshness and size. No new vehicle requests, SQL changes or replay permissions. See RELEASE_058.md.
Read RELEASE_057.md. Start START_RESEARCH_CENTER.bat. All previous batch tools remain available.

XC90 Diagnostic Data Collector 0.5.0 — Graphical research center
Read RELEASE_050.md. Start START_RESEARCH_CENTER.bat. Existing batch tools remain available.

XC90 Diagnostic Data Collector 0.4.8 — Research coverage and quality
Read RELEASE_048.md. REVIEW_COVERAGE.bat compares existing archives offline.

XC90 Diagnostic Data Collector 0.4.7 — Targeted service documents
Read RELEASE_047.md. EXTRACT_SERVICE_DOCUMENTS.bat --vcc VCC-123-1 (example only).
See RELEASE_046.md for existing service metadata research. START_SERVICE_RESEARCH.bat (offline VIDA), CHECK_ENVIRONMENT.bat, SHARING_SUMMARY.bat.

XC90 Diagnostic Data Collector 0.4.5 — Expanded SQL research
See RELEASE_045.md. Double-click START_EXPANDED_RESEARCH.bat for the 22 explicit variant IDs.

XC90 Diagnostic Data Collector 0.4.4 - structured trace and expanded SQL research
See RELEASE_044.md for INDEX_TRACE.bat and REVIEW_BODY_VARIANTS.bat.
Keep 0.4.2 as fallback.

--- Prior release notes ---
XC90 Diagnostic Data Collector 0.4.2 - Archive preflight

Live collection and SQL extraction are unchanged except the version label.
New CHECK_ARCHIVE.bat: double-click, paste the capture or SQL ZIP path, press Enter.
Alternatively: CHECK_ARCHIVE.bat "E:\path\capture.zip"
No vehicle connection or PowerShell is needed for checking an existing archive.
Checks ZIP CRC, research manifest hashes and CSV row counts, or latest capture
snapshot chains and SHA-256. Flags missing Workbench exports, driver logs,
headerless/partial logs, unfinished sessions, query failures and empty datasets.
Integrity success is not completeness; old snapshots are not all reconstructed.
Exit codes: 0 no reported gaps, 1 warnings, 2 invalid/unreadable archive.
Review private content before sharing. No extraction or file modifications.

For new SQL extraction use START_VIDA_RESEARCH.bat as before. PowerShell remains
recommended; expanded 0.4.1 queries and SQLCMD fallback still need Windows testing.

--- Previous release notes (historical) ---
XC90 Diagnostic Data Collector 0.4.1 - Windows 7 / Python 3.8.10

START_VIDA_RESEARCH.bat now prompts for explicit YES before allowing the reviewed
bundled PowerShell script for its process. No system policy change. The tested
0.4.0 hotfix connection string is preserved. Close VIDA and Workbench; disconnect
vehicle and leave local SQL Server running. Use the original working SQL archive
for Workbench 0.1.31 and run this collector for extra research records.

Recommended command from this directory (or double-click and type YES):
START_VIDA_RESEARCH.bat --allow-bundled-script --variant-ids 2015,1323,416,1604,573

Alternative (experimental, no PowerShell):
START_VIDA_RESEARCH.bat --backend sqlcmd --variant-ids 2015,1323,416,1604,573

Both backends use local integrated Windows authentication and fixed SELECTs.
SQLCMD alternative uses Unicode/hex framed rows to avoid delimiter corruption.
It has mock/encoding tests, but no real SQLCMD export test. Prefer PowerShell
because hotfix1 worked on your PC. If optional queries fail, upload partial ZIP.
New optional tables: ecu_info.csv (no serial number), enum_values.csv (raw labels,
comparison operator), fault_details.csv (raw symptom/active/counter-use fields).
History scope is the selected readout/workshop cohort, not a proven VIN match.
Extra body variant IDs require review before explicit selection; not auto-approved.
Actual numerical fault counters and complete enumerated mappings are not guaranteed
by the available schema. No arbitrary procedure/security/credential extraction.

Live capture: START_COLLECTOR.bat. Hood, doors, hatch are new prompts. Root-level
XC90 timestamped exports on the same drive as the collector are now detected,
without recursing into the drive. Save JSON and CSV there or enter their actual
folder when prompted. summary.json now lists missing Workbench exports, possible
rotation/overwrite, partial/headerless logs, and observed CarCom lookup candidates.
These are warnings, not proof of full capture; old rotation chains are retained.
Raw logs and history are private; review before sharing. No original logs deleted.

--- Previous release notes (historical) ---
XC90 Diagnostic Data Collector 0.4.0 — Windows 7 / Python 3.8.10

Install in a new folder, separate from 0.1.0. Run START_COLLECTOR.bat.
No pip packages, admin access, vehicle commands, or internet are required.
Use one diagnostic application at a time. Park securely; engine-running tests
outdoors. Fully charge the battery before extended diagnostics.

1. Start collector before VIDA, select any optional Workbench or driver log
   directory, and enter ignition/engine/door/hatch/charger/blower conditions.
2. Open VIDA, perform read-only diagnostics, and use console commands:
   m ECM voltage; key II; engine off; displayed 12.2 V
   s TCM oil temperature 26 C
   q
   m marks a labeled checkpoint. s waits five seconds for you to switch to VIDA,
   captures the PRIMARY screen as a PNG in Intake, then makes a checkpoint.
   Screenshot requires Windows PowerShell and System.Drawing; not tested on Win7.
   If it fails use Print Screen/Paint to save a PNG to Intake manually.
   Avoid showing credentials or other personal information on the screen.
3. Save any manually exported Mongoose debug log, screenshots, or VIDA exports
   to Intake before q. The verified ZIP is in Sessions. Review before sharing.

New driver discovery recognizes MonProJLR_*.txt, including shallow searches of
TEMP/TMP, Desktop, Documents, Downloads, public equivalents, and collector folder.
Existing VIDA and Drew Technologies roots and registry-based DLL path discovery
remain. Shallow discovery searches ONLY the matching driver filename. If your
actual debug file is elsewhere specify its directory when prompted, or save it
into Intake. Discovery does not turn on driver logging. It will not collect
messages that the driver does not write to a file. A live GUI-only log still
requires manual export. Some search folders may not exist; this is normal.

Capture format 2: stored chunks are content-addressed by SHA-256. A full bounded
snapshot is read when a file changes. Only the new suffix is stored if its entire
previous prefix hash matches and the inode is unchanged. Rotation, rewriting,
partial/unstable snapshots or excessive chain length fall back to a new snapshot.
The limit is 32 MiB per read and 192 MiB unique archive payloads per session.
Oversized text logs may be tail-only; oversized structured files are skipped.
Automatic checkpoint every 30 seconds, stop after 60 minutes by default.
The collector does not lock application files and cannot guarantee a complete
trace if an application rotates between checkpoints or if limits are exceeded.

Inspect or recover archives offline (formats 1 and 2):
  python capture_archive.py "Sessions\XC90-Capture-example.zip"
  python capture_archive.py "Sessions\XC90-Capture-example.zip" --recover "Recovered-Session"
Recovery verifies chunk hashes and final captured-byte hash, writes into a NEW
folder, and prefixes filenames with a number to avoid collisions. It recovers
latest captured bytes per source path; missing/partial files are not invented.
Workbench 0.1.28 can directly import the vehicle-specific log from either ZIP
format; older Workbench versions require recovery first. Do not interpret an
individual incremental evidence chunk as a complete log.

Options: --workbench PATH, --driver-log PATH, --vida-log PATH, --interval SECONDS
(10-600), --minutes N (1-180), --age-hours N (0-168). Narrow folders only.

Privacy: raw log and screenshot content is NOT automatically redacted. Logs may
include VIN, serials, Windows paths and VIDA session data; inspect before sharing.
This tool does not inspect process memory, load adapter DLLs, send or replay CAN,
modify registry, activate components, reset faults, or program the vehicle.

Inherited validation: 8 automated tests passed on Linux including verified append chains,
rewrite/rotation, discovery filters, limits, locked file retry and archive CRC.
Python 3.8 syntax checked. Real Windows discovery and screenshot still need testing.

=== 0.3.0 changes ===
Use a new folder; keep 0.2.0. Default CLI mode now records file signatures at
baseline and skips pre-existing unchanged files, including Intake. Start BEFORE
the diagnostic application and place new manual exports into Intake after
baseline. --include-history restores the old recent-history behavior.
Existing cumulative logs that change are collected as bounded full snapshots
first, then verified append deltas. The format remains 2. Baseline exclusion
is not deletion. No metadata-only row is treated as a captured file.
Default C:\DrewTech\Logs discovery plus filename-restricted Workbench JSON/CSV
search in Desktop, Documents, Downloads and their immediate subdirectories.
Select the actual Workbench export folder explicitly if you save elsewhere.
XPS/OXPS reports are accepted in Intake, not automatically opened or parsed.
At launch record application, engine state and free-text conditions. Each
checkpoint retains its state. c off|idle|unknown [notes] updates the state;
p MODULE|displayed name|value|unit records a manual observation, not a decoded
measurement. s remains explicit screenshot capture. See NEXT_TEST_SESSION.md.
No automatic extraction of VIDA GUI labels, no GUI collector, no redaction.
Windows 7 execution of this release and screenshot still need validation.

=== 0.4.0 changes ===
Separate START_VIDA_RESEARCH.bat launcher for local read-only SQL exports.
See VIDA_DATABASE_RESEARCH.md for the first-run steps and troubleshooting.
No car or adapter needed. Existing live capture behavior retained.


Latest release: 0.5.3. See RELEASE_053.md for new workflows and limitations.

Latest release: 0.5.4. See RELEASE_054.md for workflows and limitations.

Latest release: 0.5.8. See RELEASE_058.md.

Latest release: 0.6.1. See RELEASE_061.md.

New: ECM candidate audit acceptance in the Research Center. Read RELEASE_061.md.


## New offline Volvo fault coverage
See RELEASE_066.md for commands, scope, matching rules, and acceptance. No new live operations.


## 0.7.3 appearance and offline acceptance
Use Theme to cycle Light / Dark / Legacy and Text size to cycle 100–200%. At larger scales scroll vertically/horizontally to reach legacy controls. Use the group selector or All tasks (legacy) to reach all original tasks. GUI launcher pauses only on failure unless XC90_PAUSE_ON_EXIT is set. See RELEASE_072.md.

## 0.7.3.1 offline acceptance

Extract to a new directory; keep vehicle disconnected. Full suite must report OK with zero skips and exit 0. Manual Windows GUI/launcher checks and independent review remain outstanding. Prior ZIP is the rollback. No stable or hardware validation.

## 0.7.4 optional sidebar

Launch normally (legacy interface is default). Select **Try sidebar** while disconnected and idle (Workbench) or while no task is running (Collector). Exit sidebar restores the original interface. This preference is session-only for the initial candidate. Existing workflows and guard rules are retained. No vehicle connection is required for acceptance. See RELEASE_074.md.
