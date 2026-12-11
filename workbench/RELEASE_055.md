# Handoff — Workbench 0.1.55 / Collector 0.6.7

Development candidates for disconnected Windows acceptance. Baselines are the exact supplied 0.1.54 and 0.6.6 ZIPs; original SHA-256 manifests passed. Existing transport, active-service, manufacturer service, and interlock files unchanged. W-01 and W-06 remain open. Do not initiate vehicle writes, initialize/reset an audit registry, or restore VM snapshots to bypass interlocks. Physical acceptance remains limited to the previously tested releases; no new hardware authorization.

## New shared offline catalog intelligence

Both tools now share `catalog_intelligence.py` and 15 synthetic regression tests. The new module validates the SQL research ZIP in one bounded open (unique member names, manifest hashes, CSV headers, row counts and successful status ledger; 64 MiB declared uncompressed cap, 250,000 rows per CSV). These checks establish internal consistency, not authenticity, provenance, complete database coverage, or vehicle association. It does not connect to SQL, import into an application database, or transmit diagnostic traffic.

- Exact / recorded fallback / near-match / unresolved / conflict classification retains revision and target, never substitutes a fallback for the exact diagnostic identity. Selected historical `ecu_info` rows are scoped to an explicitly selected SQL readout's workshop ID. DDM/ICM/MMM labels appear as historical module candidates only if the exact catalog variant and configuration address also match. CEM historical addresses are not used as proof of bus identity.
- TCM variant 1323 parameter research lists ten named DIDs with standard and alternate REID definitions, layout counts and ambiguity. No generic formula execution. D904 qualification requires matching diagnostic number, variant, exact configuration and 500 kbit/s bus rate, one standard signed 16-bit definition, no conflicting alternate definition, the expected non-excluded/non-composite layout, and the supplied catalog range. The saved Workbench report must be hardware-labeled, same-VIN-associated with the selected VIDA log, and corroborated by the exact VIDA lookup. For each retained recent TCM operation, the preceding recorded identity must contain correct raw F110 and F188 fields with expected responder; newer failed identity invalidates subsequent reads. No retroactive identity, simulation decoding, duplicates or malformed reply accepted. The candidate uses big-endian signed 16-bit, x*1 Celsius. Negative encoding remains uncorroborated physically; catalog bounds are not operating limits. This does not alter the existing live temperature decoder or recording-ring workflow. The new report considers only retained recent `volvo_diagnostics` operations, not the separate recording-ring history. No broader live PID reads, new allowlists or transmission dashboard controls.
- Explicit historical readout selection joins fault descriptions, status identifiers and raw counters using readout/fault IDs; code + symptom-ID agreement is reported separately. Raw sentinel values retained; duplicates flagged; no new interpretation of counters or current fault status. Local timestamp/workshop metadata is not proof of VIN or contemporaneous observations. No automatic merge into live fault state, no new freeze-frame correlation.

## Use

Workbench: Session Review > Volvo fault coverage. Choose saved VIDA vehicle log or capture ZIP, session and log readout indices, then SQL research ZIP and optional Workbench JSON. If SQL archive selected, optionally enter explicit SQL readout ID; cancel skips historical association. Without catalog, original offline fault review remains available. Workbench GUI tool remains disabled while connected/busy.

Collector: Research Center > SQL-backed diagnostic intelligence. Required saved VIDA source and SQL research ZIP, optional saved Workbench JSON and SQL readout ID, explicit session/readout indices, optional new JSON output. Existing Volvo fault coverage task unchanged.

CLI (PowerShell, run from extracted application root, substitute your local paths):

```powershell
# Workbench (offline x86 or x64)
py -3.14-32 -m xc90.catalog_intelligence "C:\XC90\Evidence\VIDA-capture.zip" --catalog "C:\XC90\Evidence\research.zip" --workbench "C:\XC90\Exports\scan.json" --session 1 --readout 1 --sql-readout 1
# Collector
py -3.14-64 catalog_intelligence.py "C:\XC90\Evidence\VIDA-capture.zip" --catalog "C:\XC90\Evidence\research.zip" --workbench "C:\XC90\Exports\scan.json" --session 1 --readout 1 --sql-readout 1 --output "C:\XC90\Evidence\new-catalog-report.json"
```

`--sql-readout` is a database ID, not an ordinal; this particular archive has IDs 1–5. ID 1 was manually selected for this offline comparison. The report contains historical diagnostic metadata; keep it private. Output never overwrites an existing path. Keep source archives separate from release/source control.

## Actual offline evidence results

Original December 8 VIDA vehicle log, archived reconstruction, Workbench JSON and December 11 SQL archive processed with both implementations. Reports are byte-identical across the three CLI invocations. 17 exact candidates and two recorded CEM fallbacks. CEM target 50 diagnostic 31327408 A: fallback 529 (30682825 A), near-match 3044 (31327408 AA); target 40 diagnostic 31394163 AA: fallback 614 (30728759 AA). Neither exact identity is resolved. DDM target 43, ICM target 54 and MMM target 66 now receive corroborated historical label candidates. For TCM D904 sequence 11, payload 0031 yields 49 °C / 120.2 °F (provisional big-endian interpretation); prior matching raw identity sequence 10. D912 and E310 have multiple definitions and are intentionally not decoded. 5/5 historical codes corroborate selected log symptom IDs; 32 raw counters and 39 status identifiers are retained for readout 1. No real-time validation, no other DID engineering values inferred.

## Validation and remaining work

Linux Python 3.13.5, Tk/Xvfb: Workbench 540/540, 24.591 s; Collector 172/172, 3.503 s. 15 additional tests per application plus one Collector launcher argument test. A first Collector run exposed a generic all-modes fixture missing the new mandatory catalog path; fixed the fixture and added a required-path/invalid-ID test, then reran full suite. 18 shared contract files verified. Source manifests verified; final package and delta checks performed separately. No Windows runtime/GUI acceptance or physical vehicle test in this release. Independent review pending. Source delta targets exact 0.1.54 / 0.6.6 release trees, not older GitHub main; no GitHub change.

Disconnect vehicle and close VIDA/J2534 Toolbox. Extract separately, retain prior working installs and local databases/audit records. Run `py -3.14-32 -m unittest discover -s tests` from Workbench (540 expected) and `py -3.14-64 -m unittest discover` from Collector (172 expected); run `shared_integrity.py --role workbench` / `--role collector` with matching runtime. Launch GUI and execute the saved-evidence workflow above. No need to collect new vehicle data for this acceptance.

Next: independent review of new catalog loader, same-session identity and historical association logic; Windows acceptance. Compare D904 with VIDA displayed value in a separately planned read-only test, with appropriate battery support. Research D905/D906 shaft speeds and DA07 slip using saved semantic replies before proposing any new live requests. Investigate D912/E310 masks and enumerations without guessing. Add historical freeze-frame association and explicit readout selection UI. CEM variant remains unresolved; investigate documented revision differences; do not force fallback or modify CarCom. W-01/W-06 and CachyOS native acceptance remain separate tracks.
