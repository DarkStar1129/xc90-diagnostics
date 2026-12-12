# XC90 Workbench 0.1.62.1 — GUI reliability candidate

See RELEASE_0621.md (current), RELEASE_059.md (shared-source baseline). Shared research modules are generated from an authoritative development tree; standalone execution is unchanged. Windows regression acceptance pending. Earlier sections are historical.

Reliability increment: see RELEASE_058.md. Launchers pause on failure or no-argument invocation (including Explorer double-click); set XC90_PAUSE_ON_EXIT=0 for unattended use, or =1 to force a pause. Original exit code is preserved. Windows behavior still requires acceptance.

New: retained TCM timelines and VIDA raw-shape inventory in SQL-backed diagnostic intelligence. Workbench Offline TCM dashboard opens a per-run plot when timed evidence is available. See RELEASE_057.md for acceptance and evidence limits.

Read RELEASE_056.md. New offline TCM dashboard and three-way historical freeze-frame correlation. Windows acceptance pending; no live changes. Earlier sections are historical.

# XC90 Workbench 0.1.55 — SQL-backed diagnostic intelligence candidate

Read RELEASE_055.md. New offline SQL-corroborated variant, D904 and historical fault research. Windows acceptance pending; no live changes. Earlier sections are historical.

# XC90 Workbench 0.1.54 — Volvo fault coverage candidate

Read RELEASE_053.md. New offline acceptance-summary CLI and saved-report review. Existing live-service interlocks unchanged. Windows acceptance pending. Earlier sections are historical.

# XC90 Workbench 0.1.52 — Offline runtime and release-integrity candidate

Read RELEASE_052.md. Python 3.14 x86 Workbench, x86/x64 offline CLI. New static preflight and shared-source integrity checks. **Offline acceptance only: W-01 service interlock defect remains open; do not initiate service operations or initialize/reset a registry.** Earlier sections are historical.

# XC90 Workbench 0.1.51 — Windows runtime migration candidate

Read RELEASE_051.md. Windows 10/11, Python 3.14 x86 for the existing Mongoose DLL. `CHECK_RUNTIME.bat` performs static checks; `Launch_Workbench.bat` pins x86. No new vehicle operations. Earlier sections are historical.

# XC90 Workbench 0.1.50 — Persistent service recovery (development candidate)

Read RELEASE_050.md before using. New persistent service interlock, offline recovery review and shared attempt restriction. No live manufacturer-specific operation; no physical testing authorized. Generic experimental clearing now refuses without a reviewed, initialized registry.

# XC90 Workbench 0.1.49 — Gated ECM candidate and offline acceptance review

Read RELEASE_049.md. New ECM service path is synthetic-driver-only and disabled in the distributed code. No vehicle tests authorized. Generic guard and transport serialization strengthened.

# XC90 Workbench 0.1.48 — Post-drive diagnostics

See RELEASE_048.md first. The ECM service candidate was removed by owner decision (2026-12-02); no new service operation is included.

# XC90 Workbench 0.1.47 — Safety hardening and recorded body diagnostics

See RELEASE_047.md. No new vehicle writes.

# XC90 Workbench 0.1.46 — Volvo service evidence and maintenance integration

**0.1.46:** Open Integrated workspace → Service functions / maintenance reset log → VIDA service evidence. Inspect a private finalized capture ZIP, optionally compare explicit historical SQL readouts, and link the observed operation to maintenance. No new live writes or replay permissions. See RELEASE_046.md.

Read RELEASE_045.md first. **First experimental live emissions clear; not physically validated.** Existing normal reads unchanged; no Volvo-specific erase, SRI ECU reset or key programming. Offline workspace: Integrated workspace > Service functions / maintenance reset log.

# XC90 Workbench 0.1.38 — Diagnostic reliability and analytics

See RELEASE_038.md for the new offline workspace and testing instructions.

# XC90 Workbench 0.1.37 — Maintenance and reliability center

See RELEASE_037.md for the new maintenance center, CSV import, repair evidence links and verified backup/recovery.

# XC90 Workbench 0.1.36 — Private service library

See RELEASE_036.md for current release instructions; RELEASE_035.md covers the retained recorded dashboard.

# XC90 Workbench 0.1.34 — Intelligent Fault Investigation

See RELEASE_034.md for the new offline fault investigation interface and Collector 0.4.5 support.

