# Workbench 0.1.52 — Offline runtime and release-integrity candidate

**Development candidate; offline acceptance only.** Based on GitHub main `1dcc5a7197d3b062bc5fc62c8bfc9987ae2f3436` (PR #9). Independent Claude review identified W-01 (generic clear can leave a false unresolved interlock when a final check fails before transmission). This issue is NOT fixed here. The protected `xc90/active_service.py` requires explicit owner approval for the correction. Do not initiate service operations, initialize/reset an interlock, or attempt recovery/unlock with this candidate. No new adapter or vehicle-operation permissions.

## Changes

- W-02: the static `offline` role recognizes both x86 and x64 Windows Python 3.14 with Tk. The direct Workbench role still requires x86 and Collector requires x64. Existing DLL loading and capability enforcement are unchanged.
- W-03: registry inspection keeps successful rows even if individual enumeration or subkey reads fail. Report schema `xc90-runtime-preflight-2` adds `registered_count`, `limit_reached`, `enumeration_errors`, `entry_errors` and `error_count` per hive/view. `incomplete` or `incomplete_limit` must not be treated as complete inventory. `not_registered` means the root key was absent, not a proof of absent hardware. An unsupported path or unreadable header remains unknown.
- W-04 (static preflight only): potential System32/Sysnative paths in a 32-bit process are flagged `possible_wow64_redirection_unverified` and not opened. This is conservative path screening, not a resolution of every alias or junction, or proof of driver compatibility. Protected `j2534.py` is unchanged. Report contains no actual registry paths or driver names.
- C-01 / launcher reliability: both Workbench batch files and all Collector batch entry points check directory changes and retain explicit interpreter selection and child exit codes. No unconditional pause; set `XC90_PAUSE_ON_EXIT` for an optional prompt. Windows execution still requires acceptance.
- X-01: `shared_integrity.py` and `SHARED_MODULES.json` check 15 declared matching files (the original 13 shared modules plus the verifier and its matching regression test). Each extracted application verifies independently; an explicit `--peer` checks both against matching contracts. Test suites also compare peers when the normal repository sibling directories are present. The three known source differences are kept intentionally separate in this check: `body_variants.py` has Collector CLI/archive helpers; `readout_diff.py` uses package-specific archive loaders; `service_bundle.py` uses different import paths. Do not automatically overwrite them. This is a release drift check, not a signed integrity root or a safety gate. Exact file bytes matter; use unmodified ZIP contents (a Git checkout with automatic line-ending conversion can fail).

## Windows acceptance (vehicle disconnected; VIDA and J2534 Toolbox closed)

Extract into a new directory. Keep prior packages and existing research/audit files. Do not initialize or delete a registry. Run PowerShell from the extracted directory:

```powershell
py -3.14-32 shared_integrity.py --role workbench
py -3.14-32 runtime_preflight.py --role workbench --output wb-runtime-052.json
py -3.14-64 runtime_preflight.py --role offline --output wb-offline-x64-052.json
py -3.14-32 -m unittest discover -s tests 2>&1 | Out-File wb-x86-052.txt
$LASTEXITCODE
py -3.14-64 -m unittest discover -s tests 2>&1 | Out-File wb-x64-052.txt
$LASTEXITCODE
```

Each test run is expected to report 499 tests and exit 0. The integrity check should show 15 files checked and `ok: true`. Report filenames must be new. Preflight exit 0 means inspection completed, not hardware acceptance; review the JSON flags and Mongoose x86 metadata. Run `Launch_Workbench.bat` from a console and inspect the UI disconnected; do not click Connect or run service operations. To opt in to the old pause behavior, set `$env:XC90_PAUSE_ON_EXIT='1'`; remove it with `Remove-Item Env:XC90_PAUSE_ON_EXIT` before automation. Keep output on the host after privacy review.

Optional repository/package pair verification: `py -3.14-32 shared_integrity.py --role workbench --peer "C:\path\to\XC90-Diagnostic-Data-Collector-0.6.4"`. No adapter or SQL connection; exit 0 on matching files and contracts, 1 on differences. Do not automatically regenerate hashes to hide drift.

## Safety and outstanding findings

- W-01 remains a blocker for further service-operation work. False unresolved is conservative refusal, not a vehicle immobilizer fault. Correct provable pre-send failure handling only after explicit approval of `active_service.py`; ambiguous native failures must remain unresolved. Audit/registry write or finalization failures need tests. Never delete records to bypass a lock.
- W-06: VM snapshots, cloning and backup restore can roll back the local interlock. Preserve independent private evidence and do not restore a snapshot to escape an unresolved operation. A host-side journal, storage path and durability policy require design/review and owner approval. No changes to VirtualBox cache, shared-folder configuration or journal behavior in this release.
- W-05, X-02, C-02, W-07/W-08, R2 and other open findings remain for later focused milestones. No new GUI framework, transport, passive CANExplorer export or native driver work. No voltage threshold or timing changes.
- All three manufacturer-specific live activation restrictions, generic service transport, read-only replay/trace allowlists and persistent interlock code remain byte-identical to the baseline.

## Validation

Linux Python 3.13.5 with Tk 8.6/Xvfb: 499 Workbench tests passed (486 inherited + 13 new). Collector: 119 tests passed (106 + 13). Synthetic registry and PE checks, source drift tests and static launcher assertions; not actual Windows batch execution. The prior independent review reported Python 3.14.6 and 3.15.0b4 Linux results for 0.1.51/0.6.3 only, not these new versions. No physical tests or new adapter calls. Windows 10 Python 3.14 x86/x64 acceptance, W-01 correction and independent review remain open. Driver and evidence-helper source unchanged and those suites were not rerun for this local application-only change.
