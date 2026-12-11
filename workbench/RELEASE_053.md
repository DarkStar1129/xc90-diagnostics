# XC90 Workbench 0.1.53 — Recorded diagnostic acceptance candidate

Baseline: owner's exact Workbench 0.1.52 release ZIP; original manifest verified. The owner reported a successful Windows 10 VM physical-vehicle session on December 8, 2026. The supplied 0.1.52 export and unit-test log support limited read-only acceptance (499 Windows x86 tests, 96/96 configured responder transactions, not full Volvo coverage). This 0.1.53 candidate is **offline-tested only**; physical acceptance does not transfer automatically from 0.1.52.

## Changes

- New `xc90/acceptance_summary.py`: aggregate transport completion, write-result classification, J2534 read status counts, median duration, retained-window completeness, hardware-source voltage summary and application issue count. Matching responders do not establish successful operation execution, a fault-free vehicle, or a full-module scan. No request payloads, VINs, adapter IDs or source paths in the summary. Use the existing bounded report loader from the CLI.
- New `main.py --acceptance-summary FILE` (mutually exclusive with other operations). Outputs JSON to stdout; input unchanged. The existing offline session review also displays responder classification, completed requests with timeout status and median duration. No transport or protocol logic changed.
- 13 new synthetic tests, including CLI, report review, privacy-minimized output, malformed status, legacy records and incomplete response scenarios.
- The report advisory counts hardware-sourced samples below 12 V; this is not a battery diagnosis or service voltage interlock. No actual driver load or vehicle commands in the new code.
- All existing live-service restrictions, protected `active_service.py`, `j2534.py`, service interlock code and shared modules are unchanged byte-for-byte. W-01 and W-06 remain unresolved. Do not initiate service operations, initialize/reset/unlock an interlock, or use VM rollback to bypass it.

## Windows acceptance — disconnect the vehicle, close VIDA and J2534 Toolbox

Extract into a separate new directory. Keep the working 0.1.52 package, local databases, and private audit/evidence files; do not overwrite them or initialize a fresh registry to evade an unresolved record. In PowerShell:

```powershell
py -3.14-32 shared_integrity.py --role workbench
py -3.14-32 runtime_preflight.py --role workbench --output wb-runtime-053.json
py -3.14-32 -m unittest discover -s tests 2>&1 | Out-File wb-x86-053.txt
$LASTEXITCODE
py -3.14-64 -m unittest discover -s tests 2>&1 | Out-File wb-x64-053.txt
$LASTEXITCODE
py -3.14-32 main.py --acceptance-summary "C:\path\to\XC90-20261208-195928.json"
.\Launch_Workbench.bat
```

Expected: 512 tests per supported runtime, exit 0, 15 declared shared-file checks; summary of the original hardware recording should show 96 requests, 96 configured responder completions, 100 timeout status returns, 96 complete requests with timeout status, median 106.6 ms, 21 hardware voltage samples 11.5–11.8 V. Inspect saved-report review offline. Do not connect for this acceptance round. Raw exports contain private evidence; retain them locally.

## Validation and limitations

Linux Python 3.13.5/Tk via Xvfb: 512 tests passed. The new CLI and review analyzer processed the actual 0.1.52 export offline. `VALIDATION_053_065.json` records minimized aggregates (not the original evidence). No new hardware/Windows execution, transport activation, GUI DPI acceptance, SQL queries or source publication. No expanded Volvo module fault decoding or variant resolution yet. Retain the existing independent-review gates. Historical release notes remain unchanged.
