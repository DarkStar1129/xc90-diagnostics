# 0.1.62.1 — GUI reliability candidate

- Staged core/isolated GUI regression, explicit Windows opt-in, durable logs.
- Reduced probe windows; Collector persistent layout switch and owned timer cleanup.
- No new vehicle operations. Windows acceptance pending.

# Workbench 0.1.62 — optional sidebar development candidate

- Default-off optional sidebar, existing interface retained.
- Existing application state and execution paths reused.
- New synthetic GUI integration regression tests.
- Independent review deferred; no hardware validation.

# Workbench 0.1.61.1 — controller hardening development candidate

Lifecycle corrections N-01/N-02, bounded registry hardening, shell-ready mode/job models, shared voltage advisory, read-only SQL library job, architecture and GUI tests.

## 0.1.61

Read-only presentation/controller extraction, D-series release verification and accessibility corrections. No new vehicle operations. Retain prior ZIP for rollback. Windows manual acceptance and independent review pending.

## 0.1.60
- Release tooling hardening and shared Tk/ttk design foundation; legacy layouts retained with scrolling; Collector task groups, provenance and offline graph polish. Protected code and vehicle permissions unchanged.

## 0.1.59
- Single authoritative shared-source tree and deterministic release builder in development kit. Existing imports, launchers, diagnostics and service restrictions unchanged.

## 0.1.58
- Offline reliability increment: launcher/exit status, skipped-export warnings, streaming catalog, Workbench background review form and theme-aware timeline.
- Protected source and live permissions unchanged.

## 0.1.57
- Offline retained TCM recording timelines, per-run graphs and raw VIDA parameter inventory. Withhold all-ones ratio encoding.
- No new live requests or service changes.

## 0.1.56
- Offline catalog-qualified shaft speed, ratio and expected gear candidates; historical freeze-frame cross-check and text dashboard.
- No new live requests or service changes.

## 0.1.55
- Shared offline SQL intelligence; exact/fallback/near-match classifications; provisional D904 interpretation; explicit historical fault correlation.
- No transport or live service changes.

## 0.1.54
- Offline Volvo fault coverage and exact variant matching.

## 0.1.53
- Offline transport acceptance summary and saved-report responder/timeout classification.
- 13 new regression tests; no live transport or interlock changes.

## 0.1.52
- Offline runtime preflight v2, partial registry reporting and conservative WOW64 path warnings.
- Optional launcher pause, checked working directory, and shared-source SHA-256 drift verification.
- W-01 remains open pending explicit approval of protected service source; no service or transport changes.

## 0.1.49
- Approved restoration of the disabled ECM candidate; durable acceptance and response audit, deferred post-read on uncertain outcomes, separate guard and class capability, per-transport exclusion.
- Passive synthetic ECM audit review; no new live activation.

## 0.1.48
- Release-gated ECM-only service candidate; no new live capability enabled.
- Post-drive comparison, maintenance links and associated export bundle review.

## 0.1.45
- Dedicated, guarded experimental generic emissions broadcast clear with fresh preflight and post-read audit.
- Offline DIM SRI metadata and maintenance-linked audit / evidence bundle review.
- No manufacturer-specific clear or reset. Physical Windows and vehicle verification pending.

## 0.1.44
Offline service operation simulation, user-reported external reset log, maintenance integration and next-service scheduling. No live changes.

## 0.1.39
Integrated workspace, repair dashboard, module measurement filters, service search hints, light/dark preference, descriptive profile export and offline classic CAN inventory. No live changes.

## 0.1.38
Offline timeline/gauges, repair-linked recordings, structured parts, tracked backups and isolated fake-driver replay. No live changes.

## 0.1.37
Maintenance records, user-defined due dates/mileage, repair evidence links, CSV template/import, printable HTML and verified SQLite backup/recovery to new files. No live changes.

## 0.1.36
Private service-document ZIP import, bounded XML decoding, searchable local text, VCC/graphic references, graphic preview and original-file export, catalog command copy. No live diagnostic changes.

## 0.1.35
Recorded dashboards, custom presets, offline threshold event windows, service catalog, raw counter import.

