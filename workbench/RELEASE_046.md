# Workbench 0.1.46 — Manufacturer service evidence and maintenance integration

Base: released Workbench 0.1.45. This evidence-first release incorporates the December 1 VIDA capture analysis and Claude's review. New live Volvo-specific clearing and electronic DIM reset paths are deliberately NOT enabled. The existing experimental generic emissions clear remains available under its original guard, with added external report fingerprint checks and a cancellation check just before the native write. This is not a new clearance for vehicle writes or physical acceptance.

## Workflow

1. Disconnect the vehicle. Back up your existing research.sqlite3 with the maintenance center. Extract this release separately and use Launch_Workbench.bat (32-bit Python 3.8.10 on Windows 7).
2. Integrated workspace → Service functions / maintenance reset log → VIDA service evidence.
3. Select the finalized capture ZIP for a DTC clear or DIM SRI reset; choose the corresponding operation. Review before linking. The analyzer checks the driver request and matching terminal response without exporting raw frames. Intermediate replies are counted, missing or unconfirmed requests remain unknown.
4. Optional: attach one or two verified SQL research ZIPs with explicit before/after readout IDs, then Review. Choose matching readout type/workshop and chronological readouts. Same workshop is not VIN authentication; the association with the capture is manual. Do not use old readouts as evidence of the December 1 operation.
5. Link to an existing maintenance job, explicitly confirming the external VIDA operation. A DIM reset requires a completed, dated maintenance job. Source SHA-256 values and passive summaries are stored in the local SQLite database. No job completion or counter values are inferred. Duplicate capture/operation links are rejected. Use the existing Maintenance / reset record tab for external reset notes and next due date/mileage scheduling. It does not reset the DIM.
6. History / Export private JSON. Keep originals and exports private. These are not anonymized reports, authentication, or replay data.

## Passive comparison

Recognizes the observed high-speed physical clearing and low-speed raw CAN_PS clearing and DIM reset shapes. For ECM, AUD, CCM and UEM only, compares the last recorded matching pre-operation read and first matching post-operation read, with no intervening same-module operation. Reports listed/absent codes and changes to undecoded raw status/counter fields, not repair success. Other response layouts, missing frames, unverified writes and numerical SRI values are unknown. Shared/repeated driver snapshots are not independent operations. Read-only trace/replay allowlists are unchanged and explicitly tested against write-class requests.

## Review and privacy improvements

VIDA SQL search, library review, definition audit and startup theme lookup use an existing research database in SQLite read-only mode. They do not seed or create databases on review. Explicit imports and preference saves remain write actions to the local database. This does not certify every other GUI review path as read-only. Replaced the inherited real VIN in five existing test files with the synthetic identifier used by the GitHub repository. No newly captured private raw data, service-document bodies, or logs are bundled. Older bundled research fixtures are retained; do not publish them without a separate privacy/license audit.

## Validation and outstanding gates

431 automated tests passed under Python 3.13/Linux with Tk via Xvfb; Python 3.8 grammar checked. Actual December 1 capture replay-free analysis: 18 clear acknowledgments; one DIM reset acknowledgment. ECM, CCM and AUD codes absent on first matching post-read, UEM-0004 still present and undecoded raw fields changed. DIM numerical before/after counters remain unknown. No physical Workbench writes, Windows 7 or vehicle tests were performed. Physical voltage 11.8 V in the supplied screenshots is below the existing experimental 12.2 V minimum. Do not lower that guard based on VIDA success. Do not repeat reset/clear merely for development.

The prior proposed live-operation scope is deferred pending independent review of the exact new write guard and operation-specific prerequisites, including DIM identity/readback, module side effects, driver cancellation/error handling and power support. Retain CEM, SRS, TCM and all-system clearing as held. Native CachyOS live transport is unchanged. No programming/security access changes.
