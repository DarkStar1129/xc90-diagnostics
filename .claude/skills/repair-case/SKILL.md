---
name: repair-case
description: Open, update or close a private repair case in private/cases/ that links DTCs, service document references, readout comparisons and work done. Never committed to git.
---

# Repair cases

Adapted from the repair folder and repair-log idea in tomekness/volvo-vida-claude (MIT).
Cases live in `private/cases/` (git-ignored) and are built from summaries, not raw data.

## Open

Create `private/cases/<yyyy-mm-dd>-<component>.md`:

```markdown
# <Component> — <short symptom>
Status: open | Opened: <date>

## Evidence
| Item | Detail | Source |
|---|---|---|
| DTC | ECM P0171 (VIDA status <raw>) | private/summaries/<file>.md |

## References
| VCC | Title | Applicability |
|---|---|---|

## Plan
- [ ] ...

## Work log
| Date | Action | Result | Source |
|---|---|---|---|

## Verification
Before readout: <id/date> · After readout: <id/date> · Comparison: <summary file>
```

## Update and close

- Each fact needs a source column (summary file, VCC number or dated measurement). No source, no entry.
- Close only after a later readout comparison (`fault-history` skill) or a recorded
  measurement supports it. Set `Status: closed (<date>)` and state what proved it.
  "Code absent after clear" alone isn't enough; it needs a later drive cycle or readout.
- If the case needs a maintenance record, the owner can add it in Workbench's maintenance
  center. Reference it by date/title here, never by copying private exports.
