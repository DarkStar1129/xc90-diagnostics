# Collector 0.6.1 — passive ECM candidate acceptance tools

Reconstructed application source baseline matches merged main `1bc08cee` manifest.
New Research Center task: **ECM candidate audit acceptance**. Select a synthetic candidate v2
JSONL audit, optional original synthetic pre-report, optional separate reference Mongoose TXT or
capture ZIP, and a new report output file. No vehicle connection or SQL extraction needed.

```
py -3.8-32 ecm_acceptance.py "E:\synthetic-ecm-audit.jsonl" --external "E:\synthetic-before.txt" --output "E:\ecm-review.json"
```

- Validates bounded file size, unique JSON keys, event sequence and timezone-bearing timestamps,
  prepared/armed state, raw common diagnostic fields, exact ECM identity and both fault masks.
- Distinguishes prepared-only, armed without acceptance, adapter accepted without response,
  negative, acknowledged without post-read, and acknowledged with supported-mask comparisons.
- Checks optional original report size and SHA-256. Outputs voltage observations and distinct
  per-mask counts/differences; missing post-read is null, not zero.
- Outputs omit raw replies, VIN, filenames, paths and user text. Audit fingerprint and DTC labels
  remain. Review output is structural consistency, not authenticity or proof of a repair.
- Optional independent reference trace observations include terminal result, pending count,
  elapsed driver-call time and partial-snapshot flag. Not associated with the synthetic audit;
  not ECU latency, not an authorization mechanism. The original trace is not changed.
- New outputs are exclusive; no source overwrite. The same analyzer is bundled in Workbench.

Linux Python 3.13.5: 93 unittest tests passed (88 baseline + 5). Python 3.8 grammar checked.
Windows 7/32-bit Python 3.8.10 offline acceptance pending; expected 93 tests with
`py -3.8-32 -m unittest discover`. Collector remains passive; no new transmit path.
Prior export association remains post-capture. Live export attachment and VIDA log rotation
recovery remain outstanding. No new raw vehicle evidence is included.
