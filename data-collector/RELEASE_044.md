# 0.4.4 — Structured trace evidence + expanded VIDA SQL research
Combines planned 0.4.3 and 0.4.4. Keep 0.4.2 as fallback. No new dependencies.
Live capture, archive preflight, the hotfix SQL connection string and existing SQL queries
remain available. Disconnect from car for SQL and offline tools. Close VIDA and Workbench,
leave SQL Server running. PowerShell process-only opt-in still required, no persistent policy change.

## Structured trace review
Double-click INDEX_TRACE.bat, enter a MonProJLR TXT or capture ZIP. For a fixture output:
```
INDEX_TRACE.bat "E:\MonProJLR_example.txt" --output "E:\trace.json"
INDEX_TRACE.bat "E:\Capture.zip" --output "E:\trace-bundle.json"
INDEX_TRACE.bat "E:\Before.zip" --compare "E:\After.zip"
```
Compare counts, not normalized rates; overlapping/cumulative logs may duplicate activity.
The indexer groups supported exchanges by channel and write, tracks source-line and elapsed
call timestamps, voltage samples and API/error counts. Valid replies inside ERR_TIMEOUT
batches are retained; transmit/start indications, mismatched responders, unsupported requests,
unconfirmed writes, truncated and malformed replies are excluded from scoped fixtures.
Original input untouched. ZIP reconstructs latest hashed snapshots only. Timeline resets
are marked by segment. Source SHA-256 retained. The export is deliberately narrow: only
ordinary OBD, the ten fixed TCM raw reads and approved high-speed DTC masks. No VIN/identity,
security/authorization traffic, arbitrary frames, serials, source paths or raw full logs in fixture.
This is privacy-by-minimization, NOT a general anonymizer, and DTC/operating data may still be sensitive.
Review before sharing. Workbench 0.1.33 imports the JSON; multiple traces are selectable.

## Expanded SQL research
```
START_VIDA_RESEARCH.bat --allow-bundled-script --variant-ids 2015,1323,416,1604,573
```
Uses local Windows authentication and fixed SELECT queries. Added body_configs (selected
body ECU families in the variant catalog, including address/config metadata, not vehicle
compatibility) and freeze_frame_index (raw paramId/blockId linking metadata). Existing
ECU history, enum values and fault detail exports remain. SQLCMD backend also has new queries.
History is bounded to latest 100 readout IDs and may include other vehicles. Review before sharing.
`--skip-history` skips readouts/faults/freeze frames/history-related tables.

## Body-module candidate discovery
Double-click REVIEW_BODY_VARIANTS.bat and enter the SQL ZIP path, or add captures:
```
REVIEW_BODY_VARIANTS.bat "E:\Research.zip" --capture "E:\Capture.zip" --output "E:\body-candidates.csv"
```
Repeat --capture for more sources. --module CCM (or REM, UEM, CEM, etc.) filters the report.
Exact diagnostic part + variant ID recorded in VIDA logs or history is marked evidence
candidate; a catalog entry without that association is catalog-only. Historical part-only
matches are identified as such, conflicts flagged. No nearest-number matching or automatic
variant substitution. The latest old SQL ZIP plus two Nov 28 archives yielded 526 catalog
rows and 17 lookup-supported candidates (several competing candidates in some families).
New body_configs not available in that old export; addresses blank until extraction.
Review correct vehicle/session identity before requesting additional variant definitions.
After review, pass selected numeric IDs in --variant-ids for the ordinary REID parameter
and enum extraction. No security data, vehicle commands or live authorization introduced.

## Testing / limitations
The added SQL query templates were checked against the existing real schema and mocked
backend, not executed against a live Windows SQL instance. Check status.csv for errors.
Existing successful SQL export is compatible. No change to the live collector logic beyond
version marker. The structured index is a separate offline step, not auto-run on capture.
No PCAPNG exporter or GUI collector in this release. No complete capture/privacy guarantee.