# XC90 Workbench 0.1.34 — Intelligent Fault Investigation

See RELEASE_034.md for the new offline fault investigation interface and Collector 0.4.5 support.

# 0.1.33
- Offline historical network explorer with clickable modules.
- Scoped recorded J2534 fake driver and synthetic failure scenarios.
- Collector 0.4.4 optional body/freeze-frame metadata import.
- No new live requests or native driver changes.

# 0.1.32
- Offline measurement browser, system filters, persistent favorites and provisional sample previews.
- Recorded profile comparison, timestamp-based scatter plots and CSV export.
- No live transport or request allowlist changes.

## 0.1.31
- Same-session CarCom address matching, offline definition audit, Nov 28 evidence, historical measurement replay, optional 0.4.1 metadata. No live request changes.

# 0.1.30

- Offline Collector 0.4.0 SQL research import, metadata search and history.
- Conservative variant/address matching; raw scaling formulas and DTC/freeze-frame records.
- Existing diagnostic transport and allowlists unchanged.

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


---
## Historical notes

# 0.1.23 selected body fault captures

CEM / Body now provides a module selector (CEM, CCM, UEM, REM, AUD) and
Capture fault reply (raw). One fixed AE1B read is sent per click through the
validated 125k connection. It captures up to 3 seconds, with bounded receive
iterations/frame retention, then stops the periodic message, closes the channel,
reopens OBD and checks engine RPM/voltage. Existing 6C41 and 1A04 checks remain.

This release captures raw traffic, not decoded body fault codes. A completed
capture does NOT mean the selected module replied or that it is fault-free.
Raw frames include source IDs and flags in exported JSON. All frames passing
through the recorded filter are retained; no guessed module-source matching or
legacy fault multiframe decoding is applied. No new erase/programming commands.

First test: retain 0.1.22, extract this ZIP separately. Original working key,
stationary, ignition II, engine off, normal battery support. Close VIDA and
Toolbox vehicle checks. Connect, select CCM (29), click Capture fault reply (raw)
once, and export JSON. Send that JSON and the corresponding MonProJLR debug log.
Check engine recovery says verified. No drive or repeat VIDA scan is required.
If cleanup/recovery fails, export the failure and disconnect; do not repeatedly
retry. The other targets are available for later individual validation.

317 prior tests plus 2 new tests pass (319 total); the new test loops over all
five module targets. Python 3.8 grammar checked. Real hardware/UI testing of this
new operation is pending. Saved CEM review also displays raw fault captures;
CEM byte comparison remains limited to the two validated CEM parameter blocks.


## Earlier release notes

# 0.1.22
- Dedicated CEM / Body tab with current/saved check review and raw comparisons.
- State notes, failure evidence display, and independent engine-recovery result.
- Experimental fixed CEM 1A04 ignition-block read, with strict frame validation.
- Offline CLI CEM review/comparison and protected text export.
- 6C41 marked as passed in the supplied 0.1.21 car test; no key-flag decoder.

# 0.1.21
- Experimental one-shot live CEM raw status read based on the supplied API trace.
- Exact captured pins/config/filter/periodic setup, bounded receive, cleanup and
  OBD reopen. Session checks engine RPM/voltage afterward and retains evidence.
- GUI control and JSON body_checks history; no key enrollment or bit decoding.
- Fake-driver tests for success, failure, cancellation and cleanup/recovery.

# 0.1.20

- Group exact duplicate fault records in live-result formatting and offline summaries.
- Add two VIDA-backed vehicle-specific fault explanations.
- Add saved body-module log GUI/CLI inspection, fixed encoder and narrow CEM reassembly.
- Native body channel startup remains incomplete; no new live vehicle requests.

# 0.1.19

- Added current/saved offline fault summary, text export and CLI --fault-report.
- Latest retained attempt per fixed target/mask wins; failed reads remain unknown.
- Re-decodes raw replies; generic OBD kept separate; explicit coverage gaps.
- Updated BCM/DEM/Target 32 validation using supplied 0.1.18 hardware test.
- No new hardware requests, polling changes, key writes or code clearing.

