XC90 Diagnostic Data Collector 0.4.0-hotfix1
SQL connection-string compatibility fix

Extract into a separate folder on the Windows 7 laptop.
Close VIDA and Workbench; disconnect from the vehicle. Leave SQL Server running.
Run the commands in RETRY_SQL.txt in Command Prompt. Adjust E: if needed.
Review vida_export.ps1 before opting into the process-specific policy bypass.
The SQL exporter now uses canonical ADO.NET connection-string keywords
instead of PowerShell property assignments on SqlConnectionStringBuilder.
The local server name remains validated and database names are restricted.
No SQL query, vehicle operation or live collector code was changed.
The research manifest identifies this build as 0.4.0-hotfix1; live collector
remains 0.4.0. Research ZIP format is unchanged.

All 14 Python tests passed on Linux; Python 3.8 syntax checks passed.
PowerShell, .NET SQL connectivity and actual VIDA schema execution were not
tested in this environment. The new regression test is static only.
If any query fails, send the new ZIP and status.csv; do not change SQL permissions.
If historical data includes another vehicle, review before sharing.
Keep the original package as rollback. No changes to the installed VIDA database.
