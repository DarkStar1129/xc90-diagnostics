# XC90 Diagnostics

Three tools from the ongoing 2007 Volvo XC90 3.2 AWD diagnostics project. Each has its own version and can be used independently.

| Tool | Imported version | Role | Start here |
| --- | --- | --- | --- |
| XC90 Workbench | 0.1.49 | Windows diagnostics with Mongoose JLR, plus recorded dashboards, maintenance tracking, and VIDA research | [Workbench README](workbench/README.md) |
| XC90 Diagnostic Data Collector | 0.6.1 | Capture session evidence, export local VIDA research and assess archive integrity and research coverage | [Collector README](data-collector/README.txt) |
| Mongoose JLR for CachyOS | 0.2.3 (acceptance candidate; development) | Arch split packages for the upstream native driver, native Python J2534 SDK, and adapter health diagnostics | [CachyOS README](cachyos-driver/README.md) |

## Getting started

- **Workbench.** On the Windows 7 diagnostic laptop, use the existing 32-bit Python 3.8.10 and Mongoose JLR setup. Run `Launch_Workbench.bat` from `workbench/`. To review recordings or research, start with the vehicle disconnected.
- **Data Collector.** In `data-collector/`, run `CHECK_ARCHIVE.bat` to inspect an existing archive, `START_COLLECTOR.bat` to capture a session, or `START_VIDA_RESEARCH.bat` for local VIDA SQL research. Use the collector README for the Windows prerequisites and workflow.
- **CachyOS adapter tooling.** Review the pinned upstream source and build steps in the CachyOS README. Start with USB-only preflight before testing any vehicle connection.

The collector's VIDA research ZIPs can be imported into Workbench's offline Research workspace. The CachyOS package is a separate development track. The imported Workbench still uses its Windows J2534 backend.

## Offline tests

Run these commands from the repository root using Python 3 on Linux:

```sh
(cd workbench && python3 -m unittest discover -s tests)
(cd data-collector && python3 -m unittest discover)
(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance)
```

## Working with AI assistants

Claude and ChatGPT follow [AGENTS.md](AGENTS.md). Raw vehicle data stays in the git-ignored `private/` folder; assistants work from sanitized summaries produced by `tools/evidence/xc90_evidence.py`. See [docs/agents/README.md](docs/agents/README.md) for setup and [docs/agents/LINUX_NATIVE.md](docs/agents/LINUX_NATIVE.md) for the plan to run Workbench natively on CachyOS.

## Progress

| Tool | Planned checkpoint |
| --- | --- |
| Workbench | Validate the 0.1.49 Windows 7 GUI and diagnostic and audit workflows |
| Data Collector | Validate the 0.6.1 service audit workflows on the Windows VIDA laptop |
| CachyOS adapter tooling | Run the 0.2.3 native CachyOS build and adapter-only acceptance (OBD disconnected; `cachyos-driver/review/V0.2.3-ACCEPTANCE.md`) |

The starting point is a source snapshot of the three available release archives. Existing platform and hardware validation notes are in the component directories.

## Repository contents

The import retains the bundled Workbench research and replay fixtures. A vehicle identifier in five test files was replaced with a synthetic identifier, and the Workbench manifest was updated. Keep new vehicle logs, VINs, screenshots, SQL backups and exports, and vendor installers outside Git. Review staged changes before committing new fixtures.

Workbench's [MIT license](workbench/LICENSE.txt) and [third-party notices](workbench/THIRD_PARTY_NOTICES.md) are preserved. See each component's documentation for its upstream references. A private repository is the recommended starting point while reviewing the retained research fixtures and component licensing for any wider distribution.

This is an independent project. Volvo VIDA and vendor installers are obtained separately.
