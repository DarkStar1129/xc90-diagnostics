---
name: fault-history
description: Build a per-ECU/DTC timeline across VIDA readouts, or compare two readouts (for example before and after a DTC clear), from approved Collector research ZIPs.
---

# Fault history and readout comparison

Adapted from the scan-history ledger idea in tomekness/volvo-vida-claude (MIT).

## Timeline across readouts

```sh
python3 tools/evidence/xc90_evidence.py --out private/summaries/<date>-fault-history.md fault-history private/inbox/<a>.zip [private/inbox/<b>.zip ...]
```

The same readout exported in several archives is counted once. Patterns:
- `continuous`: seen in every readout between first and last;
- `reappeared after N absent readout(s)`: gone, then back (often after a clear);
- `absent from last N readout(s)`: not reported recently. That is not proof of a repair.

## Before/after comparison (e.g. a VIDA clear)

1. Run `research-summary` first to get the readout IDs and capture times.
2. Confirm with the owner which readout is "before" and which is "after". Don't guess from times alone.
3. Run:
   ```sh
   python3 tools/evidence/xc90_evidence.py --out private/summaries/<date>-diff-<before>-<after>.md readout-diff private/inbox/<file>.zip --before <id> --after <id>
   ```
4. Report codes gone, still present, and new. Note how many freeze-frame rows existed before,
   because a clear erases them.

## Interpreting

- Raw `status` values are VIDA's; do not translate them into active/intermittent without a source.
- A code that returns soon after a clear points to a live fault. Say so, but don't diagnose
  a cause without supporting evidence (service documents, measurements).
- Record conclusions in a repair case (`repair-case` skill), not in git.