# XC90 Workbench 0.1.33

See [RELEASE_033.md](RELEASE_033.md) for the new network explorer, transport laboratory and SQL import. Keep previous release as fallback.

## Prior release documentation

# 0.1.32 — Offline diagnostic workspace

Extract to a new folder. Close older Workbench and back up research.sqlite3 before starting. Launch_Workbench.bat; stay disconnected. Open Session review > Research workspace. Import your existing successful VIDA SQL research ZIP first if not already imported. The private SQL export is not bundled.

- Measurement library: search by identifier, measurement, part number, variant, or module; filter by system; toggle favorites (stored in the existing local SQLite database). Exact definition rows are deduplicated; conflicting rows remain separate. Module grouping for metadata-only rows comes from variant associations established by matched observations, not a live compatibility claim.
- Evidence labels: Database matched (same-snapshot identity/address candidate); Metadata only (no such match); Observed / unresolved. Matched rows show provisional most-common sample interpretations and warnings. No live approval implied. Raw requests already matched in at least one snapshot are omitted from the unresolved list; audit still reports per-snapshot status.
- Recorded comparison: select two of the three bundled historical profiles; review last values, differences, counts and min/max/mean. Select a row for an elapsed-time scatter plot, with each series aligned to its own first sample. Missing data is blank, not zero. Single snapshots are not trends; means are sample averages, not time-weighted. Export creates a new CSV (will not overwrite an existing file).
- This is a separate offline workspace, not a new live dashboard or complete transport emulator. No new ECU commands, decoders approved for live use, or changes to existing transport.

Linux Tk smoke test passed; Windows 7 GUI and hardware retest pending. See VALIDATION_032.md.

## Previous release documentation (historical)

# 0.1.31 — Diagnostic definition engine

Windows 7 SP1 / 32-bit Python 3.8.10 target. Extract into a new folder, close 0.1.30, and back up `%LOCALAPPDATA%\XC90 Workbench\research.sqlite3` if present. Start Launch_Workbench.bat. Do not connect the vehicle for research.

1. Session Review > Knowledge DB seeds the four historical VIDA snapshots (211 distinct keys; overlapping captures are not summed). CEM/UEM raw samples from Nov 28 are omitted in the bundled snapshots; count and source-line metadata remain.
2. Import VIDA SQL research ZIP: choose your successful `XC90-VIDA-Research-20261128-140143-884098.zip` or new 0.4.1 archive. The original private SQL ZIP is not embedded in this release. An existing import persists automatically. All 586 definition rows and 176 freeze-frame rows from the successful archive are supported. Additional 0.4.1 tables are optional.
3. Definition audit (offline): inspect first/common/last captured samples matched by same-snapshot diagnostic identity and address. Text CarCom addresses are hex, numeric SQL types are decimal; unknown schema remains ambiguous. Headerless captures can lack identities. Do not promote a cross-session match automatically.
4. Recorded measurement replay: choose cold Nov 27, cold Nov 28 or idle Nov 28; play/pause/step/restart. Actual timestamped Workbench OBD/voltage samples, no hardware; fixed 4 samples/s, not original timing. This is measurement replay, not a J2534/CAN transport emulator.

CLI (from application folder):
```
py -3.8-32 main.py --vida-db-import "E:\XC90-VIDA-Research-20261128-140143-884098.zip"
py -3.8-32 main.py --definition-audit
py -3.8-32 main.py --recorded-replay nov28_idle
```
Use `--research-db` to select a separate .sqlite3 for research/audit.

All new decoded values remain provisional. The restricted AST parser allows only finite numbers, x, + - * / and simple integer AND; mixed mask/arithmetic, unsupported encodings, incomplete data and ambiguous packed-mask layout are held. Byte-aligned big-endian and MSB0 packed bit offsets are assumptions pending VIDA validation. No eval/exec or automatic live authorization. Ranges are advisories, not physical limits. Fault records remain historical and vehicle association unverified; implausible distance is flagged, not overwritten. No live transport/request code changed. Private database archives are not encrypted.

## Previous release documentation (historical)
# 0.1.30 — VIDA database intelligence

New offline SQL research ZIP importer, exact-identity candidate matching, raw fault and freeze-frame history, local metadata search and additive SQLite storage. See [VIDA_DATABASE_INTELLIGENCE.md](VIDA_DATABASE_INTELLIGENCE.md). No live diagnostic changes.

