# Mongoose JLR — CachyOS edition 0.2.2 (development)

A packaging and USB-preflight overlay for the upstream experimental native Linux driver, not a new kernel driver or a validated vehicle diagnostic product. Target: x86_64 CachyOS, KDE local session, MongoosePro JLR USB ID `18e1:0104`, eventual XC90 Workbench integration. No changes to the upstream wire protocol in this release.

Upstream: https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver
Pinned commit: https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver/tree/d146b1ee52cb4dbd1c53301b9a4817f7364f2050

## Changes in 0.2.2 — review fixes (no new hardware behaviour)

- `mongoose-health`: the isolated worker now always runs the same SDK copy as the parent (`python -P` with a pinned `PYTHONPATH`); a `mongoose_j2534` directory in the current working directory can no longer replace it.
- Packaging: the SDK tarball is built reproducibly and named from `pkgver`; new `test_packaging.py` fails if the tarball, the source tree, the PKGBUILD checksums or the version strings disagree. Run it from this directory: `python -m unittest test_packaging`.
- Independent review: `review/REVIEW-v0.2.1.md`; handoff: `CLAUDE_HANDOFF_MONGOOSE_JLR.md`. A proposed SDK fix that keeps frames delivered with `ERR_BUFFER_OVERFLOW` is in `review/proposed/` awaiting owner approval.
- No change to the upstream pin, native code, wire protocol, CAN or adapter commands.

## Changes in 0.2.1 — expanded adapter health diagnostics

New `mongoose-health` utility, with three independent modes. No simulated adapter, no new CAN protocol support, no vehicle requests or firmware changes. The native upstream revision and SDK's existing receive API are unchanged.

- `report`: USB identity, revision, speed, bus/device enumeration, CDC-ACM binding, character-device and access checks, selected udev properties, visible process holders (best effort), package/kernel/Python information, ABI and isolated library load/export checks. No adapter open or CAN channel. A passing report means preflight prerequisites look satisfied, not hardware validation.
- `bench`: explicit tty and adapter-only acknowledgement required; open, read version, read voltage and close in a separate process; records per-operation elapsed times and numeric/native J2534 errors. Default one cycle; up to five requested cycles, one second between successes; stops at first failed operation, USB identity change or worker deadline. No automatic retries. Refuses root and blocks when a visible process holds the tty or the expected udev ignore property is missing. A crash or timeout leaves adapter cleanup unconfirmed: unplug and inspect before further testing. No physical OBD-disconnection sensor: acknowledgement is the user's responsibility.
- `watch`: bounded USB metadata polling; records changes in enumeration, tty binding and access. Does not open the adapter, load the native library or auto-reconnect. Brief events between samples can be missed; a stable USB connection is not proof of valid adapter communication.
- JSON reports, actionable guidance, min/median/max timings for successful steps. Timings include native call and host overhead and are not calibrated performance limits. Zero voltage with OBD disconnected is expected on some devices; no battery health judgement is made. Reports omit explicit USB serial/VIN fields, but native errors, device descriptions, paths and PIDs may contain local identifiers; review before sharing.

### First run on CachyOS

Install or upgrade with the build instructions below, then physically disconnect the adapter from OBD and close all other clients. Run as your normal desktop user:

```sh
mongoose-health report > mongoose-health-report.json
```

Inspect the report even if the command exits nonzero. Use the exact tty node shown in the report (do not guess):

```sh
mongoose-health bench --node /dev/ttyACM0 --adapter-only > mongoose-health-bench.json
```

Only after one successful cycle, optionally check repeatability:

```sh
mongoose-health bench --node /dev/ttyACM0 --adapter-only --cycles 3 --deadline 45 > mongoose-health-repeat.json
mongoose-health watch --seconds 60 --interval 1 > mongoose-health-usb-watch.json
```

