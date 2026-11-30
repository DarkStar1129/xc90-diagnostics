# Workbench 0.1.45 — Guarded experimental emissions clearing and DIM research

**This is the first release with a live state-changing prototype.** Ordinary
read-only OBD and Volvo request allowlists are unchanged. There is no general
write console, manufacturer-specific fault erase, DIM reset, adaptation reset,
key enrollment or remote pairing. The new generic emissions clear is NOT yet
validated on a physical vehicle; use VIDA for routine service until validated.

## Experimental generic clear

The Engine codes tab has an Experimental emissions clear button. It is disabled
when disconnected, busy, in simulation, or after an attempt on that connection.
The dedicated path implements the standardized SAE J1979/ISO 15031-5 Service 04
functional request on the existing 29-bit/500 kbit/s profile. It is an emissions
broadcast, not a guarantee that only the ECM will act. The existing configured
response filter verifies only ECM 18DAF110. Other emissions ECU effects are
unknown; this is not VIDA all-system clearing. A 44 response is required for
reported acknowledgment. No automatic retry, including on timeout or native error.

Reference: ISO 15031-5:2006 section 5.3.1 and SAE J1979 Service 04. The privately
exported VCC-165828-1, VCC-124168-1 and VCC-319915-1 describe VIDA service-level
requirements and consequences, not the wire-level operation used here.

Do NOT clear codes just for testing or to conceal defects. Preserve complete
VIDA pre-service evidence, including freeze frames, status, counters and
readiness. Clearing may erase that evidence and reset emissions readiness.
The prototype does not automatically collect a complete freeze-frame report,
permanent DTCs, or every responder. The selected original external report is
hashed, not authenticated or parsed; keep it. No repair success or inspection
readiness claim is made by the application.

If a justified operation is eventually tested, park, apply the parking brake,
select P, use ignition II with engine off and stable battery support suitable
for vehicle diagnostics. Close VIDA; never use two diagnostic clients at once.
Select the experimental button, acknowledge scope, enter the actual VIN,
select the saved external evidence and a NEW private JSONL audit path.
The read-only preflight requires matching VIN and historical ECM diagnostic
identifier 30788964 AA, zero RPM and speed, fresh adapter/ECM voltage in the
conservative project range 12.2–14.8 V (not a Volvo specification), valid stored,
pending and monitor responses, and at least one observed generic DTC. User
confirmation supplies Park/brake/ignition/battery condition; those are not all
independently sensed. Low voltage, unknown values or missing replies refuse.

A second confirmation displays the captured faults and readiness. Type
CLEAR EMISSIONS only if the scope and consequences are acceptable. The
preparation expires after 120 seconds, is single-use, and rechecks the
same VIN, identifier, DTCs and readiness and fresh safety measurements. The
prepared audit must remain unchanged. The armed event is flushed/fsynced
before any possible write. The code attempts exactly one Service 04 request.
Stop before transmission cancels; stop during/after a native call cannot undo
it. On uncertainty, retain the audit, inspect the car and rescan, never blindly
retry. A positive response plus an empty post-read describes only observed
stored/pending codes from the configured ECM. The previous generic UI fault
scan is invalidated after the attempt; use Read engine codes again.

## Service reminder / maintenance

Integrated workspace > Service functions / maintenance reset log > Active
evidence / DIM research. The metadata report selects the service-related
alternate parameter rows for historical DIM variant 1267, diagnostic number
30786406 AA. It retains original labels, scaling and provenance; no alternate
block decoding or live reads are enabled. BLOFF is not assumed readable.
Blank observations are unknown. The private VCC-102423-1, VCC-293463-1 and
VCC-157223-2 procedures document external manual/VIDA SRI reset; consult the
imported applicable document, including shutdown requirements. Perform actual
maintenance first; do not reset solely for software testing.

The existing Maintenance / reset record tab logs externally performed SRI
resets and next due date/mileage. The new tab independently checks a private
active audit JSONL or Collector 0.5.7 evidence ZIP, exports the review, and
links a reviewed operation to an existing maintenance job in SQLite. The
original audit and external evidence must be retained. No maintenance job is
automatically marked completed. One linked record per audit hash. History is
included in ordinary SQLite backups. This review checks structure and raw
field consistency, not authenticity or full-car success.

## Installation and validation

Extract to a new directory, keep 0.1.44 as fallback, close Workbench and back
up the research.sqlite3 database before launch. Launch_Workbench.bat. Keep
the adapter disconnected for initial acceptance. All new offline functions
work with the existing SQL and six service-document exports. The release
contains no newly imported private SQL or factory document files.

Linux tests use a fake J2534 DLL, not real vehicle hardware. Physical Windows
7 and vehicle tests remain outstanding. See VALIDATION_045.md.
