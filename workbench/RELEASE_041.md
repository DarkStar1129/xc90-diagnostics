# Workbench 0.1.41 — Volvo SQL intelligence

## Start
Extract separately, close Workbench before backing up research.sqlite3, then launch Launch_Workbench.bat. Windows 7 SP1 and Python 3.8.10 x86 remain the target. No new dependencies.

## Import current evidence
1. Session Review > Import VIDA SQL research ZIP: import the expanded November 29 151343 archive and additional 153706 archive (if not already imported).
2. Integrated workspace > Volvo SQL intelligence. Select the expanded archive with ECU history (not the definitions-only archive).
3. Click Associate follow-up ZIP; select XC90-SQL-Followup-20261129-153637-899268.zip. Confirm these are from the same local VIDA installation. IDs, workshop and local timestamp must match; no implicit cross-archive merging.
4. Reopen Fault investigation and select the expanded archive. Original status labels, numerical counters and follow-up digest are displayed. Different ECM and body protocol labels are preserved, not universally mapped. Conflicting follow-up datasets are withheld; existing primary-source counters take precedence and warnings are shown.
5. In Volvo SQL intelligence, inspect ECU identities and query coverage. Enter historical workshop ID 379 and click Recorded body samples for provisional values from the bundled evidence. This is an explicit historical association, not a same-snapshot ECU identity or a current reading. Network explorer has a module-specific SQL identities shortcut, including ICM and MMM tiles.
6. New Collector 0.5.3 SQL archives can be imported normally. Alternate block layouts and document applicability metadata are kept as offline research.

## Validation
Actual expanded and additional SQL archives imported. Actual follow-up archive hashes verified; 62 status + 52 counter rows linked to eight fault records. 17 exact historical catalog associations and 2 CEM catalog substitutions (held). On November 28 off/idle snapshots: 204 field/sample candidates, 198 provisional decodes and 6 held; 9 provisional enum label candidates (not verified operator semantics). No new live request, write or programming operation. No personal SQL archives bundled.
410 regression tests passed (four added; two older expectations updated for 18 network tiles). Linux Tk smoke tests for intelligence and network windows. Synthetic new CSV format preserves original labels. Python 3.8 syntax and archive manifest checked.

## Limitations
Historical identity matching does not establish exact vehicle/snapshot identity. Body samples are provisional A6/E6 header and big-endian/MSB0 field interpretations; original response samples remain unchanged. Only CCM/REM/PDM/IAM scoped historical body preview; unsupported formulas, excluded/composite/ambiguous layouts held. Enum operator 1/equality remains a candidate interpretation, not approved. No full independent conflict reconciliation or persistent unified session library in this version. CEM substitutions not used for decoding. Service applicability and physical Windows testing pending. Follow-up parser supports the specific fixed-width SQLCMD output format already collected; other layouts rejected. Original archive should be retained privately.
