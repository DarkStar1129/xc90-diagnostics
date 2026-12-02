# Claude handoff — Mongoose JLR CachyOS edition 0.2.2

For ChatGPT, another developer or the owner. Treat this as a proposal to verify, not as fact.
Evidence: `review/REVIEW-v0.2.1.md` (findings MJ-nn), `review/V0.3.0-DESIGN.md`, `TEST-RESULTS.txt`,
`CHANGELOG.md`.

## Release

**v0.2.2 — Reliability, Packaging and Safety Corrections.** A development release. It is **not** a stable
release, has not been hardware-validated, and makes no XC90 compatibility claim.

| Item | Value |
|---|---|
| Branch | `claude/gifted-dirac-74nn8r` (pushed) |
| Pull request | **Draft, not merged:** https://github.com/DarkStar1129/xc90-diagnostics/pull/3 |
| Baseline | v0.2.1 = `1bc08ce` |
| Review commits | `f42d53c` (worker cwd fix), `1407b36` (tarball guard), `35e01b1` (review report) |
| Implementation | `0bd8b06` (all code, packaging and tests for 0.2.2) |
| Documentation | `befcc07` (review status, v0.3.0 design, test record, handoffs); this PR-link update follows it |
| Upstream pin | `dgcarr/Mongoose-USB-2-OBDII-Linux-Driver` `d146b1ee52cb4dbd1c53301b9a4817f7364f2050` = upstream HEAD; unchanged |
| Owner approvals used | 2026-12-02: push the branch; MJ-01 change to `core.py`; MJ-02/03 retained and extended; packaging split; draft PR |

## What changed, and how to review it

| Finding | Change | Files | Review focus |
|---|---|---|---|
| MJ-01 | `read_can` keeps frames on `ERR_BUFFER_OVERFLOW`/`ERR_INVALID_MSG` (`ReadLossError.batch`); `ReadBatch.complete`; count > buffer refused before any decode; status/count contract (`read_contract_problem`) checked against upstream `src/can.cpp:246-283`; valid prefix kept on `DataError.batch` | `mongoose_j2534/core.py`, `__init__.py`, `test_sdk.py`, `test_native.py` | Is the contract table right for every upstream path? Is the fault-on-loss policy still wanted? |
| MJ-02 | The worker is `python -I -c <bootstrap> <sdk-root> …`: no cwd, `PYTHON*` or user site. `LD_PRELOAD`/`LD_LIBRARY_PATH`/`LD_AUDIT` are inherited but listed (names only) in `loader_environment` | `mongoose_j2534/health.py`, `test_health.py` | Is anything else inherited that matters? |
| MJ-06 | doctor loads the same absolute library as the SDK (`--library`); doctor and health report realpath and sha256 | `mongoose-doctor`, `test_doctor.py`, `health.py` | — |
| MJ-13 | Wrappers use `#!/usr/bin/python3` and print rebuild steps if the SDK is not importable | `mongoose-sdk`, `mongoose-health` | — |
| MJ-17, MJ-07 | CLI error JSON has `status`/`status_name`; the failed-open message is fixed | `__main__.py`, `core.py` | — |
| MJ-05 | **Split package.** Default: library, headers, udev, SDK, doctor, health, docs. `-devtools`: `mongoose-diag` (has `--transmit-probe`), `mongoose-client`, example. `-socketcan`: bridge + unit + `Restart=no` drop-in. No package enables, starts or restarts anything | `PKGBUILD`, `socketcan-no-restart.conf`, `test_packaging.py` | Manifest lists against `cmake --install`; dependency pins |
| MJ-03 | Reproducible `make-sdk-tarball.sh`; `test_packaging` checks tarball == tree, checksums, versions and manifests | `make-sdk-tarball.sh`, tarball, `test_packaging.py` | — |
| MJ-04 | **Mitigated only.** Standard site-packages layout kept, with rebuild guidance. A private directory, `.pth` or a strict upper bound were not adopted (see README "Python upgrades") | `README.md` | Owner decision on a strict `python<3.(X+1)` dependency |

**Public API change (MJ-01):** `read_can` now raises `ReadLossError` (a subclass of `J2534Error`) for
statuses 10 and 18, and `.batch` carries the delivered frames. `DataError` may now carry `.batch`.
`ReadBatch.complete` is new. Existing `except J2534Error` code still works.

**Split packages vs separate PKGBUILDs:** a split package was chosen. It gives one upstream build and test
run, one version, exact `=pkgver-pkgrel` dependencies, and one checksum list. Separate PKGBUILDs would
build the same source three times and could skew.

## Test results (summary; full record in `TEST-RESULTS.txt`)

- Driver tooling: 81 tests. All 81 pass with `MONGOOSE_TEST_LIBRARY` set to the built library. Without
  it, 76 pass and the 5 native tests are **skipped**. `test_sdk` and `test_native` are clean against the
  ASan+UBSan library.
