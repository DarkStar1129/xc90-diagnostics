# Collector 0.5.9 — Evidence reliability and recorded body diagnostics

- Driver log metadata is refreshed via a read-only open handle before unchanged-file decisions. Compare observed sizes between checkpoints; growth takes precedence over stale timestamps; shrinking or changed nonzero file identity warns of rotation/truncation. Idle/stale are advisory; inaccessible files do not establish logging failure. Size warning still 24 MiB; normal per-file limit 32 MiB.
- Recorded REM / DIM research center task and `recorded_body.py SOURCE --output NEW.json` analyze saved VIDA semantic responses; same implementation as Workbench. Choose full standalone log if capture vehicle log is unstable/partial. Private report, not sanitized; no payload replay or transmit imports. Keep raw files and outputs out of Git.
- Audit reviewer recognizes Workbench's new recorded not-sent outcome, without claiming independent proof.
- SQL templates, SQL execution, replay allowlists and service recognition unchanged. No new vehicle commands.
- Explicit export association remains manual: point live capture at the actual Workbench export folder or copy saved JSON/CSV into the collector Intake folder before final checkpoint, and retain originals separately. CSV unified-bundle attachment, broader sanitized agent output, automatic service acceptance workflow remain deferred.
- Validate on Windows with `py -3.8-32 -m unittest discover`. Linux test results are not physical driver acceptance. Mocked cached-directory regression passed; real NTFS behavior pending.
