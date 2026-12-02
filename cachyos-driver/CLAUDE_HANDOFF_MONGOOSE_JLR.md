# Claude handoff — Mongoose JLR CachyOS edition

For ChatGPT, another developer or the owner. Full evidence is in `cachyos-driver/review/REVIEW-v0.2.1.md`.
Treat this as a proposal to verify, not as fact. Re-run the commands below.

## Versions and revisions

| Item | Value |
|---|---|
| Reviewed | v0.2.1 at repo commit `1bc08ce` (preserved in git history as the baseline) |
| Produced | v0.2.2 on branch `claude/gifted-dirac-74nn8r` (the session-assigned branch; the owner suggested `review/claude-v0.2.1`). Committed locally, **not pushed** |
| Upstream pin | `dgcarr/Mongoose-USB-2-OBDII-Linux-Driver` `d146b1ee52cb4dbd1c53301b9a4817f7364f2050` = master HEAD on 2026-12-02. Unchanged; nothing newer exists |
| Vendor package | MongoosePro JLR 01.01.16.00; `monpj432.dll` sha256 `2710726f…6929413`, identical to the DLL upstream reverse-engineered |

## Findings summary

- Architecture is right: userspace over `cdc_acm`, no kernel module or DKMS, libusb off.
- The upstream native code is clean: 0 warnings (GCC 13, Clang 18 `-Werror`); CTest 16 pass, 3 skipped for
  lack of `vcan`; ASan and UBSan clean.
- The Python ABI is exact. It was verified with C static asserts, Python `ctypes` and calls into the real `.so`.
- **MJ-01 (Medium):** `read_can` loses frames that upstream returns alongside status 18 or 10. The fix is
  *proposed* as a patch because it touches `core.py`, which needs owner approval.
- **MJ-02 (Medium, fixed):** the health worker imported `mongoose_j2534` from the current directory.
- **MJ-03 (Medium, fixed):** nothing guarded against the packaged SDK tarball drifting from the tree.
- MJ-04 to MJ-18: packaging and integration items, and comparison caveats (version strings are constants,
  voltage is rounded to 100 mV, the timestamp wraps, and the Windows version string contains the adapter
  serial). See the review.
- **XC90 blocker:** high-speed modules use 29-bit ISO15765 and low-speed modules use CAN_PS on pins 3/11.
  The pinned library supports **neither**.
- Windows (static only): the DLL is 32-bit in both installers. It exports 18 functions, including
  `PassThruFirmwareUpdate`. It embeds firmware 1.1.16.0 and bootloader 1.1.8.0. Its registry entry is in the
  32-bit view and advertises CAN_PS and ISO15765_PS. The INF binds only `USB\VID_18E1&PID_0104` to the KMDF
  driver `dtmonpro`.

## Files changed (v0.2.2)

`cachyos-driver/mongoose_j2534/health.py`, `mongoose_j2534/__init__.py`, `test_health.py`,
`test_packaging.py` (new), `mongoose-python-sdk-0.2.2.tar.gz` (replaces 0.2.1), `PKGBUILD`,
`mongoose-doctor` (version string), `README.md`, `TEST-RESULTS.txt`, `review/REVIEW-v0.2.1.md`,
`review/proposed/0001-sdk-keep-frames-on-read-loss.patch`, this file, and `docs/agents/HANDOFF.md`.

## Test results (Ubuntu 24.04 container, Python 3.13.18, not CachyOS)

- Driver tooling: 60/60 OK (`test_doctor test_sdk test_health test_packaging`).
- Proposed patch: `test_sdk` 22/22 OK; the same new tests fail 3 times on v0.2.1.
- Upstream build and CTest as listed above.
- Repo suites unchanged: Workbench 386 run with 6 Tk-only errors, Collector 88, evidence 13, Py3.8 grammar ok.
- **Not run:** `makepkg`/`namcap`/pacman install and remove, SocketCAN tests, any adapter or vehicle test.

## Outstanding issues

MJ-01 (awaiting approval), MJ-04/05/06/13 (packaging; need CachyOS), MJ-11, MJ-12, MJ-17, MJ-18.
Toolbox 3 was not supplied in this session.

## Hardware validation required

Adapter-only plan H1–H7 (review section 11), with OBD disconnected. Firmware should read 1.1.16.0.
Record the USB `bcdDevice`. Run H7 in the Windows 11 KVM guest for the VM baseline.

## Recommended next steps

1. Owner decides on the patch 0001 and on MJ-05.
2. v0.2.3 packaging + first CachyOS `makepkg`.
3. Adapter-only bench (H1–H7).
4. v0.3.0 comparison **built on upstream's step-script harness** (`tools/windows_reference.c`,
   `tools/scripts/`, `mongoose-client --script`), with an allowlist and serial redaction. Do not write a new
   Windows client.
5. v0.4.0: capture VIDA's own 29-bit ISO15765 traffic (USBPcap, read-only, separate approval) to learn the
   filter layout. Implement upstream-first.

## Decisions requiring owner approval

1. Apply `review/proposed/0001-sdk-keep-frames-on-read-loss.patch` (touches `core.py`).
2. Keep, relocate or remove upstream's transmit-capable tools and the root systemd unit in the package (MJ-05).
3. Choose the SDK install layout (MJ-04).
4. Push this branch, and whether to open a PR.
5. Any USBPcap capture with the vehicle connected (v0.4.0), and any Linux vehicle-connected test.

## Reproduce

```sh
git clone https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver.git up && git -C up checkout d146b1ee52cb4dbd1c53301b9a4817f7364f2050
cmake -S up -B b -DCMAKE_BUILD_TYPE=None -DBUILD_TESTING=ON -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_HARDENING=ON && cmake --build b && ctest --test-dir b --output-on-failure
cmake -S up -B bs -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_SANITIZERS=ON && cmake --build bs && ctest --test-dir bs
cc -std=c11 -Wall -Wextra -Werror -Iup/include cachyos-driver/mongoose-abi-check.c -o abi && ./abi
(cd cachyos-driver && python3 -m unittest -v test_doctor test_sdk test_health test_packaging)
(cd cachyos-driver && python3 -m mongoose_j2534 --library "$PWD/../b/libmongoose_j2534.so" exports)
# Vendor (static only; never run the binaries): msiinfo export <msi> Property|File|Registry ; msiextract <msi>
# then pefile for machine/exports/RT_RCDATA, and osslsigncode verify -in monpj432.dll
```

To run the SDK under ASan from Python, preload both `libasan.so` and `libstdc++.so.6`. Preloading only ASan
gives a spurious `__cxa_throw` CHECK failure.
