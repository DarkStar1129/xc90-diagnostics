# Workbench 0.1.47 — Safety hardening and recorded body diagnostics

Baseline: supplied 0.1.46 distribution, not a Git checkout. No GitHub changes.
No new vehicle-write operation; retain 12.2–14.8 V experimental window.

- Generic emissions clear guard checks exact J2534 class and explicit capability. Replay subclass and simulator declare no write capability. This is an application guard, not a sandbox or protection from arbitrary Python code. Fake injected DLL is retained for regression tests; Linux native transports are not approved. No new manufacturer operations or DIM reset.
- Stop before native write is reported as not sent when the transport record establishes it; audit reviewer labels this a Workbench observation, not external proof. A later stop/driver error remains uncertain. No polling window changes.
- Maintenance/reliability/history/evidence/fault imports and notes review use read-only connections; missing tables return empty collections. Explicit mutations still create needed schema. This is a targeted M1 improvement, not a complete audit of every GUI path.
- Integrated workspace > Recorded REM / DIM: choose complete saved VIDA vehicle log, or a supported complete vehicle-log capture ZIP. Select a log session. DIM five recorded REOFF fields; REM global clock and three alarm slots. Same-session exact diagnostic identity, thread pairing, bounded response lengths and time windows. Semantic VIDA messages are already assembled by VIDA, not independent CAN-frame reassembly. Module-clock time is not calendar time. Historical readings remain provisional; no BLOFF SRI counter interpretation.
- Maintenance center > Use recorded DIM: confirms a historical odometer reading for local due assessment only. Does not edit saved jobs or claim current mileage. Verify vehicle and reading date manually.
- New tests exercise copied-attribute transport refusal, replay rejection, cancellation before transmission, read-only database fingerprints, identity and field-length checks, unknown enum handling and session isolation.

Acceptance: use disconnected first. Run `py -3.8-32 -m unittest discover -s tests` from release root; full Windows tests pending. Existing generic clear remains experimental. Do not clear or reset merely to test. No live SRI reset, new Volvo clears, key enrollment or native Linux writes.