# 0.1.18

- Add exact VIDA-observed fault reads (19 02 20) for BCM 01, DEM 1A and Target 32.
- Preserve raw DTC/status masks, unknown failures and the existing temporary-filter lifecycle.
- Keep CEM fault reads, cabin-network diagnostics and key programming unimplemented.
- Add key-system investigation notes separating transponder identity, CEM PIN,
  CEM IMMO PIN and remote pairing information.
- 275 tests pass; new fault paths await a Workbench car test.

# 0.1.17

- Add offline per-run TCM review: timer outcome, duration, recomputed raw counts,
  cadence, temperature range, retention, and post-run engine evidence.
- Add separate TCM CSV with snapshots/runs, raw request/reply, source and notes,
  explicit unknown/unattempted rows, and derived D904 C/F when supported.
- Protect source JSON paths and aliases; escape potential spreadsheet formulas.
- Qualify post-run ordering by laptop timestamps; clock inconsistency stays unknown.
- Update automatic timer validation from the morning 0.1.15 capture.
- 270 tests pass; no native driver, request allowlist, or timer changes.

# 0.1.16

- Add one-shot TCM temperature read with identity check and C/F card.
- Add source, raw bytes, sample age, stale and disconnected states.
- Derive bounded positive D904 values for the observed TCM software; leave
  negative/special encodings unknown and unobserved values provisional.
- Add offline C/F graphs from existing raw snapshots/timed runs, with raw-byte
  hover, min/max, missing-sample breaks, and no source-file modification.
- Add derived temperature to session review; raw JSON and engine CSV preserved.
- Record warm VIDA evidence and 0.1.15 manual-stop hardware validation.
- Add 15 focused tests (257 total). Windows 7 remains the target.

# 0.1.15 - Timed TCM recording and raw capture comparison

- Timed D904-only or ten-DID recording, 30-300 seconds in the GUI, with 2-10
  second pauses after scans. Monotonic deadline, Stop and partial error retention.
- Store the last five TCM runs separately from the recent-operation history;
  retain per-scan elapsed timing, raw request/reply evidence and capture notes.
- Persistent unsaved-TCM-run reminder; successful JSON export clears it.
- Offline A/B raw comparison uses latest attempted values, checks known VIN/source
  and TCM identity, and keeps failed latest readings unknown.
- Offline summary and review include timed runs without duplicate sweep counts.
- Mark raw requests verified by the supplied 0.1.14 car test; retain decoding limits.
- 242 tests pass. New timed loop and GUI controls still require hardware testing.

# 0.1.14 - Raw TCM parameter captures and offline summaries

- Add ten fixed TCM read identifiers seen repeatedly in the successful 2014D
  capture; one-sweep and D904-only operations, with user-entered capture notes.
- Validate reply headers/byte lengths while retaining unverified units/scaling.
  Raw bytes never become engineering measurements or decoded identity results.
- Add offline summaries for up to eight VIDA logs/Workbench JSON reports,
  preserving source/session order, unknown results and simulation labeling.
- Include raw data/notes in JSON and offline session review; no CSV/graph mixing.
- Mark all six identity paths tested based on the supplied 0.1.13 hardware report.
- 224 tests pass; actual logs yield 8,722 shape-valid selected TCM replies.
- New raw TCM requests still need Workbench hardware testing. No Celsius decoder,
  new fault filters, write commands or driver changes.

# 0.1.13 - Module inventory and voltage monitor

- Fixed six-address identification scan: ECM, CEM, TCM, BCM, DEM and unnamed target 32.
- New addresses use four identity requests with matching replies in supplied logs.
- Preserve partial/no-reply/stopped/aborted outcomes without claiming module absence.
- Large adapter-supply and ECU PID 42 displays directly below driver selection,
  with separate source, age, stale, unavailable, disconnected and simulation labels.
- Idle-only adapter sampling on the existing serial worker; no extra engine polling.
- Retain inventory and adapter voltage in JSON and offline session review.
- 208 automated tests pass. New hardware paths and Windows GUI layout await testing.
- No new manufacturer sensor decoding, fault filters or write operations.

