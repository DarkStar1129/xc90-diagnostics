# Mongoose JLR — CachyOS edition 0.1.1 (development)

A packaging and USB-preflight overlay for the upstream experimental native Linux driver, not a new kernel driver or a validated vehicle diagnostic product. Target: x86_64 CachyOS, KDE local session, MongoosePro JLR USB ID `18e1:0104`, eventual XC90 Workbench integration. No changes to the upstream wire protocol in this release.

Upstream: https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver
Pinned commit: https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver/tree/d146b1ee52cb4dbd1c53301b9a4817f7364f2050

## Changes since 0.1.0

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

Inspect `PKGBUILD` and the upstream source before running it. Build separately from installation so you can examine the package. Git downloads the exact pinned commit; the Git source uses the normal VCS checksum convention (`SKIP`), with explicit commit verification in `prepare()`. This is not a signed upstream release; the commit pin does not establish author identity. The local build helpers and test file have SHA-256 checksums. Do not bypass integrity checks.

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
- Future integration: implement a native Linux transport backend separate from existing Windows J2534, with explicit 32-bit scalar types (not Linux unsigned long), native pointer width, bounded timeouts and error handling. `PASSTHRU_MSG` contains six 32-bit fields plus 4128 data bytes. Compare against header and mock fixtures. Workbench must own the read-only request policy; the library itself is not a write protection boundary.

## Remove / rollback

Close all diagnostic software. If you explicitly started the optional service, stop/disable the instance first (replace mongoose0 with your instance). If you manually created a vcan interface, remove only that interface once no longer in use. No service is started by this package.

```sh
sudo pacman -R mongoose-j2534-cachyos
sudo udevadm control --reload-rules
# Disconnect and reconnect the USB adapter.
```

This removes package-managed files; no modifications to kernel or firmware to revert. It does not remove manually installed upstream files in /usr/local or rules in /etc, if any. If you have those from prior tests, inspect them separately before installation to avoid loading the wrong library.

## Tests / known limitations

Run overlay tests without hardware: `python -m unittest -v test_doctor`. The PKGBUILD separately runs upstream CTest during makepkg. The 13 packaging overlay tests exercise mocked sysfs detection, permissions, wrong device ID, multiple adapters, all 14 symbol names, and library symbol failures. The new C ABI assertions are compiled during makepkg against the actual pinned upstream header; this has not been run in the authoring environment. No CachyOS build or real adapter testing was possible in the authoring environment. The source fetch and package compilation must be verified on the target system. No GitHub repository was modified.

Licensing: upstream C++ source and its original documentation are LGPL-2.1-or-later; upstream is fetched intact and its LICENSE is installed with the package. Local overlay files are offered under LGPL-2.1-or-later as well. No vendor software is included. If distributing built binaries, comply with upstream LGPL source and notice obligations.

## Vendor reference and research

`vendor-reference.json` records SHA-256 fingerprints and raw MSI string markers from the two supplied archives. `vendor-inventory.py` repeats that inventory locally without executing or extracting the installers. These markers are not a parsed MSI property table or signature verification.

```sh
python vendor-inventory.py /path/to/J2534_MongoosePro_JLR_x64.zip /path/to/J2534_MongoosePro_JLR_x86.zip
```

See RESEARCH.md for the proposed evidence gates. Do not run vendor installer software on CachyOS. Keep the working Windows VIDA installation as a reference.