`--deadline` is per worker, not an overall command deadline. Maximum five cycles and 120 seconds per worker; stop at a failure. All three commands write JSON to stdout and return 0 for success or 1 for a reported failure/change (2 for invalid arguments). `watch` also returns 1 if no supported adapter was initially present. Redirecting stdout preserves reports even on reported failures. An interrupted command may not produce a complete report. `--library /absolute/trusted/path.so` is a global option before the subcommand; use only the pinned ABI. A native library load executes its initialization code, even in report mode. Worker isolation protects the reporting process from typical native crashes, not from malicious libraries or kernel/hardware side effects. The process holder check and USB revalidation narrow, but cannot eliminate, races. Do not disconnect/reconnect during a bench operation. Never run the bench with the car connected. If the adapter needs OBD-side power, stop and document that limitation rather than improvising wiring.

The new health command is independent of `mongoose-sdk` and `mongoose-doctor`; both existing commands remain available. For SDK source development, run `python -m mongoose_j2534.health report` from this directory. No GUI or Windows/Linux behavior comparison is included yet.

## Changes in 0.2.0

- Native Python 3.11+ SDK (`mongoose_j2534`) for the pinned upstream Linux library, using ctypes and fixed-width types. No pip dependencies, no Windows DLL, no simulated adapter.
- All 14 upstream exports checked and typed; the public SDK intentionally exposes adapter open/close, version, battery voltage, and experimental raw CAN receive only. No transmission, ISO-TP channel methods, security, programming, reset, DTC clearing, or arbitrary IOCTL interface.
- `mongoose-sdk abi`, `mongoose-sdk exports`, and adapter-only `mongoose-sdk probe`; JSON results, explicit selection, bounded read batches, partial timeout handling, deterministic context-manager cleanup and numeric J2534 errors.
- Nineteen new hardware-free tests cover actual Python code and ABI layouts; the original 13 preflight tests remain. No simulated adapter, no mocked J2534 driver. Build checks compile C ABI assertions and load the real built shared object to validate exports, without hardware.
- Same upstream C++ commit and tty-only backend; no changes to USB protocol or supported vehicle networks. Python library installed into the system Python site-packages; rebuild package after Python minor-version upgrades if needed.

## SDK quick start

After installing the package, with OBD disconnected:

```sh
mongoose-sdk abi
mongoose-sdk exports
mongoose-doctor
# Use the actual tty from mongoose-doctor, not necessarily ttyACM0:
mongoose-sdk probe --device tty:/dev/ttyACM0 --adapter-only > mongoose-sdk-probe.json
```

`abi` does not load the library. `exports` loads the installed native library but makes no PassThru calls. `probe` exchanges adapter commands and reads firmware and battery voltage, then closes. It does not open a CAN channel. Some adapters need vehicle-side power; if it fails disconnected, do not improvise power or repeatedly retry. A zero battery reading without OBD power is not by itself a fault. The probe report is JSON on stdout; errors are JSON on stderr. The CLI is deliberately not a CAN capture utility in this release.

Python (run using system Python, or set PYTHONPATH to the source directory for local SDK development):

```python
from mongoose_j2534 import Driver, J2534Error

try:
    with Driver().open("tty:/dev/ttyACM0") as adapter:
        print(adapter.read_version())
        print(adapter.read_battery_mv() / 1000, "V")
except J2534Error as exc:
    print(exc.operation, exc.status_name, exc.detail)
    raise
```

Use `Driver(library="/absolute/path/to/trusted/libmongoose_j2534.so")` only for a library built from the pinned upstream ABI. The SDK is not compatible with arbitrary J2534 shared libraries or Windows DLLs. `ctypes` cannot protect the process from a crashing or ABI-incompatible native library. Use one process/client and one open adapter at a time. A failed lifecycle or receive call may require closing, unplugging and inspecting the error before starting a fresh process. No automatic retries or recovery writes.

### Experimental receive API (not part of first vehicle test)

`connect_can(bitrate=..., extended=..., acknowledge_bus_risk=True)` opens one raw CAN channel and installs a wildcard pass filter. `read_can(count=32, timeout_ms=100)` returns a `ReadBatch` with decoded frames and the original native status (0, 9, or 16); partial batches are retained. `disconnect_can()` closes the channel; adapter close also retires channels. Frames preserve arbitration ID, address width, payload, native timestamp and RX status. The SDK does not provide an application transmit method. This is **not** proof of electrically silent operation: the CAN controller may ACK or emit errors. Do not use this API on the XC90 before bus, bitrate, address width and electrical behavior are established. The three permitted bitrates are SDK policy, not a declaration of validated XC90 support. No pin switching, K-line, 29-bit ISO-TP or P2 module coverage is added.

