---
name: evidence-summary
description: Summarize owner-approved XC90 exports (Collector VIDA research ZIPs, Workbench JSON reports) into sanitized Markdown under private/summaries/. Use before analyzing any vehicle data.
---

# Evidence summary

Adapted from the readout idea in tomekness/volvo-vida-claude (MIT), redesigned so raw data
never enters git or the model context.

1. Read `private/approved-inputs.txt`. If the file the owner mentioned is not listed, ask
   them to add it. Do not add entries yourself, and do not open files in `private/inbox/`.
2. Pick the command:
   - Collector VIDA research ZIP: `research-summary`
   - Workbench JSON report: `report-summary`
3. Write a new summary (the helper refuses to overwrite):
   ```sh
   python3 tools/evidence/xc90_evidence.py --out private/summaries/<date>-<short-name>.md research-summary private/inbox/<file>.zip
   ```
   Exit code 2 means the input was refused or invalid. Report the message; don't work around it.
4. Read the summary file, not the input. State:
   - which readouts or sessions it covers and their dates;
   - any dataset whose status is `error` or `skipped` (that data is unknown, not empty);
   - that historical records may include other vehicles (cohort, not VIN-proven).
5. Keep VINs as `vin-sha256:` tags. Never reconstruct or request the full VIN.
