# Workbench 0.1.30 — VIDA database intelligence

Extract into a new folder; retain 0.1.29. Back up the existing local knowledge SQLite file while Workbench is closed before first import. Default database is `%LOCALAPPDATA%\XC90 Workbench\research.sqlite3`. The existing schema version remains 1; SQL research imports live in a new additive table and do not alter prior observations or the existing identity-gated live definition. Exact repeat CSV payloads are deduplicated; different payloads are retained as separate exports. Export creation metadata from the first identical import is retained. No new live requests are enabled.

## Use
- Run Collector 0.4.0 START_VIDA_RESEARCH.bat on the VIDA PC; see its research guide. No vehicle connection required.
- In Workbench (disconnected), Session Review > Import VIDA SQL research ZIP. Confirm local storage of raw data. Review per-dataset status, matches, definition counts and fault history. Search SQL metadata by module name, diagnostic part number, variant ID, parameter name or identifier (300 rows maximum). VIDA SQL research history re-renders stored exports against current evidence. Save the displayed review using existing Save Review feature.
- Ordinary VIDA capture import is unchanged; SQL research ZIP uses its own importer.

CLI examples (from extracted folder):
```
py -3.8-32 main.py --vida-db-import "E:\XC90-VIDA-Research-example.zip"
py -3.8-32 main.py --vida-db-library
py -3.8-32 main.py --vida-db-search "Transmission"
py -3.8-32 main.py --vida-db-import "E:\XC90-VIDA-Research-example.zip" --research-db "E:\research-test.sqlite3"
```

## Evidence matching
Only observed read-family identifiers from the saved evidence inventory are considered. The exact diagnostic part number must occur at the same logical target in the same saved log snapshot, and a variant's parameter identifier must match. Address corroboration requires explicit hexadecimal or a numeric SQL column with decimal representation; unprefixed textual addresses remain unverified. Matching address/identity metadata is still only a candidate: bus, service, byte/bit layout, software variant, scaling, and VIDA displayed values require validation. Duplicate block fields are preserved rather than collapsed. No cross-target or near-match substitution; unknown modules remain unmatched. This conservative rule means low-speed body modules lacking same-target diagnostic part numbers may require later evidence. The search can still inspect their catalog variants and guide a targeted re-export using Collector --variant-ids.

The importer stores raw formula strings, never evals them, and does not promote imported definitions to the live request allowlist. Database definitions are not proof a given ECU will answer a request. The existing 150 keys/17,287 responses remain historical evidence, not 150 newly decoded parameters.

## Fault history
Readout ID, timestamp, raw DTC, status, permanent status, mileage and per-fault freeze-frame names/values are preserved. The latest 100 readout IDs from the source VIDA installation may belong to more than one vehicle. This release does not infer VIN association, active/intermittent status or fault chronology across different installations. Missing queries or freeze frames are not interpreted as no fault. Unlinked freeze-frame rows remain in stored data. Do not treat this historical view as a current live scan.

## Integrity and privacy
ZIP member names are restricted to the schema, member hashes and row counts verified, duplicate/unexpected entries rejected, bounded to 64 MiB data plus a small manifest. No extracted paths are written to disk. Hashes establish integrity, not authenticity of the SQL source. Database records, logs and exports are unencrypted; review before sharing. A large import can temporarily block the desktop review UI; no adapter is connected during this operation. Full SQL schema compatibility, actual database extraction and desktop GUI behavior on Windows 7 remain untested until the first local run.