## Changes in 0.1.1

- Check all 14 J2534 04.04 export names (presence only, not behavioral conformance).
- Report other devices with vendor ID 18e1 as unsupported candidates; report USB revision and speed.
- Reject ambiguous multiple adapter selection in preflight.
- Compile C11 static ABI assertions against the pinned upstream header during package tests.
- Run overlay unit tests during makepkg. The vendor inventory is an independent, offline research utility; no proprietary binaries are included.
- Same upstream library version 0.1.0 and commit; no new hardware protocol support.

## Build on CachyOS

Disconnect the adapter from the vehicle. Use a normal non-root terminal. Update your system normally before installing build dependencies; do not use `pacman -Sy` alone.

```sh
sudo pacman -Syu --needed base-devel git cmake python usbutils
```

Inspect `PKGBUILD` and the upstream source before running it. Build separately from installation so you can examine the package. Git downloads the exact pinned commit; the Git source uses the normal VCS checksum convention (`SKIP`), with explicit commit verification in `prepare()`. This is not a signed upstream release; the commit pin does not establish author identity. The local build helpers, tests and SDK source tarball have SHA-256 checksums. Do not bypass integrity checks.

```sh
makepkg --nobuild
# Review src/mongoose-upstream, including CMakeLists.txt and packaging/.
makepkg --syncdeps
makepkg --packagelist
```

If the build or tests fail, stop and preserve output. Some upstream tests skip if no vcan interface is available. Do not use `--nocheck`. Install the package only after review:

```sh
makepkg --install
pacman -Q mongoose-j2534-cachyos
pacman -Ql mongoose-j2534-cachyos
```

The package uses your current makepkg compiler flags (no forced CPU target), disables LTO to match upstream, enables upstream hardening, and deliberately selects the kernel CDC-ACM transport, excluding the optional direct libusb backend. No DKMS, kernel headers, firmware flashing, global permission changes, or service auto-enablement. The upstream udev rule matches only the supported USB ID, adds local-seat uaccess and prevents ModemManager probing of that tty. Unrelated serial devices are untouched. The package installs upstream tools, shared library, headers, docs, and an optional SocketCAN systemd service; do not start that service yet.

## Stage 1 — USB-only preflight

With OBD disconnected, plug USB into the laptop. Some hardware may require external power even to enumerate; do not improvise bench power wiring. If needed we will establish the exact adapter's power requirements first.

```sh
lsusb
uname -r
sudo udevadm control --reload-rules
# Unplug and reconnect the USB adapter, then:
mongoose-doctor
mongoose-doctor --json > mongoose-usb-preflight.json
```

Expected: USB `18e1:0104`, a matching `/dev/ttyACM*`, access OK, loadable native library. The report omits USB serial numbers and does not open tty nodes, send USB commands or open CAN sockets; loading the installed shared library is only a local symbol check, not an ABI or vehicle test. A nonzero status means one of the preflight checks failed, not that the adapter is defective. A different ID is not supported by this package: do not broaden udev rules, force-bind the driver, or assume clone protocol compatibility. If `lsusb` shows a different adapter, record the ID and product label. If tty access is denied, verify the active local session and inspect `getfacl /dev/ttyACM0` (replace node as appropriate). Avoid chmod 777, root-running the diagnostic app or disabling ModemManager system-wide.

If enumeration is missing: `journalctl -k -b --no-pager | grep -Ei 'cdc_acm|mongoose|ttyACM|18e1'`. On systems with a modular CDC-ACM driver, `sudo modprobe cdc_acm` is a possible next check. No kernel rebuild is expected.

## Stage 2 — controlled adapter-only testing

Only after USB identity and access are confirmed, with the OBD side still disconnected and no other software holding the adapter:

