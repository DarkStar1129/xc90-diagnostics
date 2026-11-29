# Data Collector 0.4.8 — Research coverage and quality

New offline REVIEW_COVERAGE.bat. Double-click and paste a private capture, SQL or service ZIP path. Or supply up to 16 archive paths. No vehicle, SQL Server or network connection required. Existing live collection and SQL extraction unchanged except version labels.

Example (replace filenames with actual paths):
```
REVIEW_COVERAGE.bat "E:\capture.zip" "E:\research.zip" --output "E:\private-coverage.json"
REVIEW_COVERAGE.bat "E:\research.zip" "E:\previous-research.zip" --aggregate --output "E:\sharing-counts.json"
```

Reports use existing bounded archive validators. They identify exact duplicate files (whole ZIP SHA-256), shared latest snapshot/chunk content (not proof of session overlap), capture warnings, query success/row counts and changes between SQL archives, selected variant definition/configuration coverage, exact body-module lookup candidates, conflicts, and candidate IDs missing extracted parameters. Service bundles get independent hash and extraction-status verification. Invalid archives are flagged without inventing data. Exact duplicates are not counted twice. Do not sum response counts from cumulative logs. A successful integrity check does not prove capture completeness.

Optional --evidence PATH (repeat up to eight times) accepts structured VIDA research JSON from Workbench, not a live diagnostic report. Example from Workbench folder:
```
py -3.8-32 main.py --research-log "E:\capture.zip" --research-json "E:\observations.json"
```
Then from collector folder:
```
REVIEW_COVERAGE.bat "E:\research.zip" --evidence "E:\observations.json" --output "E:\private-review.json"
```
It reports distinct module/target/request observations per snapshot with metadata matched, missing exported definition, no same-snapshot identity, unresolved identity/address, or unsupported request shape. Only exact single-identity and address matches are counted; schema determines numeric vs hexadecimal text addresses. Missing identity is not evidence of a missing definition. No automatic selection or live approval. No raw diagnostic values in the report. Private report includes filenames, source warnings, part numbers and candidates. --aggregate omits these and observation identifiers, keeps counts and dataset names; review even aggregate data before sharing. No full archive anonymization. Invalid archives or reported gaps return 1; fatal input failure returns 2. Output files must be new; source archives are unchanged.

Run START_SERVICE_RESEARCH.bat --allow-bundled-script for expanded SQL; EXTRACT_SERVICE_DOCUMENTS.bat for selected VCC references. Physical Win7/SQL validation of 0.4.6/0.4.7 queries remains pending.
