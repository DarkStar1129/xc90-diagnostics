# Version 0.1.58

# Offline reliability and usability increment — 2026-12-11

Development candidates; not hardware-validated or live-authorized. Based on the owner-approved PR #11 merge `380e709f0f5f604b236e52c2d6afc24f3ec31fda` (Workbench 0.1.57 / Collector 0.6.9). Claude's design-only PR #12 remains draft.

## Changes
- F-01: direct batch launchers pause on failure or no arguments, including ordinary Explorer double-click. Nested research aliases propagate the interactive choice. Set `XC90_PAUSE_ON_EXIT=0` to suppress (automation); any other defined value forces pause. Save original process return code before pause. This intentionally also pauses no-argument terminal launches; Windows manual verification is required.
- F-04: Collector checkpoints report newly encountered/changed out-of-window dedicated-folder exports as `skipped_outside_session_window`, including size and exact timestamp, advisory and archive-summary warning. No bytes captured, no missing-export success, eligible changes can be retried. Existing pre-session unchanged baseline files remain marked `baseline_excluded`.
- F-02: both catalog loaders stream UTF-8 CSV through a hashing reader; validate every dataset, row shape, digest, status and row count even when rows are discarded. Scoped review retains relevant TCM fields/rows and explicitly selected history only, preserves variant matching and conflict evidence. Retention caps: 50,000 rows and 8 Mi characters, independent of existing 64 MiB archive / 250,000 rows per dataset. Oversize refuses analysis, never silently truncates. Not a total process-RSS guarantee.
- F-03: Workbench offline fault coverage and TCM dashboard now use one input form, safe specific messages, background read-only job, progress and cooperative Stop. Tk widgets accessed only on the main thread. A cancelled or mode-changed result is not applied. No adapter access in this worker. Stop during non-streaming log analysis is cooperative at stage boundaries, not immediate termination.
- F-05 (partial): timeline graph inherits theme field and foreground colors when drawn. Still a separate window; full workspace migration deferred.

## Verification
Linux Python 3.13.5, Workbench with Tk/Xvfb: 582 tests OK, exit 0 (36.014 s). Collector: 216 tests OK, exit 0 (9.150 s). Initial shared-contract allowlist mismatch corrected before final rerun. 22 mirrored files verified. Synthetic end-to-end report equality (filtered vs unfiltered), 120,000 discarded parameter rows, cancellation, malformed discarded row and hash rejection, retention-limit rejection. Synthetic 18,721,438-byte uncompressed archive: parser-only tracemalloc peak 72,497 bytes; not equivalent to process RSS or real Windows 32-bit memory. GUI construction, dark graph and select-to-background-result smoke under Xvfb passed with valid synthetic evidence. Python 3.8 grammar parsed; not a Windows 7 support claim. No actual private evidence reopened, no vehicle, no registry or firmware changes.

## Remaining
Windows x86/x64 regression, GUI and launcher acceptance; independent review; real archive and 32-bit memory measurement. Existing Tk-absent test errors, full registry consolidation (protected `j2534.py` untouched), global shared job runner/other review callbacks, full design tokens/controller/sidebar migration remain future increments. W-01/W-06 untouched; all protected service/transport source hashes unchanged. No x86 worker, journal implementation, toolkit migration or new live operations. No release promotion.
