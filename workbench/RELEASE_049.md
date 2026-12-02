# Workbench 0.1.49 — controlled DTC clearing development

Source baseline: merged GitHub main `1bc08cee1f0cbde3a188c78c5c8df987d2307f0a`.
Both application directories were reconstructed from earlier distribution archives plus the
reviewed merge changes, and both SHA-256 manifests matched the GitHub blob hashes exactly.
The previous ECM candidate and tests matched the preserved commit's blob hashes before restoration.

## Authorization and safety

Owner approved generic and ECM-only clearing source development and synthetic-driver tests on
2026-12-02, as recorded in main's `docs/agents/HANDOFF.md`. No physical dry run, activation,
other module write, SRI reset, key programming, or new backend write support is approved.
The distributed candidate has `RELEASE_APPROVED = False`, no shipping ECM capability, no
new live UI/CLI route, and an additional injected-driver-only requirement. This is a source
and application guard, not protection against arbitrary Python execution or malicious injection.
Do not change these restrictions or connect the vehicle for acceptance tests.

## C1–C5 and generic improvements

- C1: durable `sent` after full native acceptance and before reply wait/tracing, and durable
  `response` before post-read. Acceptance is not receipt. A crash during native write or between
  acceptance and fsync can still leave only `armed`; the outcome remains unknown.
- C2: bounded pending/response deadline. No automatic post-read for unacknowledged, negative,
  timeout or conflicting response; quarantine the transport object for close only. This deliberately
  defers a settling interval until separately approved real adapter evidence is available. No automatic retry.
- C3: acknowledgment remains independent of post-read status. Failed post-read stays acknowledged
  but not verified. An interrupted response wait preserves the sent event.
- C4: separate ECM capability and attempt flag, strict exact transport and ECU identity, same
  connection epoch, typed confirmation, fresh preconditions, external report hash, two supported
  masks. Existing generic emissions guard not a prerequisite for ECM candidate. Attempt flags are
  conservative for the lifetime of the transport object. The 12.2–14.8 V engineering window is unchanged.
- C5: capability read from the exact class in both the generic guard and native fixed operation.
- Per-instance nonblocking reentrant lock across prepare/execute and ordinary adapter methods,
  including body-channel capture; concurrent callers refused, not queued. It is not process-wide
  adapter exclusion and does not protect direct DLL calls or hostile same-thread Python callbacks.
- Generic clearing preparation now checks connection epoch; its existing audit format and
  generic functional broadcast scope are unchanged. No change to replay/trace allowlists.

## Offline review

Integrated workspace → Service functions / maintenance reset log → Active evidence / DIM research
→ ECM candidate (offline). Select a synthetic candidate v2 audit JSONL. Review reports deliberately
exclude VIN, raw replies and paths. The synthetic review cannot be linked as a performed maintenance
operation. Existing generic audit and real external VIDA evidence links remain unchanged.

CLI from the Workbench directory (replace example filenames):

```
py -3.8-32 -m xc90.ecm_acceptance "E:\synthetic-ecm-audit.jsonl" --external "E:\synthetic-before.txt" --output "E:\ecm-review.json"
```

Candidate v1 logs are intentionally not accepted by the new reviewer because they lack durable
acceptance and response boundaries. Optional `--reference` provides a separately selected offline
Mongoose trace or capture ZIP for independent aggregate timing observations; never automatically
associates it with this synthetic audit. Existing post-drive comparisons retain the separate masks.

## Test and review boundary

Run `py -3.8-32 -m unittest discover -s tests` on Windows 7 while disconnected; expected 465 tests
with Tk. Linux Python 3.13.5 with Tk/Xvfb: 465 passed (446 baseline + 19). Native driver calls were
mocked. Python 3.8 grammar checked; no Windows 7/32-bit execution, physical trial or independent
review of this version. Unchanged CachyOS driver/evidence helper suites were not rerun (app-scoped
source baseline only). Independent review must check exclusive ownership, native API timing,
pre/post freeze-frame completeness, durable crash windows, guard enforcement, and audit consistency.
External evidence is hashed, not authenticated or completeness-verified. No observed fault does not
mean repaired or inspection ready. No new raw vehicle data supplied to the code or fixtures.