```sh
mongoose-diag --list
```

This enumerates devices. If a single correct device is listed, the following documented upstream modes explicitly exchange adapter protocol commands. They do not intentionally send vehicle requests; do not run on an attached vehicle during this phase. Use the actual tty node shown by the preflight, not a guessed one.

```sh
mongoose-diag --discover --device tty:/dev/ttyACM0 --timeout-ms 2000
mongoose-diag --inspect --device tty:/dev/ttyACM0 --timeout-ms 2000
```

Stop at errors, unexpected firmware, disconnects or timeouts; do not loop retries. If the adapter cannot work without vehicle power, defer these commands until an appropriate controlled test is planned. Redact serial numbers from shared logs. Do not run upstream transmit, sweep, filter or script probes yet.

## Stage 3 — future vehicle validation (not enabled by this overlay)

- Review known-good VIDA captures and identify bus, bitrate, addressing and request format first. The upstream example was validated on a 2017 XC60, not the 2007 XC90 P2. Raw 29-bit CAN is not the same as 29-bit ISO-TP; upstream pin switching and 29-bit ISO-TP are unsupported.
- Establish whether adapter-level silent/listen-only operation is supported before connecting a CAN channel. The upstream bridge's software transmit gate does not prove electrical silence or absence of ACK/error frames. Do not start a bridge just to guess a bitrate or bus.
- Use a parked vehicle, stable battery support, engine off initially, and one diagnostic client. Validate one established read-only request at a time with recorded traces. No DTC clearing, routines, programming voltage, firmware, or security writes in early releases. Do not replace the working Windows/VIDA setup yet.
- Future integration: implement a native Linux transport backend separate from existing Windows J2534, with explicit 32-bit scalar types (not Linux unsigned long), native pointer width, bounded timeouts and error handling. `PASSTHRU_MSG` contains six 32-bit fields plus 4128 data bytes. Compare against the header and real-driver adapter-only observations. Workbench must own the read-only request policy; the library itself is not a write protection boundary.

## Remove / rollback

Close all diagnostic software. If you explicitly started the optional service, stop/disable the instance first (replace mongoose0 with your instance). If you manually created a vcan interface, remove only that interface once no longer in use. No service is started by this package.

```sh
sudo pacman -R mongoose-j2534-cachyos
sudo udevadm control --reload-rules
# Disconnect and reconnect the USB adapter.
```

This removes package-managed files; no modifications to kernel or firmware to revert. It does not remove manually installed upstream files in /usr/local or rules in /etc, if any. If you have those from prior tests, inspect them separately before installation to avoid loading the wrong library.

## Tests / known limitations

Run overlay, SDK and health tests without hardware: `python -m unittest -v test_doctor test_sdk test_health`. The PKGBUILD separately runs upstream CTest during makepkg. The 13 packaging overlay tests exercise mocked sysfs detection, permissions, wrong device ID, multiple adapters, all 14 symbol names, and library symbol failures. The C ABI assertions and real native library export checks run during makepkg against the actual pinned upstream source; these have not been run in the authoring environment. All 56 Python tests passed locally (13 preflight, 19 SDK, 24 new health tests). No CachyOS build or real adapter testing was possible in the authoring environment. The source fetch and package compilation must be verified on the target system.

Licensing: upstream C++ source and its original documentation are LGPL-2.1-or-later; upstream is fetched intact and its LICENSE is installed with the package. Local overlay files are offered under LGPL-2.1-or-later as well. No vendor software is included. If distributing built binaries, comply with upstream LGPL source and notice obligations.

## Vendor reference and research

`vendor-reference.json` records SHA-256 fingerprints and raw MSI string markers from the two supplied archives. `vendor-inventory.py` repeats that inventory locally without executing or extracting the installers. These markers are not a parsed MSI property table or signature verification.

```sh
python vendor-inventory.py /path/to/J2534_MongoosePro_JLR_x64.zip /path/to/J2534_MongoosePro_JLR_x86.zip
```

See RESEARCH.md for the proposed evidence gates. Do not run vendor installer software on CachyOS. Keep the working Windows VIDA installation as a reference.
