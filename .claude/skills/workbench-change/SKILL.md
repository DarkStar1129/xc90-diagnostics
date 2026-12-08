---
name: workbench-change
description: Make a code change to Workbench, the Collector, the CachyOS driver tooling or the evidence helper safely - scope, tests, Python 3.14 and Windows compatibility, Linux portability and vehicle-safety review. Use for any feature or fix.
---

# Making a change

## 1. Scope

- Read `docs/agents/HANDOFF.md` and `docs/agents/LINUX_NATIVE.md`. Work on the current
  milestone unless the owner says otherwise.
- One reviewable PR. Name the files you expect to touch before editing.
- If the change touches any of these, stop and get explicit owner approval first:
  `j2534.py`, `body_live.py`, `active_service.py`, `volvo.py`, `volvo_uds.py`,
  `transport_replay.py`, `trace_index.py`, `cachyos-driver/mongoose_j2534/core.py`, or any
  code that sends to an adapter.

## 2. Rules while coding

- New Windows application releases: Python 3.14 x86 for direct Mongoose Workbench, Python 3.14 x64 for Collector and offline Workbench CLI/tests. Keep stdlib/Tk/ttk and explicit bitness selection. During migration retain Python 3.13 Linux offline compatibility and conservative existing grammar. Do not introduce dependencies or widen transport reachability. Windows 7/3.8 legacy baseline is `4841391`.
- Keep UI, session logic, transport and persistence separate. New logic goes in plain
  modules with tests; `ui.py` only wires widgets to it.
- Read-only by default: open SQLite with `?mode=ro` for viewing, never overwrite user files,
  write exports atomically (temp file plus `os.replace`).
- Linux: no `os.name == 'nt'`-only assumptions in offline paths; per-user data under
  `$XDG_DATA_HOME/xc90-workbench` on Linux; Windows paths unchanged.
- Report missing capability as "unavailable on this backend", never as a failure or zero.

## 3. Tests

- Add tests for new behaviour using synthetic fixtures (`workbench/tests/test_vida_db030.py`
  shows how to build a Collector archive).
- Run the four suites from AGENTS.md plus transitional grammar check. Use Windows Python 3.14 x86/x64 as appropriate; distinguish Linux offline tests, owner-reported passes, actual Windows logs and hardware validation. GUI tests need the `tk` package; say clearly if they were skipped.

## 4. Review checklist (put the answers in the PR description)

- What can this change do to a vehicle? (Expected: nothing new.)
- Can any new path reach the emissions clear or a raw transmit? (Expected: no.)
- Does it read or write private data? Where, and is it read-only?
- What was verified, and what still needs Windows 10/11 Python 3.14, CachyOS hardware or a vehicle?

Finish with the `handoff` skill.
