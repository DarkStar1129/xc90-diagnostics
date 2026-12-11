# Application architecture modernization proposal

Claude, 2026-12-11. Proposal only; no source change, transport, bridge or permission is authorized by this
document. Baseline reviewed: `d24e96e` (Workbench 0.1.57, Collector 0.6.9).

## 1. Current limitations

| Area | Today | Consequence |
|---|---|---|
| Presentation | `xc90/ui.py` (1,690 lines) plus 21 modules that each build their own `Toplevel` windows | UI and workflow logic are inseparable; no second front end possible |
| Application logic | Sequencing lives in `Application` callbacks and `finish()` | Hard to test; risky to move service flows |
| Domain | Report dicts and CSV row dicts passed everywhere | Implicit schemas; fixtures drift |
| Transport | `J2534` class with injected-DLL tests; Simulator; ReplayTransport | Sound, but tied to the 32-bit process |
| Persistence | Several SQLite databases opened by many modules, lazily created tables | Migration and read-only discipline must be re-proven per module |
| Research | Catalog intelligence and fault coverage shared by copy | Contract verified, but two copies to maintain |
| Execution | Offline analysis on the Tk thread | Freezes; memory pressure in 32-bit |
| Platform | Windows-only transport; Linux offline only | Expected; must stay explicit |

## 2. Proposed module structure

```
xc90_core/                      # shared library (copied into both release ZIPs by a build step)
  domain/        identities, dtc, measurements, provenance (Source, Freshness), recordings
  evidence/      archive readers/verifiers, VIDA log parsing, capture checkpoints
  catalog/       VIDA SQL catalog loading (streaming), variant matching, parameter qualification
  decoders/      fixed read-only decoders (D904, D905 …) with qualification gates
  analysis/      fault coverage, recurrence, post-drive, transmission timeline
  persistence/   SQLite access: read-only review connections, migrations, backups
  reporting/     JSON/CSV/text renderers, sanitized summaries
  capabilities/  Capability model and per-backend declarations
workbench/
  xc90/transport/   j2534.py, session.py, simulator, replay (unchanged; protected)
  xc90/service/     active_service.py, service_interlock.py, ecm candidate (unchanged; protected)
  xc90/app/         controllers + view-models (no tkinter imports)
  xc90/ui_tk/       Tk views only
collector/
  collector_app/    capture controller, task controllers
  collector_ui_tk/  Tk views only
```

The protected transport and service modules move only by path, if at all, and only in a reviewed PR with
identical behaviour tests; they are not refactored as part of the UI work.

## 3. Dependency boundaries

```
ui_tk  ──▶ app (controllers/view-models) ──▶ xc90_core ──▶ stdlib
              │
              └──▶ transport / service (Workbench only; capability-gated)
```

Rules, enforced by an import-linter style test (standard library `ast` scan):
- `xc90_core` imports nothing from `ui_tk`, `app`, transport or service.
- `app` never imports `tkinter`.
- Only `app` may call transport; views never touch `J2534` or `session`.
- Service flows are reachable only through the existing guards; no new call sites.
- Collector imports no transport module at all.

## 4. Capability-driven behaviour

Each backend declares what it can do; the UI asks the controller, never the transport, and shows unsupported
actions as unavailable with the reason.

| Capability | Windows J2534 (x86) | Simulator | Replay | Linux SDK (future) | Offline review |
|---|---|---|---|---|---|
| Adapter version / voltage | yes | synthetic | recorded | design only | no |
| Generic OBD reads | yes | synthetic | recorded | not available (29-bit ISO-TP missing) | no |
| Volvo UDS reads | yes | synthetic | recorded | not available | no |
| Raw CAN capture | yes | synthetic | no | receive-only research | no |
| Generic emissions clear | guarded, experimental | no | no | **never** | no |
| ECM manufacturer clear | **closed** (three restrictions) | no | no | **never** | no |
| Offline analysis | yes | yes | yes | yes | yes |

The table is data in `capabilities/`, and tests assert that no backend other than the Windows J2534 class can
ever declare a write capability.

## 5. Portability today

| Portable now (Linux tested) | Windows-specific |
|---|---|
| Report review/compare, VIDA log inspection, knowledge DB, SQL catalog intelligence, fault coverage, transmission timeline, post-drive, archive verification, maintenance records, all Collector offline tasks | `J2534` DLL loading and registry discovery, `runtime_preflight` registry/PE sections, Collector capture roots (DrewTech, VIDA paths), SQLCMD/PowerShell SQL extraction, screenshot capture, batch launchers |

## 6. Shared-library recommendation

Replace mirrored copies with one source directory (`xc90_core/`) and a small, standard-library build script
that copies it into each release ZIP and regenerates `SHARED_MODULES.json`. Keep `shared_integrity.py` as the
release-time check. Benefits: one place to fix, no drift by construction, the contract still proves what
shipped. Both applications continue to run and deploy independently.

## 7. Windows and CachyOS strategy

- **Windows (now):** Workbench x86 Python 3.14 (J2534), Collector x64 Python 3.14; Tk UI.
- **Windows (later, separately approved):** x64 front end + isolated x86 worker owning the DLL; read-only op
  set first; service ops absent by default.
- **CachyOS:** all offline features now; live reads only after the driver track delivers verified 29-bit
  ISO-TP and owner-approved acceptance (see `docs/agents/LINUX_NATIVE.md`). The same controllers and views run
  on both platforms; only the backend list differs.

## 8. Persistence

- One persistence module with explicit read-only review connections (`?mode=ro`, `query_only`) and write
  connections only for explicit user actions.
- Numbered migrations per database with a migration test that upgrades every historical schema fixture.
- Large analyses stream from archives instead of materialising all rows (finding F-02).

## 9. Testing strategy

| Layer | Tests |
|---|---|
| `xc90_core` | Unit tests with synthetic fixtures from one generator per format; property tests for decoders' range/shape gates |
| Controllers | Workflow tests without Tk (select evidence → run → view-model state) |
| Views | Xvfb smoke tests per workspace; keyboard navigation checks |
| Boundaries | Import-rule test; capability test; protected-file hash test |
| Platform | Windows acceptance checklist with retained logs and exit codes; Linux 3.13/3.14 suites |

## 10. Incremental migration and rollback

1. Introduce `xc90_core` by moving shared modules **unchanged** (hashes preserved), with the build script.
   Rollback: restore mirrored copies from the previous release.
2. Add controllers for one workspace at a time; old UI calls them first. Rollback per controller.
3. Add the new Tk shell with a legacy-layout switch for one release. Rollback: switch default.
4. Stream catalog loading and move analysis to the job runner. Rollback: keep the old loader behind a flag for
   one release.
5. Only with separate approvals: x86 worker, then an x64 PySide6 view layer.
