# Handoff — Workbench 0.1.57 / Collector 0.6.9

## Baseline and scope
Both exact prior release manifests verified. Owner-provided Windows logs: Workbench 0.1.56 556/556 (23.669s), Collector 0.6.8 192/192 (3.355s), Windows build 17763, Python 3.14.10 x86 and x64 respectively, runtime_matches_target true. Exit codes not supplied. Existing HKCU registry warnings unchanged. Do not change registry or restore snapshots to bypass interlocks. Keep prior installations and local databases/audit data.

## Changes
- New shared `transmission_timeline.py` integrated into existing SQL-backed diagnostic intelligence report. Merge recent-operation and timed-run records by positive monotonic operation sequence. Identical cross-ring copies deduplicated; conflicting copies, duplicates within a ring, inconsistent run membership, invalid or reversed elapsed values withhold timeline. Orphan recent copies are retained as isolated snapshots, not assigned to guessed runs. Require hardware-labeled source, same VIN association and exact VIDA TCM match, qualified catalog and preceding checked identity. Do not substitute last-good values for failed sweeps. No decoding across unverified identity, no inferred missing values. Scope is retained records, not completeness or authenticity proof. Existing recent-only dashboard remains separate; timeline conflicts do not invalidate unrelated previous report sections automatically.
- For each retained run, report sweep-start elapsed seconds, per-DID candidates and missing/withheld states, counts and ranges. Graphs separate runs and units, break at missing values and operation sequence gaps. Sweep-start timing is not individual response timing or simultaneity. No gear inference or shift diagnosis. No speed/ratio consistency calculation yet.
- VIDA semantic inventory counts fixed target-18 DID requests within selected explicit session (not just complete readout) and pairs by thread, handling pending, superseded, malformed and negative replies. Only response payload length histogram; not raw CAN, identity-bound physical values, or engineering-unit decoding. Load source once so inventory and existing report use same text. Archive snapshot partial flag retained. No extra SQL queries.
- Workbench Session Review > Offline TCM dashboard appends inventory and timeline summary; when timed runs are present opens Tk plot window with run/DID selectors. Existing JSON review and Collector Research Center > SQL-backed diagnostic intelligence expose both new structured report fields.
- DA00/DA40 all-ones encoding (0xFFFF) withheld rather than reporting 65.535; observed DA00 first/last in bundled Nov 28 idle summary. This is conservative; sentinel meaning is not established. DA07 remains withheld: SQL variant 1323 block 2490184 is signed 16-bit x*1 rpm, offset 0, min/max zero, standard layout parent 2490183; no alternate definition. Bundled Nov 27 and Nov 28 off summaries report 390 and 307 attempts/records respectively (source count fields), representative first/last replies have 16 payload bytes after 62 DA 07 (not 15). Summary files do not establish every reply shape or per-sample identity; do not guess offset or engineering meaning. D912/E310/DF04 remain unresolved.
- Older bundled summaries also show representative two-byte D905/D906/DA00/DA40 replies; these are historical raw evidence, not time series or independently display-verified engineering values. The December 8 selected VIDA session has zero semantic requests for the ten inventoried DIDs. Current Workbench report has one D904 snapshot at sequence 11, 49 C candidate, no timed runs. All six definitions qualify against actual SQL. No new physical data.

## Verification
Linux Python 3.13.5: Workbench 572 tests in 26.999s (Tk/Xvfb), Collector 208 tests in 3.689s, both exit 0. 16 additional shared tests each; 21/21 shared files and identical contracts. Separate Tk synthetic smoke: 2 plotted points with one missing sweep, no window for empty runs. Not a Windows GUI test. Real December 8 direct VIDA log and archived reconstruction plus Workbench JSON and December 11 SQL ZIP: byte-identical full JSON reports across applications. Private report not included in release ZIPs or patch. No changes to protected transport, active service, SQL extraction logic (except producer version), or live allowlists. Collector 0.6.7.1 hotfix preserved.

## Windows acceptance (vehicle disconnected)
Extract separately, close VIDA/J2534 Toolbox. Workbench root:
```
py -3.14-32 shared_integrity.py --role workbench
py -3.14-32 runtime_preflight.py --role workbench --output wb-runtime-057.json
py -3.14-32 -m unittest discover -s tests 2>&1 | Out-File wb-x86-057.txt
$LASTEXITCODE
```
Expect 572 tests OK and exit 0. Collector root:
```
py -3.14-64 shared_integrity.py --role collector
py -3.14-64 runtime_preflight.py --role collector --output dc-runtime-069.json
py -3.14-64 -m unittest discover 2>&1 | Out-File dc-x64-069.txt
$LASTEXITCODE
```
Expect 208 tests OK and exit 0. For manual saved-evidence acceptance use December 8 and 11 sources, session/readout 1, explicit SQL readout ID 1. No timed plot expected with December 8 data; use a known retained recording with qualifying evidence to test run selection. No vehicle required for offline acceptance.

## Open issues / next steps
Independent Claude review, Windows candidate regression and manual GUI/DPI, physical acceptance, CEM exact matching, W-01/W-06 remain open. Do not expand vehicle requests, clear/reset permissions or unlock operations. Need original older VIDA parameter log(s) rather than bundled aggregate summaries for actual timed semantic analysis, especially DA07 and ratio sentinel. Plan a separately reviewed read-only capture with regulated battery support; no new vehicle operation authorized here. Future work: parameter-specific response timestamp alignment, shift/gear consistency only under appropriate validated conditions, historical fault comparison, richer dashboard, native CachyOS track. No GitHub modification or stable promotion. Source patch applies to exact 0.1.56 and 0.6.8 release trees, not older GitHub main.