- Upstream with GCC 13, GCC ASan+UBSan and Clang 18 `-Werror`: each run 16 passed and **3 skipped** (no
  `vcan`). No warnings. The ABI check compiles with GCC and Clang against the upstream header.
- `makepkg` (pacman 6.0.2 on Ubuntu, with Arch flags, `-d`, git source seeded locally and `--holdver`)
  built all three packages with `check()` passing. A throwaway-root `pacman -U`/`-R` test passed, and
  systemd 255 merges the drop-in.
- Repo-wide: Workbench 386 run with 6 Tk-only import errors (baseline); Collector 88 OK; evidence 13 OK;
  Python 3.8 grammar ok. The sensitive-data scan is clean (only the documented synthetic VIN).
- **Not run:** a CachyOS makepkg/namcap and install; SocketCAN CTests; Windows; adapter; vehicle; MJ-01 on
  a real overflowing bus; Python-upgrade acceptance.

## Reproduce (Linux, no hardware)

```sh
git clone https://github.com/DarkStar1129/xc90-diagnostics.git && cd xc90-diagnostics
git switch claude/gifted-dirac-74nn8r && cd cachyos-driver
python -m unittest -v test_doctor test_sdk test_health test_packaging test_native
git clone https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver.git /tmp/up
git -C /tmp/up checkout d146b1ee52cb4dbd1c53301b9a4817f7364f2050
cmake -S /tmp/up -B /tmp/b -DCMAKE_BUILD_TYPE=None -DBUILD_TESTING=ON -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_HARDENING=ON
cmake --build /tmp/b && ctest --test-dir /tmp/b --output-on-failure
MONGOOSE_TEST_LIBRARY=/tmp/b/libmongoose_j2534.so python -m unittest -v test_sdk test_native
cmake -S /tmp/up -B /tmp/bs -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_SANITIZERS=ON
cmake --build /tmp/bs && ctest --test-dir /tmp/bs
MONGOOSE_TEST_LIBRARY=/tmp/bs/libmongoose_j2534.so LD_PRELOAD="$(gcc -print-file-name=libasan.so) $(g++ -print-file-name=libstdc++.so.6)" \
  ASAN_OPTIONS=detect_leaks=0 python -m unittest test_sdk test_native
cc -std=c11 -Wall -Wextra -Werror -I/tmp/up/include mongoose-abi-check.c -o /tmp/abi && /tmp/abi
./make-sdk-tarball.sh && git diff --exit-code mongoose-python-sdk-0.2.2.tar.gz   # reproducible
makepkg --syncdeps     # on CachyOS/Arch only
```

When changing any SDK file, `README.md` or `CHANGELOG.md`: run `./make-sdk-tarball.sh`, put the printed
sums into `PKGBUILD`, then run `test_packaging`.

## Physical adapter acceptance (v0.2.3; OBD disconnected)

The exact CachyOS commands are in `README.md`, "Physical adapter acceptance procedure":
`lsusb`, `mongoose-doctor --json`, `mongoose-health report`, a single and then a 3-cycle bench, `watch`,
the busy-port refusal, `mongoose-sdk probe`, a replug drill, and an optional KVM hand-over.

Pass criteria:
- exactly one `18e1:0104` bound by `cdc_acm`;
- the same library sha256 in doctor and health;
- open, version, vbatt and close all ok, with `cleanup_confirmed`;
- firmware recorded (1.1.16.0 expected). **A different firmware is recorded, never updated.**

## Outstanding issues

- MJ-04 acceptance on CachyOS (a Python minor upgrade, then a rebuild).
- MJ-11 (pass the expected identity to the worker), MJ-12 (killed-worker drill H6), MJ-18 (bind only the
  functions used).
- Upstream (report, don't fork): the `dialout` hint on Arch; `mongoose-client` has no `tty:` selector.
- The adapter's firmware, bootloader and USB revision are unverified. The Toolbox 3 archive was not
  supplied to Claude.

## Decisions requiring owner approval

1. Merge the draft PR (after independent review); and whether 0.2.2 is tagged at all (not as stable).
2. MJ-04: keep "rebuild after Python upgrade", or add a strict `python<3.(X+1)` dependency.
3. v0.3.0: should the comparison runner depend on `-devtools` (`mongoose-client`), or ship its own
   allowlisted runner? The recommendation is to depend on `-devtools`.
4. Any USBPcap capture with the vehicle connected (v0.4.0), and every vehicle-connected test.

## Safety constraints honoured

No firmware flashing or update calls, no module resets, no DTC clearing, no security access, no
immobilizer changes, no CAN transmission, no automatic recovery, no simulated adapter. No vendor binary was
executed or committed; the extracted vendor files stayed in a scratch directory.
