# Collector 0.6.2 — Service Operation Recovery

Development candidate, 2026-12-05. Passive companion to Workbench 0.1.50. Baseline main `c11c9f3c3d0a9c8f5556c4b6ae28b1219c1f97c8`. No new CAN requests, live service operations, replay allowlist changes, SQL extraction changes or interlock mutation.

## New research-center task

**Service recovery review** accepts 1–128 explicitly selected generic/ECM operation audit JSONL files. It checks the existing supported audit formats, records event ordering, distinguishes verified observations and recorded not-sent from unresolved, detects invalid and duplicate records, and outputs audit and prepared-audit fingerprints rather than filenames, paths, raw replies or VINs. Prepared-only records are conservatively unresolved for legacy history inventory. Missing/incomplete audit is not a verified operation. An independent post-read file may be selected alongside exactly one valid unresolved audit; the proposal contains only its fingerprint and size. This is an operator-selected association, not validated identity, completeness or repair evidence, and never authorizes unlocking.

    py -3.8-32 service_recovery.py "E:\audit.jsonl" --output "E:\new-recovery-report.json"
    py -3.8-32 service_recovery.py "E:\audit.jsonl" --post-read "E:\independent-readout.txt" --output "E:\new-resolution-proposal.json"

Select only approved private evidence. Output must be new. Use the existing ECM candidate audit acceptance tool for detailed fault masks, voltages and response timing; the recovery report complements it. Reference timing is the previously reported Dec 1 VIDA ECM observation (0.047 s, one pending); current bounds remain provisional, not maximum specifications. No capture was reanalyzed this cycle.

Linux Python 3.13.5 with Tk/Xvfb: 100 Collector tests (93 inherited + 7), including interrupted prefixes, acknowledgment without verification, generic and ECM audit handling, not-sent, malformed/duplicate records, sanitized summaries, proposal-only behavior, GUI arguments and exclusive output. Windows acceptance pending. CANExplorer export, VIDA log rotation and live export attachment remain separate future research tasks.
