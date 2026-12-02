# Handoff

Shared state for Claude, ChatGPT and the owner. Committed to git: no VINs, serials, raw
excerpts or private file contents. Update with the `handoff` skill.

## Current milestone

**M1: offline Workbench on CachyOS** (see `LINUX_NATIVE.md`). The read-only research database change has offline regression coverage. The overall CachyOS milestone still needs a host smoke test.

## Recently done

- 2026-12-02, Codex: imported Workbench 0.1.48 and Collector 0.6.0. Added post-drive
  review and export association. The ECM candidate remains disabled.

- 2026-12-01, Codex: imported Workbench 0.1.46 and Collector 0.5.8. Workbench review paths
  open existing research databases read-only. Collector adds passive service evidence review
  and driver-log freshness and size advisories.

- 2026-12-01, Claude: added the AI assistant kit (`AGENTS.md`, `CLAUDE.md`, `.claude/`,
  `docs/agents/`, `tools/evidence/`). No changes to Workbench, Collector or driver code.
- 2026-11-30, Claude: review of commit `c6fe496`. Findings reproduced offline:
  - read-only CLI paths modify the research database;
  - raw-capture frames are dropped from the result when OBD restore fails;
  - Workbench GUI tests error when Tk is missing.

## Verified vs unverified

- Offline checks for this import: Workbench 454 and Collector 88 tests passed.
  Both source manifests and Python 3.8 grammar verified.
- Not verified: Tk GUI, real Python 3.8 / Windows 7 runs, `makepkg`/CTest, any USB adapter or
  vehicle behaviour.

## Open questions for the owner

No owner decision is pending for this release import.

## Owner decisions

- 2026-12-01: raw scans, screenshots and exports stay out of git.
- No vehicle-write work is approved. A VIDA-performed DTC clear may be captured as evidence
  only.

## Next suggested step

Smoke-test the offline Workbench GUI and research review paths on CachyOS using a copy of the
research database. Verify the file hash before and after review.
