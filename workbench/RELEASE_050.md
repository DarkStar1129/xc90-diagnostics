# Workbench 0.1.50 — Persistent Service Operation Safety

Development candidate, 2026-12-05. Baseline: main `c11c9f3c3d0a9c8f5556c4b6ae28b1219c1f97c8` (0.1.49 / 0.6.1). No live manufacturer-specific activation, hardware testing, expansion to other modules, SRI, keys, or replay changes. All three manufacturer-specific restrictions remain: closed source gate, no shipping class capability, injected-driver only. Generic clearing remains experimental, and is further restricted. Ordinary read-only use does not require an initialized interlock.

## Changes

- `xc90/service_interlock.py`: dedicated local SQLite database `service-interlock.sqlite3` alongside the existing per-user `research.sqlite3` location. No automatic initialization on prepare or on review. The registry records vehicle SHA-256, operation type, prepared-audit fingerprint, unique ticket, and state. It contains no raw VIN or raw diagnostic payload. It is private data and must stay out of git.
- Both generic and ECM prepare paths check history before reading; fresh VIN and module checks still follow. A full synchronous SQLite transaction reserves an unresolved ticket before arming. A vehicle-specific history revision prevents a stale preparation from becoming valid again after another operation completes. A unique partial index and `BEGIN IMMEDIATE` serialize reservations across cooperating local processes. Native service methods require the matching armed preparation and reservation. No request frames or response limits were expanded.
- A valid terminal audit can finalize only the reservation bound to the original preparation fingerprint. Only recorded not-sent or acknowledged/verified outcomes close it; interruptions, unknown results, rejected outcomes, corrupted/missing registry, and finalization failures block further attempts. Verified here means supported diagnostic scope observed, not repair or complete ECU coverage. There is no automatic retry. After uncertainty the transport remains close-only; read-only diagnostics on a new connection can provide independent evidence when separately authorized. Do not reconnect merely to bypass the service restriction.
- Both operations now set a shared any-service-attempt flag before entering the native exchange; separate operation-specific flags remain. A new transport and fresh preparation are required after an attempt. Generic unknown or negative outcomes also defer post-reads and quarantine the transport.
- Offline review: Integrated workspace / Service functions / Active evidence / DIM research adds Recovery review (offline) and Local interlock status. These only review explicit audit selections or read the existing registry. Reports correlate via prepared-audit fingerprints without revealing vehicle hashes or source paths. No unresolved entry can be unlocked through these interfaces.
- `xc90/service_recovery.py` is byte-identical to Collector's module. It reviews up to 128 explicit audit JSONL files and classifies incomplete, invalid, duplicate and unresolved records. A single unresolved audit can be associated with a separately selected post-read fingerprint in a resolution proposal; the independent report's vehicle, date, provenance and completeness still require review. Proposal never changes interlock state.

## Offline acceptance (adapter disconnected)

    py -3.8-32 -m unittest discover -s tests
    py -3.8-32 -m xc90.service_recovery "E:\synthetic-audit.jsonl" --output "E:\new-recovery-report.json"
    py -3.8-32 -m xc90.service_interlock status

The last command should refuse on a fresh installation with no registry; this is expected and must not create a file. Tests explicitly initialize isolated temporary registries and do not touch the owner's real history. The included handoff provides synthetic examples. Linux: `xvfb-run -a python3 -m unittest discover -s tests`.

## Initialization and recovery limitations

The development candidate includes an explicit `service_interlock initialize --history-reviewed` mechanism with repeated `--legacy-audit` arguments. Do not run it for a real vehicle until the legacy history, database location and operational procedure have been independently reviewed. Initialization is exclusive; invalid or unresolved selected legacy audits refuse initialization. Inventory all legacy audits, not just successful ones. Do not delete, replace or recreate a registry to clear a block. The application cannot prove all historical files were provided, or defend against deliberate edits, deletion, restored stale backups, other user accounts, other machines or applications such as VIDA. Keep the registry on a local filesystem; preserve its private audit files and coordinate all service tools. A crash after reservation but before arming can conservatively leave an unresolved entry; no unlock API is supplied in this candidate. A separately reviewed resolution procedure and owner approval are required before any future release clears unresolved reservations. This is a local application safety boundary, not an anti-tamper security system.

## Timing reference

Previously reported passive Dec 1 VIDA ECM clear observation: elapsed_s 0.047, pending_count 1. One observation is not a validated upper bound. The existing 5 s / 8 pending limits remain provisional. A response arriving at the deadline may conservatively be discarded. No new hardware timing measurement in this cycle; actual native timeout behavior and acceptance remain pending.

## Validation

Linux Python 3.13.5 with Tk/Xvfb: 480 Workbench tests (465 inherited + 15). No new vehicle requests exercised on hardware. Regression coverage includes shared flags, cross-connection unknown results, two-process reservation conflict, stale successful-preparation revision, missing/corrupt/schema-changed registry, interruption, audit finalization failure, direct generic private-call rejection and not-sent finalization. Independent review of new interlock, Windows 7 32-bit Python 3.8.10 run and separate approvals remain required. The driver and evidence helper are unchanged. CANExplorer interoperability is deferred to a separate passive research milestone; no external code or dependencies incorporated.
