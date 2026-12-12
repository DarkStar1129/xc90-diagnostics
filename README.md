# XC90 Diagnostics

Three tools from the ongoing 2007 Volvo XC90 3.2 AWD diagnostics project. Each has its own version and can be used independently.

| Tool | Imported version | Role | Start here |
| --- | --- | --- | --- |
| XC90 Workbench | 0.1.62.1 (Windows offline regression-tested candidate) | Windows diagnostics with Mongoose JLR, plus recorded dashboards, maintenance tracking, and VIDA research | [Workbench README](workbench/README.md) |
| XC90 Diagnostic Data Collector | 0.7.4.1 (Windows offline regression-tested candidate) | Capture session evidence, export local VIDA research and assess archive integrity and research coverage | [Collector README](data-collector/README.txt) |
| Mongoose JLR for CachyOS | 0.2.3 (acceptance candidate; development) | Arch split packages for the upstream native driver, native Python J2534 SDK, and adapter health diagnostics | [CachyOS README](cachyos-driver/README.md) |

## Getting started

- **Workbench.** The new target is Windows 10/11 x64 and Python 3.14 x86 for the confirmed 32-bit Mongoose DLL. Run `CHECK_RUNTIME.bat` for static preflight, then `Launch_Workbench.bat` (explicit Python 3.14 x86) from `workbench/` for disconnected offline acceptance. Workbench x64 is an offline CLI/test target only until a separately reviewed transport is available. Keep vehicle disconnected. The immutable legacy baseline is [4841391](https://github.com/DarkStar1129/xc90-diagnostics/commit/4841391bfb848db62514f1fb0c184391035081bd).
- **Data Collector.** The new target is Python 3.14 x64 on the Windows VIDA VM. Run `CHECK_RUNTIME.bat` for static preflight and `START_RESEARCH_CENTER.bat` (explicit Python 3.14 x64) from `data-collector/`. Use the Collector README for existing capture/SQL safeguards.
- **CachyOS adapter tooling.** Review the pinned upstream source and build steps in the CachyOS README. Start with USB-only preflight before testing any vehicle connection.

The collector's VIDA research ZIPs can be imported into Workbench's offline Research workspace. The CachyOS package is a separate development track. The imported Workbench still uses its Windows J2534 backend.

## Offline tests

Run these commands from the repository root using Python 3 on Linux:

```sh
(cd workbench && python3 -u staged_tests.py --core)
(cd data-collector && python3 -u staged_tests.py --core)
# Linux with display/Xvfb only: isolated GUI cases
(cd workbench && python3 -u staged_tests.py --all-gui)
(cd data-collector && python3 -u staged_tests.py --all-gui)
(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance)
```

Windows: run core with the explicit target interpreter, list GUI IDs with `--list-gui`, then run one `--gui-test ID` per invocation using a unique local `--log PATH`. Never run bulk GUI discovery or `--all-gui` on the VIDA VM. See [reliability acceptance](docs/agents/RELIABILITY_0621_0741.md).

## Release engineering

The authoritative shared source is in `shared_core/`; generated compatibility copies retain existing runtime imports. See [developer instructions](tools/release/README.md) and [release engineering](RELEASE_ENGINEERING.md). Run `python tools/release/release_builder.py check` and `python -m unittest discover -s tools/release -v` from the root. Use explicit `sync` after reviewing shared edits and `build --output dist` for a new output directory. Run `python tools/release/verify_build.py dist` (with a display or Xvfb for GUI tests) against the built archives; default full verification requires zero skips. `--headless` checks headless compatibility only. Each application remains independently deployable.

## Working with AI assistants

Claude and ChatGPT follow [AGENTS.md](AGENTS.md). Raw vehicle data stays in the git-ignored `private/` folder; assistants work from sanitized summaries produced by `tools/evidence/xc90_evidence.py`. See [docs/agents/README.md](docs/agents/README.md) for setup and [docs/agents/LINUX_NATIVE.md](docs/agents/LINUX_NATIVE.md) for the plan to run Workbench natively on CachyOS.

## Progress

| Tool | Planned checkpoint |
| --- | --- |
| Workbench | Reliability 0.1.62.1; Windows 644/644 offline tests; default-off sidebar; independent review and physical acceptance pending |
| Data Collector | Reliability 0.7.4.1; Windows 243/243 offline tests; 146-case launch equivalence; sidebar and timer corrections verified |
| CachyOS adapter tooling | Run the 0.2.3 native CachyOS build and adapter-only acceptance (OBD disconnected; `cachyos-driver/review/V0.2.3-ACCEPTANCE.md`) |

The starting point is a source snapshot of the three available release archives. Existing platform and hardware validation notes are in the component directories.

## Repository contents

The import retains the bundled Workbench research and replay fixtures. A vehicle identifier in five test files was replaced with a synthetic identifier, and the Workbench manifest was updated. Keep new vehicle logs, VINs, screenshots, SQL backups and exports, and vendor installers outside Git. Review staged changes before committing new fixtures.

Workbench's [MIT license](workbench/LICENSE.txt) and [third-party notices](workbench/THIRD_PARTY_NOTICES.md) are preserved. See each component's documentation for its upstream references. A private repository is the recommended starting point while reviewing the retained research fixtures and component licensing for any wider distribution.

This is an independent project. Volvo VIDA and vendor installers are obtained separately.