# 0.1.27 — cumulative debug evidence and capture conditions

- New **Inspect debug logs...** in CEM / Body inventories saved Mongoose debug messages and reconstructs the strict captured CEM key-response shape. Exact cumulative prefixes are excluded from new counts; truncated tails remain unverified.
- New **Capture conditions...** records user-reported ignition/engine, passenger door, lower hatch, charger and blower state for subsequent CEM/body reads. Defaults are unknown; update them when conditions change.
- Key evidence guidance now incorporates the supplied individual-field screenshots and stops requesting duplicate engine-off captures.
- Latest findings and the cumulative debug analysis are included. The seven live CEM/body checks succeeded; early TCM identity timeouts followed by successful reads are recorded as unresolved transient failures.
- No new live diagnostic requests or vehicle programming functions. Existing transport/recovery unchanged.

Extract into a new folder; retain 0.1.26 as fallback. Start with saved files; no car scan is required to try the new offline inspector. Windows 7/Python 3.8.10 32-bit remains the target.

# 0.1.26 — offline body comparisons and key evidence

- CEM / Body now has **Key evidence (saved)**. Review existing JSONs without connecting the adapter.
- Key evidence lists verified raw patterns, engine context, varying bits, missing mapping evidence, and a focused original-key-only VIDA capture plan.
- CEM comparisons show individual changed bit positions, without assigning security meanings.
- Body comparisons show codes present in both, newly returned, or no longer returned. Missing, incomplete, and failed latest reads remain unknown.
- Supplied 0.1.25 CEM and CCM captures are included as regression fixtures.
- Transport, CEM read commands, recovery procedure, and vehicle-write capabilities are unchanged.

Extract into a new folder and launch as before. Keep 0.1.25 as a fallback. Start offline with your saved reports. See KEY_EVIDENCE_GUIDE.md.

# Workbench 0.1.25

## Changes
- Recovery after CEM/body reads explicitly probes RPM (01 0C) and ECM voltage
  (01 42), even when initial supported-PID discovery failed. No valid replies
  means recovery remains unverified. Normal snapshot/polling support filters
  remain unchanged. Cancellation still prevents the recovery requests.
- Latest result appears first in CEM / Body review, with capture notes,
  post-read RPM and voltage, and engine recovery verification.
- CEM comparisons include these per-read engine observations and notes.
- E66C413E235308 is labelled as matching the captured VIDA start-approved
  reference. This is an exact raw-pattern match, not independent decoding of
  each security flag. Other patterns are not labelled as key faults.
- Added the supplied engine-off/idling recordings as regression fixtures.

## Install and test
Extract into a new folder and run Launch_Workbench.bat using your existing
Windows 7 / Python 3.8 32-bit setup. Keep 0.1.24 as fallback.
First open your saved engine-off and running JSONs under CEM / Body; use Compare
two JSONs to inspect notes, RPM, voltage and raw byte differences. The running
report has no VIN, so its vehicle-match warning is expected.
Next perform one normal live CEM key-status read and export JSON plus a screenshot.
There is no need to deliberately reproduce an initial connection failure.

## Verification and limitations
318 unit tests passed on Linux/Python 3.12, including the empty-discovery recovery
case, restricted recovery requests, normal snapshot filtering and saved-state
comparison. Python 3.8 grammar and ZIP integrity checks passed. Windows 7 GUI
and live 0.1.25 testing remain pending.
CEM body requests and raw decoders remain unchanged. No programming, fault
clearing, activations or new module requests were added. Body fault decoding
retains the narrow 0.1.24 layouts; status/counters remain unknown.


## Earlier release documentation

# XC90 Workbench 0.1.24 — body fault reporting

This release interprets the five selected body-module captures collected on
2026-10-29. Windows 7 / Python 3.8 32-bit / existing MongoosePro JLR driver remains
the target. No dependency or driver changes are required.

## What changed
- CEM / Body now has **Read selected body faults** (formerly raw capture).
- Validates the captured response CAN IDs for CEM 40, CCM 29, UEM 47, REM 46 and AUD 6D.
- Recognizes the observed single-frame empty AE1B reply and three-frame one-record
  layout. Displays the fault code and known VIDA-derived description.
- Preserves six undecoded status/counter bytes per record. Active/history status
  is unknown; a returned code does not establish a currently failing component.
