# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

## Current milestone

**M1: offline Workbench on CachyOS** (see `LINUX_NATIVE.md`). No acceptance checks pass yet.

## Recently done

- 2026-12-01, Claude: added the AI assistant kit (`AGENTS.md`, `CLAUDE.md`, `.claude/`,
  `docs/agents/`, `tools/evidence/`). No changes to Workbench, Collector or driver code.
- 2026-11-30, Claude: review of commit `c6fe496`. Findings reproduced offline:
  - read-only CLI paths modify the research database;
  - raw-capture frames are dropped from the result when OBD restore fails;
  - Workbench GUI tests error when Tk is missing.

## Verified vs unverified

- Tested here (Linux, Python 3.13):
  - evidence helper: 13 tests pass;
  - Workbench: 367 run, 6 errors, all from missing `tkinter`;
  - Collector: 68 pass; CachyOS tooling: 56 pass;
  - Python 3.8 grammar check passes.
- Not verified: Tk GUI, real Python 3.8 / Windows 7 runs, `makepkg`/CTest, any USB adapter or
  vehicle behaviour.

## Open questions for the owner

1. Approve M1's first PR (read-only research database for review paths)?
2. Should the Collector get a driver-log preflight warning and a log-size warning before the
   next capture session?

## Owner decisions

- 2026-12-01: raw scans, screenshots and exports stay out of git.
- No vehicle-write work is approved. A VIDA-performed DTC clear may be captured as evidence
  only.

## Next suggested step

M1, PR 1: add read-only opening of the research database for `--vida-db-search`,
`--vida-db-library`, `--definition-audit` and the startup theme lookup.
- Files: `workbench/xc90/knowledge.py`, `vida_db.py`, `definition_engine.py`, `integrated.py`,
  `main.py`.
- New test: `workbench/tests/test_readonly_research.py`, checking that the database hash is
  unchanged after each command.
