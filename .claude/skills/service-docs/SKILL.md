---
name: service-docs
description: Find VIDA service document references (VCC number, title, path) for a component or DTC from the document catalog in an approved Collector research ZIP. Metadata only.
---

# Service document references

Adapted from the document-search idea in tomekness/volvo-vida-claude (MIT). This works from
the Collector's exported catalog metadata; it does not query VIDA or read document bodies.

1. Search with several terms, including VIDA's own wording and part names:
   ```sh
   python3 tools/evidence/xc90_evidence.py docs-search private/inbox/<file>.zip lambda sensor
   python3 tools/evidence/xc90_evidence.py docs-search private/inbox/<file>.zip lambda --model-id <id> --year-id <id>
   ```
   Use model and year IDs only if they are recorded in `private/facts.md` with a source.
   Without a filter, say that applicability to the 2007 XC90 is unverified.
2. Prefer, in order: replacement/installation procedures, then checking/fault-tracing
   documents, then general information.
3. Report VCC numbers and titles. Retrieving a document body is a separate step the owner
   runs on Windows (Collector `EXTRACT_SERVICE_DOCUMENTS.bat --vcc ...`). Don't ask for
   bodies to be pasted into chat unless the owner approves that specific document.
4. Never fill in torque values, pinouts, wire colours or voltages from memory. If a value is
   not in a cited document or `private/facts.md`, write "not found in available sources".