- Retains AUD's observed 7EAE23 intermediate replies without discarding the later
  complete fault response. No meaning is assigned to those intermediate bytes.
- Saved 0.1.23 JSON files can be reviewed with the new decoder without the car.
- Adds fault_result to newly exported body fault checks and corrects their old
  CEM/key-only description. Review recomputes from raw frames rather than trusting
  a stored decoded result.

## Preserved behavior and limits
CEM key-status/ignition request bytes, response decoding, channel setup, bounded
capture duration, cleanup and engine recovery are unchanged. Reads remain
serialized. No erasing, programming, activations or new module requests are added.

Decoder support is deliberately narrow: unexpected source/metadata, malformed,
missing, duplicate/reordered frames, unsupported layouts, cancelled or failed
captures remain UNKNOWN. This is not a general multi-record Volvo fault decoder.
An empty reply means no records returned by this specific AE1B query; it is not a
whole-module or whole-car health certification. The raw capture status remains
in JSON for compatibility; fault_result carries the interpretation separately.

## Install / use
1. Extract to a new folder; keep 0.1.23 as fallback.
2. Launch_Workbench.bat uses the existing Python installation.
3. Offline: CEM / Body > Open saved JSON, then select one of your 0.1.23 reports.
4. For a live check, close VIDA, connect Workbench, select the desired module in
   CEM / Body and click Read selected body faults. Review the result and engine
   recovery, then Export JSON report.

## Next test
No more baseline captures are required. First review the saved reports offline:
CCM-00A1, UEM-0004, AUD-0002, and empty AE1B replies for CEM and REM should appear.
Then run one live CCM read with ignition II and engine off, export JSON and take a
screenshot. On a later session, repeat the existing CEM key-status and ignition
checks as a regression check. No driving is needed for these checks.

## Verification
313 unit tests passed on the development Linux/Python 3.12 environment, including
replay of the six supplied body-check records, negative framing/metadata cases,
AUD intermediates and existing CEM/transport tests. All Python files parsed using
Python 3.8 grammar. New Windows 7 GUI and live 0.1.24 validation remains pending.

## Source structure
xc90/body_faults.py owns pure offline response validation and interpretation.
xc90/body_review.py displays retained raw and decoded evidence.
xc90/session.py includes decoded results in new exports.
xc90/body_live.py retains the existing bounded capture transport.
tests/body_fault_fixtures.json preserves the body-check portions of your captures.

Run developer tests from this extracted folder:
    python -m unittest discover -s tests -q

## 0.1.28 — November 27 evidence and capture import

Extract this release into a NEW directory; keep 0.1.27 as fallback. Run
`Launch_Workbench.bat` with the existing Python 3.8.10 32-bit installation.
No new packages or drivers are required. Existing hardware operations and request
allowlists are unchanged.

Disconnect in Workbench before using Session review -> **Import VIDA evidence / ZIP**.
Select a vehicle-specific VIDA log or collector v0.1/v0.2 ZIP. ZIP import requires
exactly one vehicle-specific `XC90_<year>_<chassis>.log` source, uses the latest
captured snapshot for that path and checks its size/hash. Partial or unstable
snapshots are labeled. Use the collector's recovery utility for other files.
**Nov 27 baseline** displays bundled historical data; this is never a live scan.
Use Save displayed text to export the report. CLI examples (from release folder):

```bat
py -3.8-32 main.py --research-baseline
py -3.8-32 main.py --research-log "E:\XC90-Capture.zip" --research-csv "E:\inventory.csv" --research-json "E:\inventory.json"
```

The new parser inventories same-thread response pairs, known script/target matched
live parameter reads, positive F110 diagnostic identities, database mismatch
warnings and logged DTCs. Same-thread pairs are not necessarily successful reads.
Only the four observed live script/target pairs are cataloged; other scripts can
appear in the JSON without parameter definitions. Raw candidates have no automatic
engineering-unit conversion or new live authorization. Existing verified TCM
D904 temperature decoding is unchanged. Module inventory carries historical VIDA
variant warnings separately from the current response status. Fresh real voltage
samples below 12.0 V get an advisory, not a battery diagnosis or programming limit.

