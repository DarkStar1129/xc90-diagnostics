# Validation — 0.1.30

- Linux build environment: 357 unittest tests passed (352 inherited, 5 new).
- 61 Python files parsed using Python 3.8 grammar.
- Collector 0.4.0 packaging → Workbench CLI import, search, history: passed with synthetic CSV records.
- Import tests cover exact identity/identifier and address candidates, multiple fields, mismatched identity, wrong address, duplicate import, existing definitions preserved, malformed status, tampered hashes, unexpected ZIP entries, fault/freeze-frame linkage, and search.
- All live transport/diagnostic modules untouched; only the offline UI/CLI, version, new module, tests and docs changed.
- PowerShell, actual SQL Server, Windows 7 GUI and real vehicle validation NOT performed. No actual CarCom export or new decoded measurements claimed.
