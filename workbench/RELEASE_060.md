# Version 0.1.60 — Tk/ttk design foundation

Based on independently reviewed and Windows regression-accepted Workbench 0.1.59 / Collector 0.7.1 (PR #13, merged `55f2474`). Offline development candidate, not hardware-validated.

## Changes
- R59-01/02/04: inventory completeness checks (explicit bytecode-cache exclusions), reject edited mirrors unless explicitly discarded, preserve POSIX permissions. Windows reserved names and case-insensitive inventory collisions refused. Developer-only standalone ZIP verification script.
- R59-03: GUI tests skip only known optional Tk import or root-creation failures, with missing/broken import simulations. R59-06: the two GUI batch launchers pause on failure by default; console tools retain no-argument/failure pauses.
- Shared Tk/ttk design tokens, font preference/fallback, named fonts, 100–200% text scale, light/dark/legacy-style palettes, independent origin/freshness/verification/availability model. Legacy layouts remain accessible with a two-axis scroll viewport.
- Workbench voltage cards preserve original measurement validation, low-supply advisory, source and age; offline review adds safe error status and keyboard bindings, cancels then closes; graph uses distinct axis/grid/series/gap colors. Collector groups all 32 existing tasks with a Transmission alias and All tasks (legacy), retaining argument builders, forms and presets.
- No protected service/transport edits, new requests, hardware operations, driver/firmware/registry changes, journal, worker or GUI dependency migration. W-01/W-06 and protected X-02 unchanged.

## Acceptance
Run the full offline regression suite from the extracted archive. Windows: explicit Python 3.14 x86, log OK and EXIT_CODE=0. Manually verify themes and text scales at 100/150/200%, scroll and keyboard access, and GUI launcher normal/error exit. The large-text legacy layout requires scrolling; full sidebar/controller redesign and comprehensive DPI/accessibility testing remain later work. Legacy palette approximates previous light styling, not a separate UI implementation. No vehicle connection required.
