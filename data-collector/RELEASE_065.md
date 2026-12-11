# XC90 Diagnostic Data Collector 0.6.5 — Evidence completeness candidate

Baseline: owner's exact Collector 0.6.4 release ZIP, original manifest verified. The owner reported successful Windows 10 capture on December 8, 2026. Both original captured archives were checked offline in this round. This new candidate is offline-tested only; Windows 3.14 x64 remains the target.

## Changes

- Live capture has a dedicated **Workbench export folder** field (CLI `--workbench-exports DIRECTORY`, repeatable). This is operator-selected, nonrecursive, and processes only canonical `XC90-YYYYMMDD-HHMMSS.json` and `.csv` names modified in the capture window; unchanged baseline files are skipped with the default new-only setting. It validates exact captured bytes: hardware Workbench JSON structure or CSV header and column count. Invalid, oversized, unstable or out-of-window snapshots do not count and can be retried at checkpoints. Existing broader discovery and manual Intake behavior are retained; recognized export counts require valid content and a stable snapshot. A CSV structure and timestamps do not authenticate source or prove association with a particular vehicle/session. Existing Associate Workbench exports workflow remains available for pair correlation.
- The final checkpoint continues to collect after the operator saves exports. Finalization prints missing recognized export suffixes for Workbench sessions; preserve the archive even when evidence is missing. CRC verification remains part of finalization. **Check capture / SQL archive** now verifies historical SHA-256 payloads and all recorded chain hashes for finalized archive-format-2 captures, in addition to existing latest-snapshot and SQL checks. A legacy/unfinished capture is still only checked for the available latest snapshots and explicitly marked as such. `archive_verify.py` also exposes aggregate JSON results directly; it is bounded to 256 MiB expanded archive, 512 MiB cumulative chain hashing, 10,000 members, 16 MiB individual JSON and 32 MiB snapshot / 512 parts. Exceeding a verifier limit means verification could not be completed, not proof of corruption. No extraction or rewriting.
- Recognizes the `XC90 (-16)_YYYY_NUMBER.log` VIDA filename in the Collector capture and archive check workflows (in addition to `XC90_YYYY_NUMBER.log`). Other shared research loaders still require separate reviewed work for this naming variant.
- 24 new tests; one existing CSV fixture now uses a structurally correct CSV header rather than the literal word `data`. Capture archives and existing SQL producer formats unchanged; version metadata advanced. No vehicle commands, SQL changes, driver changes, interlock actions or automatic uploads.

## Windows offline acceptance

Keep 0.6.4 installed, extract separately, close VIDA/Workbench and disconnect vehicle. In PowerShell:

```powershell
py -3.14-64 shared_integrity.py --role collector
py -3.14-64 runtime_preflight.py --role collector --output dc-runtime-065.json
py -3.14-64 -m unittest discover 2>&1 | Out-File dc-x64-065.txt
$LASTEXITCODE
py -3.14-64 archive_verify.py "C:\path\to\XC90-Capture-20261208-195824-003693.zip"
.\START_RESEARCH_CENTER.bat
```

Expected: 143 tests, exit 0, 15 shared-file checks, historical verifier 7 checkpoints / 3 payloads / missing JSON and CSV for original Workbench capture; original VIDA capture 9 checkpoints / 15 payloads / one partial or unstable capture record. Existing `archive_check.py` returns 1 when there are evidence gaps even if integrity passes, 2 for verification failures. Review the new GUI field and use **Check capture / SQL archive** on saved data without vehicle connection.

For an offline file-collection rehearsal only: create an empty trusted directory (e.g. `C:\XC90\Exports`); select it in Live capture; use Workbench application context; wait for baseline; copy the prior private hardware JSON/CSV into it with original canonical names and new modification times; select Finish. This rehearses file capture, not a new vehicle test. Check the new archive. Do not publish or share raw files. For later separately approved diagnostic sessions, save both exports into that selected directory before clicking Finish. Do not select a drive root or broad personal folder.

## Validation and limitations

Linux Python 3.13.5: 143 tests passed. Both real 0.6.4 archive histories verified. A temporary-file rehearsal captured both actual 0.1.52 exports using canonical filenames and new copy mtimes; reconstructed bytes matched the originals, with no missing export suffixes. This does not establish real Windows shared-folder behavior, capture under live concurrent writes, or complete capture. Existing append/rotation handling unchanged beyond export filtering and historical verification. Historical instability remains an evidence-quality warning; a hash pass is not authenticity. Real Windows GUI, permissions, driver registry, long capture limits, and independent review pending. No native driver changes or GitHub publication.
