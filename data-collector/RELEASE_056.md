# 0.5.6 — Service operation research and evidence

Start START_RESEARCH_CENTER.bat. SQLCMD default, process-only PowerShell consent and existing partial-export reporting retained. No SQL template changes.

New modes:
- Service operation plan: choose a verified SQL research ZIP, operation, new JSON filename. Generates candidate DTC clear or SRI documents with profile memberships and a pre/post-operation checklist. Catalog metadata is not a verified procedure.
- Compare service evidence: choose distinct chronological before/after Workbench hardware-labeled JSON exports, new JSON filename. Requires unique matching recorded VIN and successful generic response keys. Displays missing responders, stored/pending code changes and saved readiness maps. Does not prove reset/clear, full-module coverage, repair success or readiness completion. No SRI counter decoding. Source hashes are retained; keep original exports. Reports are private.

CLI examples (replace paths):
    py -3.8-32 service_research.py --plan "E:\research.zip" --operation "Service reminder reset" --output "E:\sri-plan.json"
    py -3.8-32 service_research.py --before "E:\before.json" --after "E:\after.json" --output "E:\clear-comparison.json"

Existing document extraction can retrieve explicit VCC references locally; review applicability before following a procedure. No new vehicle commands, ECU writes, programming or live capture behavior changes. Full SQLCMD correction from 0.5.5 not retested on physical SQL Server. Windows 7 acceptance pending.