# 0.1.12 - VIDA readout failures and recording save status

- Identify TCM replies preceding an overall VIDA readout failure within a session.
- Show logged release, conversion errors, reference-mode failures, specification
  exceptions and identification-script references without modifying VIDA.
- Persistent recording export reminder, cleared only by successful JSON export.
- Refresh in-app coverage and capture instructions for the latest evidence.
- 193 tests pass; all three supplied 2012D sessions recognized with four readout
  failures after TCM replies. Live protocol/recording/graph code unchanged.

# 0.1.11 - Offline TCM evidence comparison

- Compact TCM summary per VIDA session, retaining older/latest separation.
- Count all direct request services; distinguish reply types from disabled access.
- Surface incorrect session-profile warnings with original line/time references.
- Compare one to eight logs with an optional Workbench JSON, including identity
  consistency, filtered faults, source labeling and VIN-correlation warnings.
- New Session review button and offline command-line options.
- 182 tests pass; new summary reproduces the supplied October 16 findings.
- All live vehicle, timed recording and graph paths unchanged from 0.1.10.

# 0.1.10 - Timed/custom recordings and saved graphs

- Recording setup: duration presets, ignition/engine notes and per-run labels.
- Monotonic deadline checked between requests and bounded waits; record actual
  duration, user stop/error reason, sample count and missing-sample count.
- Custom PID selection restricted to supported, implemented engine measurements.
- Offline graph window with run/measurement selection, hover values and notes.
- Graphs break at missing data, run boundaries and configurable long gaps.
- New per-sample elapsed timing, run ID and sequence; explicit JSON sample gaps.
- JSON retains run metadata/notes; CSV appends timing/run/sequence columns.
- 170 tests passed; graph preparation verified for 155 series across 10 old reports.
- Windows GUI and real-adapter execution remain pending.

# 0.1.9 - Offline VIDA log inspector and GitHub research

- Inspect saved vehicle communication logs or VIDA.log from Session review/CLI.
- Separate sessions, correlate supported semantic read/reply records by thread,
  and show TCM evidence with line numbers. Missing replies remain unknown.
- Extract parameter-selection references and highlight TCM/profile warnings.
- Decode only already verified Workbench definitions; no inferred temperatures.
- Include GITHUB_FINDINGS.md with useful projects, limits and next priorities.
- No vehicle transport, request allowlist, decoder or polling changes.
- 152 local tests passed; Windows GUI testing remains pending.

# 0.1.8 - Offline recording comparison

- Compare two saved JSON files in Session review or via --compare-reports.
- Match module identities, Volvo fault filters, engine statistics and request timings.
- Show unknown for missing/failed latest reads; never substitute an earlier success.
- Reject conflicting VINs and mixed simulation/hardware; flag missing VINs.
- Preserve both source recordings when exporting, including file aliases/hardlinks.
- Retain 0.1.7 review features. No vehicle-request, driver, decoder or polling changes.
- 137 local tests pass; new Windows UI interactions remain pending.

# 0.1.7 - Offline session review

- New Session review tab: open saved JSON or review the current idle session.
- Communication outcomes, module identity/fault details and engine statistics.
- Readable text export and offline CLI; no vehicle transport imported by CLI review.
- Failed reads stay unknown; filters, source labels and retained-data limits remain explicit.
- Recognize successful 0.1.6 hardware validation; retain its vehicle request behavior.
- Add NEXT_CAPTURE.md for matched VIDA TCM temperature/log collection.
- 119 tests pass; Windows GUI/release hardware check remains pending.

# Changes in 0.1.6

- Add TCM (18) identification using the four recorded identity DIDs, plus
  recorded TCM fault mask 20. Reuse temporary ISO15765 filter handling.
- Add the recorded broader ECM fault mask 2E while preserving mask 0C.
  Keep each filter's results and scope explicit in the UI and JSON.
- Add Run read-only check: fresh RPM/voltage baseline, six module operations,
  fresh RPM/voltage verification afterward, and a complete exportable sequence.
- Preserve partial, failed, unknown and stopped checks; do not transmit more
  requests after Stop. Skip TCM faults if no TCM identity field decoded.
