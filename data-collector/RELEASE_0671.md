# Collector 0.6.7.1 — Windows compatibility hotfix candidate

Baseline: exact Collector 0.6.7 release ZIP, original manifest verified. Workbench 0.1.55 remains unchanged. Windows x64 Python 3.14.10 acceptance for Collector 0.6.7 failed: 168 of 172 passed, three assertion failures, one error (3.435 s). Runtime preflight target matched; incomplete HKCU Mongoose registrations unchanged. No new live vehicle authorization.

## Changes

- `collector.py`: file timestamps use UTC-aware epoch arithmetic on integer `st_mtime_ns`, avoiding Windows local C-runtime conversion failures near the Unix epoch. ISO timestamps are now UTC (`+00:00`); exact nanoseconds are included in additive `mtime_ns` / `source_mtime_ns` fields. Calendar overflow is represented by null, raw nanoseconds, a warning field, and an archive summary warning. Dedicated Workbench exports still require a representable timestamp and in-session numeric timestamp. No change to archive format number, capture scope, SQL access or transport permissions.
- Three failing test assertions in `test_center050.py` and `test_manufacturer058.py` now compare strict resolved input paths at the actual argument positions. This preserves canonical-path validation and confirms that spaces/punctuation are not split into extra arguments. Production argument normalization unchanged.
- Four new timestamp regression tests cover epoch/pre-epoch/subsecond conversion, unrepresentable values, real epoch file snapshot, and a baseline checkpoint with simulated out-of-range metadata.
- Producer version labels updated in Collector, research center, document extract and VIDA research. All 18 shared-module hashes unchanged.

## Verification

Full offline suite on Linux Python 3.13.5: 176 tests, OK (3.574 s). Baseline and new manifests checked; ZIP CRC checked; 18 shared-module contracts pass. Windows 3.14.10 x64 rerun remains required, as does GUI acceptance. No physical adapter/vehicle, live capture on Windows, or new SQL extraction was performed for this hotfix. No GitHub changes. The date conversion is platform-independent, but Windows behavior is not claimed verified until the rerun.

## Acceptance

Extract to a fresh directory, retain 0.6.7 and working evidence. Disconnect vehicle, close VIDA and J2534 Toolbox. From new Collector directory in PowerShell:

```powershell
py -3.14-64 shared_integrity.py --role collector
py -3.14-64 runtime_preflight.py --role collector --output dc-runtime-0671.json
py -3.14-64 -m unittest discover 2>&1 | Out-File dc-x64-0671.txt
$LASTEXITCODE
```

Expected: 176 tests, OK, exit code 0. Launch Research Center and verify saved-evidence catalog task. No registry edits or vehicle connection needed. Record new test and runtime reports before starting 0.6.8.
