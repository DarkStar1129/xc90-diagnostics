# Collector 0.4.0 — VIDA database intelligence

## First run (no vehicle required)
1. Extract to a fresh directory; retain 0.3.0. Disconnect the Mongoose from the car. Close active VIDA diagnostics and Workbench; leave the local SQL Server service running. Do not stop the service simply to run this export.
2. Double-click `START_VIDA_RESEARCH.bat` (normal user). It prints local SQL instance names and tries `.\VIDA` by default, using Windows integrated authentication.
3. Check the per-dataset status on the console. The verified ZIP is in `Research\XC90-VIDA-Research-*.zip`. Partial exports are useful, including schema-only results. Send the ZIP after reviewing its contents. Do not send full database backups, credentials or private keys.
4. In Workbench 0.1.30, disconnect from the car and choose Session Review > Import VIDA SQL research ZIP. Inspect the output and use Search SQL metadata to locate additional variant IDs. You do not need to run a live scan.

The existing `START_COLLECTOR.bat` continues to perform the same live log/screenshot collection as 0.3.0. Research is a separate archive format; do not import it with the ordinary VIDA log/ZIP button.

## Options (Command Prompt in extracted folder)
```
START_VIDA_RESEARCH.bat --discover
START_VIDA_RESEARCH.bat --skip-history
START_VIDA_RESEARCH.bat --server ".\VIDA" --variant-ids 123,456
```
123 and 456 are examples only. Select real IDs after reviewing the `variants.csv` inventory. The registry discovery is read-only and may not see every installation. Only local SQL instance names are accepted. If Windows PowerShell blocks the script, inspect the bundled `vida_export.ps1` and, if you choose to permit execution of that script in this process, run:
```
START_VIDA_RESEARCH.bat --allow-bundled-script
```
This does not change persistent execution policy. A policy enforced by your organization may still block it. Do not enable broad remote SQL access or reset SQL passwords to troubleshoot. If SQL permissions or schemas differ, send the partial research ZIP or console error.

## Export scope and safeguards
- Fixed SELECT statements only; no SQL procedure execution, no DDL/DML, no registry writes, no J2534 calls, no service or configuration changes. The integrated SQL account may itself have broader privileges; the script does not enforce a server-side read-only role.
- `databases.csv`, `carcom_schema.csv`, `session_schema.csv`: targeted inventory and schema discovery.
- `variants.csv`: CarCom ECU variant catalog (all variants in the installed database, not necessarily present on your XC90).
- `configs.csv`, `parameters.csv`: selected diagnostic part numbers observed in earlier captures, plus explicitly requested variant IDs. 31394163 AA is included as a research candidate from the earlier database warnings, not proof of identity. No automatic nearest-variant selection. Export limited to REID parameter blocks, not all possible computed measurements or protocols. Formula strings and bit-offset metadata are retained without execution or conversion.
- `readouts.csv`, `faults.csv`, `freeze_frames.csv`: most recent 100 readout IDs, selected once for a shared cohort. Not a transaction-consistent snapshot; avoid scanning simultaneously. May include other vehicles; IDs are local to this VIDA installation and not proven VIN associations. Status and permanent status are raw. `--skip-history` excludes these datasets.
- `status.csv`: explicit successful row counts, errors, and skipped history. A failed or missing query is NOT an empty successful dataset. No credentials requested. Logs and fault descriptions may still contain private information.
- `manifest.json`: version, scope, UTC creation time and SHA-256 for each CSV. 64 MiB archive payload cap; no whole database dump. Temporary files removed on completion; keep private exports locally. CSV files are data; do not enable spreadsheet formulas or external content when reviewing untrusted CSVs.

## Source references
Schema and SQL join approach adapted from public MIT-licensed projects: https://github.com/MarvinParanoid/VolvoDiagToolkit/blob/main/scripts/carcom-module.ps1 and https://github.com/tomekness/volvo-vida-claude/blob/main/.claude/commands/vida_readout.md. No upstream programs or proprietary database are bundled. Queries have not yet been executed on the user's actual VIDA SQL installation. SQL Server 2008 R2 syntax and Windows PowerShell 2-compatible constructs were targeted; PowerShell and real SQL Server were not available in the build environment.