- Update provenance to reflect the successful 0.1.5 car tests.
- 105 tests pass; 54 recorded positive replies decode without errors.
  New 0.1.6 functionality still awaits real-car and Windows UI testing.

# Changes in 0.1.5

- Replace the visible raw-CAN candidate tests with recorded ISO15765 ECM (10)
  and CEM (50) identification: F110, F191, F18C and F188.
- Add ECM manufacturer fault reading using the observed 19 02 0C request;
  decode three-byte codes and preserve status and availability-mask bytes.
- Reuse the engine filter; add/remove a temporary CEM flow-control filter.
  Keep the existing ISO15765 channel open. No bus switching in the new path.
- Correlate physical replies by target and full identifier; handle pending,
  negative, malformed, missing and stopped reads without reporting a clean scan.
- Add readable results and detailed per-request JSON, plus three simulated
  manufacturer operations in the demo CLI. Preserve engine polling behavior.
- Correct documentation to incorporate the successful 0.1.3 / 0.1.4 car tests.
- 92 local regression tests pass; 18 recorded VIDA replies decode successfully.
  The 0.1.5 hardware path and native Windows UI still await the laptop test.

The entries below describe the releases when originally packaged. Their
historical testing status has since been superseded by the supplied car reports.

# Changes in 0.1.4

- Add monotonic adaptive live polling with priority intervals, measured bounded
  deadlines, retry backoff and recovery. Preserve a selectable fixed sweep.
- Add per-row age/stale indicators and request-rate/polling diagnostics.
- Add a separate experimental Volvo tab: fixed read-only fault-list and identity
  requests for three explicitly unverified candidate addresses.
- Implement bounded raw 29-bit CAN capture over standard J2534 protocol 5.
  Close the OBD channel before capture and reopen its original profile afterward.
- Decode only complete single-frame Volvo fault lists. Preserve multi-frame,
  malformed, interrupted or conflicting results as raw/unknown, not clean scans.
- Extend JSON exports and the fictional simulator. No new external packages.
- 70 local tests pass; hardware and native Windows UI verification outstanding.

# Changes in 0.1.3

## Faster polling

Finish after final replies from all configured response addresses. Keep full
response deadlines when replies are missing or pending. Process all messages
in each returned batch, including partial reads on timeout. Add completion
reason and first-final-reply timing to JSON request summaries.

The XC90 profile has one configured engine responder, 18DAF110. Its CAN IDs,
flags, flow-control filter, bitrate and native read wait remain unchanged.
Live groups now pause 0.5 seconds between sweeps instead of two seconds.

## More measurements

Add 18 supported scalar Mode 01 PIDs, bringing the total to 31. These cover
fuel pressure/level, timing advance, runtime, MIL/clear counters, purge,
barometric pressure, catalyst and ambient temperatures, absolute load,
commanded equivalence ratio and additional throttle/pedal positions.

New live-group selector: Engine overview, Fuel and trims, Air and throttle,
Temperatures, All supported. Snapshots read all implemented/advertised PIDs.
The simulator supplies labeled fictional data for every implemented measurement.

47 tests passed locally. All 13 prior hardware readings still decode identically;
all 31 implemented PIDs are present in the captured ECU support bitmap.
New measurements and faster polling await 0.1.3 testing on the car.

## 0.1.28 (2026-11-27)
- Added offline research import of vehicle-specific VIDA logs and both collector ZIP formats, with hash verification and bounded reads.
- Bundled November 27 evidence inventory; JSON/CSV CLI exports and session review buttons.
- Kept historical diagnostic variant lookup warnings separate from module response status.
- Added advisory for recent real supply readings below 12.0 V.
- Preserved all existing live request allowlists and verified temperature decoding.

## 0.1.29
- Session-aware offline importer, latest or explicitly selected logsession.
- Added seven module script/target associations and the 67-key cold baseline.
- Local SQLite evidence library with idempotent snapshot storage and capture notes.
- SAS display association and historical UEM-0004 description.
- Preserve existing vehicle communication, live operations and decoders.
