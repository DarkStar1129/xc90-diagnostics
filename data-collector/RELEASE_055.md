# Collector 0.5.5 — Guided validation and service library

Based on 0.5.4-hotfix1. GUI SQLCMD remains the default. No permanent execution-policy changes. Partial SQL export now exits 2 after writing and verifying the ZIP; exit 0 means no reported SQL query failures (still review completeness). Fatal export errors exit 1. START_VIDA_RESEARCH.bat and EXTRACT_SERVICE_DOCUMENTS.bat preserve exit status across pause; wrapper behavior not physically tested.

Actual hotfix SQLCMD export 36/37 queries passed, with profile_join_check reporting Missing SQLCMD row framing. Changed both query backends from COUNT_BIG(nullable joined ID) to SUM(non-null CASE) with bigint and COALESCE. Null-elimination warning is the likely cause, not proven; strict SQLCMD parsing unchanged. Test on actual SQL Server outstanding. No need to repeat complete export immediately.

Research Center now offers 17 modes. New: Discover service dependencies (verified service ZIP; offline), Extract referenced illustrations (explicit opt-in, SQLCMD, at most 12 IDs / 2 MiB per item / 16 MiB total), Verify completed worksheet (format only). Service title search and explicit service document extraction accept optional exact profile ID (16 hex characters). This restricts direct membership, not all applicable procedures. Keep model/year searches available. No recursive document retrieval; inspect related VCC references manually. Graphic ID matching does not prove vehicle applicability; ambiguous/missing DB rows are reported, not selected automatically. Actual illustration SQL extraction remains untested. Completed worksheet checks require finite values, ISO timestamp, conditions; blank rows retained as missing. No automatic linkage to Workbench samples.

Examples (vehicle disconnected, VIDA and Workbench closed, SQL running):

    START_RESEARCH_CENTER.bat
    START_SERVICE_RESEARCH.bat --backend sqlcmd
    EXTRACT_SERVICE_DOCUMENTS.bat --dependencies "E:\service.zip"
    EXTRACT_SERVICE_DOCUMENTS.bat --graphics-from "E:\service.zip"
    EXTRACT_SERVICE_DOCUMENTS.bat --vcc VCC-142742-1
    py -3.8-32 guided_research.py --verify-worksheet "E:\worksheet.csv"
    py -3.8-32 guided_research.py --search "blower" --output "E:\titles.csv"

Use new output filenames. Original service documents and extracted illustrations are private. No database modifications, vehicle requests, new diagnostic capture behavior, or auto-programming.