The bundled evidence is historical: 12,788 requests, 12,777 same-thread response
pairs (28 negative pairs), 83 candidate identifiers and 12,406 matched live reads.
The input was the November 27 vehicle-specific VIDA log. The archive and standalone
copy matched by SHA-256. The capture conditions are operator-supplied. No full
raw log, VIN, driver binaries or VIDA software is bundled. Raw diagnostic values
can still be vehicle-specific; keep reports private.

Offline tests: `py -3.8-32 -m unittest discover -s tests`. Linux automated tests
passed; physical Win7 GUI/adapter validation remains outstanding. No code attempts
vehicle writes, new diagnostic requests, or replay from imported logs.

## 0.1.29 — session-aware offline parameter knowledge library

- Session review: **Import VIDA evidence / ZIP** defaults to the latest named
  VIDA logsession; when multiple are present the GUI prompts for the exact
  timestamp. Absolute source line numbers are preserved. Earlier DTCs and
  measurements are no longer merged into the latest session. If the selected
  VIDA session predates the collector start, capture conditions are not assigned
  to it. Mixed engine states are flagged; collector checkpoints remain notes.
- **Nov 27 baseline** (83 keys, 12,406 matching responses) and **Cold baseline**
  (67 keys, 4,881 matching responses) are included. Combined 150 distinct keys
  across 11 modules. These are not necessarily 150 individual measurements.
- **Knowledge DB** creates/seeds a local SQLite library at
  `%LOCALAPPDATA%\XC90 Workbench\research.sqlite3` (home fallback). Importing
  evidence offers an explicit save prompt. Records preserve session hashes,
  source hashes, line references, observed identities, fault lists, raw samples
  and capture notes. Identical normalized sessions deduplicate; different/growing
  versions are preserved separately, never summed as independent response counts.
  The library reports distinct module/target/request keys. Back up the SQLite
  file when Workbench is closed. It is local and unencrypted; review before sharing.
- Only one existing named definition is seeded: identity-gated TCM D904. Its
  scaling limitations and compatibility remain unchanged; other keys stay raw.
- Module inventory displays SAS for the observed 0x32 target, while legacy
  operation names and transport allowlists remain unchanged. Historical
  UEM-0004 description added; this does not add a live UEM diagnostic request.
- UEM report (November 27): siren communication fault current-cycle detection;
  counters 0/229/230 as reported, frozen UEM 13.6 V while engine running. This
  historical fault is not proof of the siren hardware's cause.

Offline commands (from the extracted folder):

    py -3.8-32 main.py --research-cold-baseline
    py -3.8-32 main.py --research-library
    py -3.8-32 main.py --research-log "E:\capture.zip" --research-db "E:\research.sqlite3"
    py -3.8-32 main.py --research-log "E:\cumulative.log" --research-session "2026-11-27 22:58:51"

`--research-db` explicitly stores evidence; omit it for read-only CLI review.
`--research-library` initializes/seeds the selected DB if needed. GUI uses the
standard default path. No vehicle, DLL, or network access by the library.
No new live reads, replay, automatic GUI text extraction or decoder changes.
See NEXT_TEST_SESSION.md for the next cold and idle test sequence.


Latest release: 0.1.41. See RELEASE_041.md for new workflows and limitations.

Latest release: 0.1.49. See RELEASE_049.md for workflows and limitations.


## New offline Volvo fault coverage
See RELEASE_054.md for commands, scope, matching rules, and acceptance. No new live operations.


## 0.1.61 appearance and offline acceptance
Use Theme to cycle Light / Dark / Legacy and Text size to cycle 100–200%. At larger scales scroll vertically/horizontally to reach legacy controls. Voltage cards distinguish source and missing values. Existing diagnostic and service controls are unchanged. GUI launcher pauses only on failure unless XC90_PAUSE_ON_EXIT is set. See RELEASE_060.md.

## 0.1.61.1 offline acceptance

Extract to a new directory; keep vehicle disconnected. Full suite must report OK with zero skips and exit 0. Manual Windows GUI/launcher checks and independent review remain outstanding. Prior ZIP is the rollback. No stable or hardware validation.

## 0.1.62 optional sidebar

Launch normally (legacy interface is default). Select **Try sidebar** while disconnected and idle (Workbench) or while no task is running (Collector). Exit sidebar restores the original interface. This preference is session-only for the initial candidate. Existing workflows and guard rules are retained. No vehicle connection is required for acceptance. See RELEASE_062.md.
