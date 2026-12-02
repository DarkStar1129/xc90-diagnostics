# Collector 0.6.0 — Post-drive review and export association

28 GUI operating modes. Existing passive capture and SQL extraction retained. No vehicle commands, new replay allowlist entries or SQL query changes.

## Associate Workbench exports

After saving JSON and CSV, finalize the Workbench capture, then select Associate Workbench exports in the Research Center. Select the finalized capture ZIP and the directory containing both exports. The directory search is nonrecursive, bounded and limited to standard XC90 timestamped export names. It refuses symlinks/reparse entries, ambiguous pairs, absent pairs, malformed or simulated JSON and mismatched CSV samples. Original capture, JSON and CSV are copied into a NEW private ZIP with SHA-256 hashes, a review manifest and matched row counts. The original capture is not changed. Timestamps and exact CSV fields must match JSON sample sequences; later JSON samples are allowed. This is association, not origin authentication. It is post-capture discovery, not automatic injection into an open live capture.

```
py -3.8-32 export_association.py "E:\capture.zip" --folder "E:\exports" --output "E:\associated-session.zip"
py -3.8-32 export_association.py "E:\capture.zip" --json "E:\report.json" --csv "E:\samples.csv" --output "E:\associated-session.zip"
py -3.8-32 export_association.py --check "E:\associated-session.zip"
```

Use explicit paths if discovery finds multiple valid pairs. An existing output is never overwritten. Keep originals; do not publish private bundles.

## Post-drive / service readiness

Select 1–8 Workbench JSON reports for a private comparison of measured voltages, supported fault scopes, recurrence and identity-gated TCM data. No vehicle approval is inferred from recordings. Exact mask, missing/invalid response and overlapping session checks are shared byte-for-byte with Workbench. Use existing Manufacturer service evidence mode for VIDA request/response observations and response times. Raw service payloads remain excluded from replay. The new candidate-specific audit format is not yet imported by the existing generic active-audit reviewer.

```
py -3.8-32 postdrive.py "E:\before.json" "E:\after.json" --output "E:\postdrive-review.json"
```

## Validation

88 tests passed on Linux (82 inherited + six new). All 28 GUI forms rendered under Xvfb. Python 3.8 grammar checked. Private actual December 2 export association matched 31 CSV rows to 49 JSON samples; 18 later samples were JSON-only. Bundle round trip checked. Windows 7 acceptance remains pending. The existing capture growth monitor passed the owner's prior Windows 0.5.9 test. VIDA log rotation reconstruction and automatic attachment during capture remain separate future work. No new private captures bundled.

Standard suite: `py -3.8-32 -m unittest discover`.
