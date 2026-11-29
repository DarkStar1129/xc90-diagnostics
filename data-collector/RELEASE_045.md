# 0.4.5 — Expanded SQL research

Recommended: disconnect the vehicle, close VIDA and Workbench, leave SQL Server
(VIDA) running. Double-click START_EXPANDED_RESEARCH.bat, inspect the bundled
PowerShell script and type YES to permit its execution in that process only.
Alternatively from Command Prompt:

    START_VIDA_RESEARCH.bat --allow-bundled-script --variant-ids 2015,1323,416,1604,573 --body-candidates

Optional SQLCMD fallback (not yet verified on the physical PC):

    START_EXPANDED_RESEARCH.bat --backend sqlcmd

Use --skip-history to omit actual historical fault/ECU/frame queries (schema
inventory remains). The normal START_VIDA_RESEARCH launcher retains its default
scope. Both backends use the same five new fixed SELECT queries. No credentials,
SQL writes, stored-procedure execution, security authorization data extraction,
or vehicle requests are added. Existing database text lookup function retained.

The preset selects five confirmed variants and 17 historical lookup candidates
(CCM, REM, UEM, PDM, DDM, PSM, SRS, IAM, AUD, MMM and four CEM candidates).
Candidates are not confirmed installed modules; DIM remains unresolved. No automatic
variant promotion. Explicit IDs are deduplicated with a limit of 50.

New datasets: config_details (bus/protocol IDs and configuration metadata),
parameter_layout (parent block, order, exclusion/composite/freeze-frame flags),
fault_flags (raw DTC flags), linked_frames (value plus ID/parameter/block in a single
row), counter_schema (metadata discovery only; not numerical counter extraction).
The last three run only with history enabled. All history record queries use the
same bounded readout ID cohort; schema discovery is metadata only.

The console and CHECK_ARCHIVE show selected-variant coverage; zero definitions or
configs is a review warning, not evidence that the ECU is absent. Optional query
failures are recorded in status.csv; upload partial ZIPs too. Review before sharing;
archives contain private diagnostic history and manufacturer metadata.

Use Workbench 0.1.34 for the expanded export. Earlier Workbench builds reject new
unknown dataset names by design. Old archives still work with 0.1.34.
