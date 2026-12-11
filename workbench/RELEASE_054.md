# Volvo fault coverage and ECU variant matching — 0.1.54 / 0.6.6

Development candidates, offline evidence review only. Retain previous working installations. Disconnect vehicle and close VIDA/J2534 Toolbox before acceptance. No changes to live request allowlists, J2534, service interlocks, active service, or programming permissions. Prior physical test applies to Workbench 0.1.52 / Collector 0.6.4, not these builds.

## What changed

- Both tools share `fault_coverage.py`: selects an explicit VIDA log session and complete-readout attempt; separates VIDA `Dtc Found` events from paired semantic `AE1B` and `1902xx` results; retains raw status/counters and exact UDS request masks. The strict observed EE1B layout accepts an empty header or repeated 19-byte single-record blocks. Unsupported, truncated, duplicate or negative responses remain unknown, not empty. Latest attempt per target/request wins. No raw CAN reconstruction or new live body requests.
- Exact diagnostic part matching: `22F110` (24-byte ASCII field) and observed 17-byte `B9F0` two-part identity layout; normalize spacing only, preserve suffix; associate exact logged CarCom lookup IDs within the selected readout. Do not infer variants from default part numbers, hardware part numbers, partial matches or similar revisions. Multiple identities/lookup IDs, conflicts and DB misses are explicit. Optional validated SQL research ZIP adds exact catalog candidates; an absent selected catalog entry is not proof of no installed variant. Catalog module labels are candidates; module/target and protocol compatibility still require review. Unmapped targets retain address only.
- Optional hardware-labeled Workbench JSON comparison requires one matching explicit VIN in each source. VIN itself is not included in output. Latest retained raw responses are re-decoded for known fixed targets and requests, with expected response ID. Distinguishes exact-mask comparisons, shared reported faults, VIDA-only findings, and unavailable coverage. Matching VIN does not establish simultaneous test conditions, authenticity or equivalent scan scope. No automatic merge into current live faults.
- Shared capture reader recognizes `XC90 (-16)_YYYY_NNNNNN.log` and original `XC90_YYYY_NNNNNN.log`, rejects ambiguous multiple vehicle-log candidates; reconstructs and verifies selected latest snapshot. Partial flag is retained (not proof of entire archive completeness). Collector legacy body-variant lookup also recognizes new name. Shared module contract now covers 16 files.

## Use

Workbench Session Review > Volvo fault coverage: select saved VIDA vehicle log or Collector capture ZIP, session and readout number (1-based); optionally choose SQL research ZIP and Workbench JSON. Displayed JSON can be saved with existing review controls. GUI is disabled while connected/busy. Collector Research Center > Volvo fault coverage: same inputs, optional new output file. Offline CLI from extracted application directory:

```powershell
# Workbench (offline x86 or x64)
py -3.14-32 -m xc90.fault_coverage "C:\XC90\Evidence\VIDA-capture.zip" --session 1 --readout 1 --workbench "C:\XC90\Exports\scan.json"
# Collector
py -3.14-64 fault_coverage.py "C:\XC90\Evidence\VIDA-capture.zip" --session 1 --readout 1 --workbench "C:\XC90\Exports\scan.json" --output "C:\XC90\Evidence\new-coverage.json"
```

Add `--catalog "C:\XC90\Evidence\research.zip"` for exact part/variant checks against a validated VIDA SQL research archive. Select explicit indices for multiple sessions/readouts. A completion marker is a log fact, not a coverage guarantee. Direct text is limited to 32 MiB, UTF-8 or BOM UTF-16; archive reader has its own size/hash bounds. Source files are not modified by CLI. Output contains diagnostic part numbers, addresses, fault codes, and raw fault status; review before sharing.

## Actual recorded evidence (December 8, 2026)

The supplied VIDA log and latest reconstructed vehicle log in the original Collector ZIP produce identical report data with the supplied Workbench JSON. 18 semantic target/request results: 14 empty for that specific request, 4 with records. Five distinct VIDA faults match all five mapped semantic codes: ECM-U012087, UEM-0004, UEM-00A5, AUD-0002, CCM-00A1. Workbench had one overlapping fault (ECM); four body codes were VIDA-only. Exact mask code sets agree for ECM 0C and TCM 20; BCM, DEM and SAS 20 were not captured in the Workbench session. All six high-speed diagnostic part numbers agree. 19 identity observations (six high speed, thirteen low speed): 17 exact logged lookup candidates, two unresolved CEM identifiers. The two CEM identifiers are bus/target-specific and must not be substituted for each other. No actual SQL catalog was supplied for this session; the SQL option was implemented and synthetic catalog matching tested, not verified against a real SQL export.

| Module / target | Diagnostic part | CarCom logged variant |
|---|---|---|
| ECM 10 | 30788964 AA | 2015 |
| TCM 18 | 30774456 AB | 1323 |
| BCM 01 | 30667559 AA | 416 |
| DEM 1A | 30759356 AB | 1604 |
| SAS 32 | 30710733 AC | 573 |
| CCM 29 | 31346663 AA | 3404 |
| UEM 47 | 30797802 AA | 1942 |
| AUD 6D | 30752593 AA | 920 |
| CEM 50 | 31327408 A | unresolved |
| CEM 40 | 31394163 AA | unresolved |

Next SQL research: with vehicle disconnected, use Collector VIDA SQL research, SQLCMD local instance, include body candidates and explicitly request logged IDs 194,279,395,396,416,573,920,1267,1323,1337,1349,1604,1722,1942,2015,3281,3404. Review the full variants catalog for exact CEM diagnostic identifiers and whether selected parameter/configuration exports include them. Do not insert records into CarCom, patch the database, substitute nearby part revisions or select a default variant without evidence. Keep unresolved identities unresolved. Catalog misses may reflect export scope or database content. Compare exact module/bus/address metadata before proposing any live expansion; no additional vehicle testing needed for offline research.

## Validation

Linux Python 3.13.5: Workbench 525/525 (23.485 s, Tk/Xvfb), Collector 156/156 (3.301 s), 13 additional tests in each. Tests include two-record UEM-like layout, malformed/duplicate/sentinel records, UDS code conversion, low-speed identity shape, exact/multiple/missing catalog candidates, thread/session/readout isolation, pending and failed newest response, mismatched VIN, raw-response re-decoding, alternate archive names/ambiguity. Real captures processed offline. 16/16 shared contract checks for both packages. No actual Windows GUI launch, SQL Server, adapter or vehicle validation of these candidates. Existing W-01 and W-06 service restrictions remain; native CachyOS driver unchanged. Independent review pending.

Windows disconnected acceptance: run `py -3.14-32 -m unittest discover -s tests` in Workbench (525), `py -3.14-64 -m unittest discover` in Collector (156), and `shared_integrity.py --role workbench` / `--role collector` with matching Python. Launch both GUI entry points and exercise the new offline tool with known saved inputs. Check variant and code output before any later live testing. Preserve previous installations, local audit state, evidence and databases. Never restore VM snapshots to bypass unresolved interlocks.
