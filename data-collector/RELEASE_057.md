# Collector 0.5.7 — Service operation validation

All collection and review tools remain passive/offline, with no vehicle
commands. The SQLCMD default, permission safeguards, 37-query SQL extraction
and partial-exit reporting are retained. Latest supplied SQLCMD archive had
37/37 successful queries and complete document catalog/applicability counts.
No new SQL queries were necessary.

Three graphical modes are added (22 total):
- DIM service reminder research: select verified SQL ZIP and new JSON output.
  Produces non-executable DIM service metadata and a blank manual observation
  worksheet. No counter values invented, no live decoding or reset.
- Review active service audit: choose Workbench 0.1.45 JSONL or evidence ZIP;
  validate sequence, raw sample consistency, recorded acknowledgments and
  available post-read evidence. An incomplete/uncertain audit is not success.
- Build active service bundle: choose original Workbench audit, original
  pre-service report and optional separately retained post-service report.
  The pre-report must match the audit's SHA-256 and size; output ZIP is new.
  Combined binary evidence capped at 32 MiB. Post-report is manually associated,
  not interpreted or independently proven to belong to the same operation.
  Workbench can review the ZIP and link its audit to maintenance.

CLI (replace example paths with actual filenames):
```
py -3.8-32 service_research.py --sri "E:\research.zip" --output "E:\sri-research.json"
py -3.8-32 service_research.py --audit "E:\service-audit.jsonl" --output "E:\audit-review.json"
py -3.8-32 service_research.py --bundle-audit "E:\service-audit.jsonl" --external "E:\before.txt" --post-report "E:\after.txt" --output "E:\service-evidence.zip"
py -3.8-32 service_research.py --audit "E:\service-evidence.zip" --output "E:\bundle-review.json"
```

Original source files remain private, not sanitized. Audit JSONL contains raw
VIN response and diagnostic information. Don't commit to GitHub. Bundle review
is integrity and consistency checking, not proof of repair or authentication.
No vehicle connection or new SQL extraction is needed to test the new features.
Use START_RESEARCH_CENTER.bat and see VALIDATION_057.txt.
