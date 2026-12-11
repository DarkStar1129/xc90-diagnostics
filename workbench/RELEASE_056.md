# Handoff — Workbench 0.1.56 / Collector 0.6.8

## Baseline and scope
Exact 0.1.55 and 0.6.7.1 release ZIPs verified against their SHA-256 manifests. Windows regression baseline: Workbench 540/540, Collector 176/176 (Windows build 17763, Python 3.14.10 x86/x64 respectively); the PowerShell native-command stderr banner did not indicate failed unittest runs. Exit codes were not supplied. Current release candidates require fresh Windows acceptance. Preserve local databases, audit records and prior working installations. No live vehicle testing required at this stage.

## Changes
- Shared catalog loader retains and validates freeze_frames, freeze_frame_index, linked_frames and enum_values CSV schemas using existing bounded manifest/hash/status validation. For explicitly selected SQL readout, join fault groups by readout/fault ID, require unique frame IDs and matching index/linked identity tuples, and compare name/value multisets against the independent plain export. Duplicate faults, duplicate frames, missing datasets and inconsistent groups withheld; count orphan rows. Preserve values as exported, including sentinels. Code and symptom agreement is separate from historical frame consistency. Not proof of current fault status, VIN, or timing.
- Five additional fixed offline TCM candidates: D905/D906 unsigned 16-bit x*1 rpm; DA00/DA40 unsigned 16-bit x/1000 ratio; DA10 8-bit low-nibble expected gear with exact six-entry catalog enumeration. Require existing exact D904 identity/config anchor, one standard definition, no competing alternate, exact layout, preceding identity responses, hardware-labeled report, same VIN association and exact VIDA variant lookup. Decode big-endian candidates only; no arbitrary formula evaluation. Failed latest attempt is not replaced with last-good value; absent is not zero. Existing D904 behavior retained. DA07 withheld due to recorded longer replies and zero/zero range; D912/E310 ambiguous; DF04 pending corroboration. Only retained recent Workbench operation records, not recording rings or new vehicle requests. Current live operation allowlists do not include the five new DIDs; candidate decoders prepare future evidence processing, not current live capability.
- Workbench Session Review > Offline TCM dashboard: select VIDA log/capture, session and readout, required SQL research ZIP, optional Workbench JSON and historical SQL readout ID. Displays saved-evidence text summary with operation sequence, missing/withheld states; normal Volvo fault coverage workflow continues to expose structured JSON (now with transmission_dashboard and freeze_frames). Disabled when busy or connected. Collector Research Center > SQL-backed diagnostic intelligence exposes the same report fields. No separate SQL extraction changes. Collector 0.6.7.1 timestamp and path hotfix preserved.

## Verification
Linux Python 3.13.5 with Tk/Xvfb: Workbench 556 tests, 24.955 s; Collector 192 tests, 3.809 s; all OK. 16 new shared tests each. Shared contract 19/19 files, matching hashes. Workbench GUI button smoke tested with mocked dialogs and real saved sources under Xvfb; no adapter connection. Manual Windows GUI and DPI testing pending. No Windows execution in this environment.
Actual December 8 VIDA log / archived reconstruction, Workbench JSON and December 11 SQL archive: byte-identical reports across applications. 17 exact variant candidates; two CEM fallbacks still unresolved exactly. D904 49 °C candidate; five additional definitions qualified but no recorded values in retained operations. Explicit SQL readout 1: 96 values across 5 fault groups, zero orphan rows in each dataset; code+symptom corroboration for all 5. Counts UEM-0004 7, UEM-00A5 8, AUD-0002 7, CCM-00A1 8, ECM-U012087 66. Raw diagnostic report is private and not included in app ZIPs or patch.

## Windows acceptance (disconnected)
Extract to separate folders, close VIDA/J2534 Toolbox. From each root run:
```
py -3.14-32 shared_integrity.py --role workbench
py -3.14-32 runtime_preflight.py --role workbench --output wb-runtime-056.json
py -3.14-32 -m unittest discover -s tests 2>&1 | Out-File wb-x86-056.txt
$LASTEXITCODE
```
Expected 556 tests OK, exit 0.
```
py -3.14-64 shared_integrity.py --role collector
py -3.14-64 runtime_preflight.py --role collector --output dc-runtime-068.json
py -3.14-64 -m unittest discover 2>&1 | Out-File dc-x64-068.txt
$LASTEXITCODE
```
Expected 192 tests OK, exit 0. Run the saved-evidence GUI task, select session/log readout 1 and optional SQL readout ID 1. Use existing December 8 and 11 sources. For full JSON output, use prior CLI arguments with the new releases.

## Open items / constraints
Independent review, Windows acceptance, manual GUI/DPI, new physical acceptance all pending. No protected transport or active-service changes, no live permission expansion, no GitHub modification or stable promotion. W-01/W-06 remain open; no registry initialization/unlock, VM restoration bypass, or service operation authorization. CEM fallbacks are not exact matches. Next: research already-recorded VIDA shaft-speed and ratio semantic replies, investigate DA07 shape and gear alternatives; plan separately reviewed read-only vehicle acceptance with regulated battery support. Consider recording-ring analysis, richer GUI visualization, and explicit readout association in future work. Do not infer simultaneous readings from latest per-DID values. Source patch applies only to the exact 0.1.55 and 0.6.7.1 release trees (workbench/ and data-collector/), not older GitHub main.
