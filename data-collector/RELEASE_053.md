# Collector 0.5.3 — VIDA schema intelligence

## Start
Disconnect vehicle, close VIDA and Workbench, leave SQL service running. Extract into a separate directory. Run START_SERVICE_RESEARCH.bat --allow-bundled-script only after reviewing the bundled PowerShell script, or use --backend sqlcmd. START_RESEARCH_CENTER.bat also exposes the expanded preset. Output in Research. Verify with CHECK_ARCHIVE.bat. Send partial exports privately even if some queries fail.

## Changes
- Corrected StatusIdentifier.fkDtc and FaultCounter.fkDtc joins. FreezeFrameParam.fkDtcId unchanged. Preserve original status names/text and counter text IDs. Actual follow-up extraction demonstrated these column names.
- Model/year tables now read BaseData Description. ServiceRep DocumentProfile.profileId joins BaseData VehicleProfile.Id, then model/year. Exact XC90 and 2007 description filtering. Targeted VCC extraction uses the same candidate join; ambiguous or zero results fail closed.
- Add profile_join_check, basedata_profile_schema, document_applicability, block_type_coverage, alternate_layouts. The latter is capped at 20,000 rows; coverage counts help identify omissions. No document body or images in standard research. Profile records capped at 5,000 rows; do not assume exact engine/transmission/chassis applicability. New service join is schema-supported but not yet executed on actual SQL Server.
- Expanded preset adds DIM 1267 and ICM 1722 to previous 22 explicit IDs, total 24. Existing REID parameters remain unchanged. REOFF/BLOFF/RTOFF/COMP/DTC child layouts collected separately, not executable definitions and no new live requests.
- Both fixed SELECT backends updated. No upgrade to PowerShell 2.0 or SQL Server 2008 R2 required. Local only.

## Validation
52 regression tests passed (two new; two inherited expectations updated for new dataset count and fixed DB allowlist). Both backends query text parity tested, actual earlier archives accepted. Actual new queries not run against Windows SQL Server. Original collector capture engine unchanged except version. New data can be private; do not commit research archives or proprietary documentation to GitHub.

## Next research
Run one expanded service research export and upload the result, even if partial. Check status_identifiers, fault_counters, alternate_layouts, block_type_coverage, vehicle_models, model_years, profile_join_check, document_count and document_catalog. If profile matches or document counts are zero, inspect actual model/year descriptions and profile relationships before changing filters. Do not repeat scans just to collect SQL metadata.
