# Mongoose JLR — CachyOS edition 0.2.3 (acceptance candidate; development)

A packaging, Python SDK and adapter-health overlay for the upstream experimental native Linux driver for
the Drew Technologies MongoosePro JLR (USB `18e1:0104`). It is not a new kernel driver, and it is not a
validated vehicle diagnostic product. Target: x86_64 CachyOS with KDE, and eventually XC90 Workbench.

- Upstream: https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver, pinned at
  [`d146b1e`](https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver/tree/d146b1ee52cb4dbd1c53301b9a4817f7364f2050).
- History: [CHANGELOG.md](CHANGELOG.md). Independent review: [review/REVIEW-v0.2.1.md](review/REVIEW-v0.2.1.md).
  Handoff: [CLAUDE_HANDOFF_MONGOOSE_JLR.md](CLAUDE_HANDOFF_MONGOOSE_JLR.md).
- Status: v0.2.3 is the **native CachyOS and adapter acceptance candidate**. **No part of this overlay has
  been tested with a physical adapter yet**, and it is not hardware-validated. XC90 compatibility is
  **not** established. The pinned library supports neither 29-bit ISO15765 (the XC90's high-speed
  modules) nor pin-switched CAN on pins 3/11 (its low-speed modules).
- Scope: a general-purpose Mongoose J2534 driver and SDK, with a separate Volvo compatibility layer. No
  vehicle definitions are hard-coded in the driver.
  - P2 (2007 XC90) is the primary development and validation target.
  - P1 (C30/S40/V50), P3 (upstream's XC60), P80, SPA and CMA are **research targets, not compatibility
    claims**.
  - Design: [review/MULTI-VOLVO-ARCHITECTURE.md](review/MULTI-VOLVO-ARCHITECTURE.md). Roadmap:
    [review/REVIEW-v0.2.1.md](review/REVIEW-v0.2.1.md) §7.

## Packages

One PKGBUILD builds three packages from a single upstream build (an Arch split package):

| Package | Contents | Install? |
|---|---|---|
| `mongoose-j2534-cachyos` | `libmongoose_j2534.so`, headers, pkg-config/CMake files, udev rule (uaccess + ModemManager ignore), Python SDK, `mongoose-sdk`, `mongoose-doctor`, `mongoose-health`, upstream and overlay docs, `libmongoose_j2534(7)` | **Default** |
| `mongoose-j2534-cachyos-devtools` | upstream `mongoose-diag`, `mongoose-client`, `mongoose-example-obd` and their man pages. **Can transmit**: `mongoose-diag --transmit-probe` sends an OBD frame, and `mongoose-client` runs scripts with `write`/`periodic`/`setconfig` | Only when you need them. Not for the first adapter tests |
| `mongoose-j2534-cachyos-socketcan` | upstream `mongoose-socketcan`, `mongoose-socketcan@.service` (runs as root when started), and a drop-in setting `Restart=no` | Not before v0.4 |

The default package never starts a service, never enables CAN transmission, never reopens or resets the
adapter automatically, and needs no root for diagnostics. Its only system change is the udev rule for
`18e1:0104` ttys. No package enables or starts the SocketCAN unit. Upstream's own unit restarts after a
failure, and the drop-in turns that off; to opt back in for one instance, use `sudo systemctl edit
mongoose-socketcan@<if>`. Nothing is removed from the upstream source.

## Build and install on CachyOS

Disconnect the adapter from the vehicle and work as your normal user, in Bash.

```bash
sudo pacman -Syu --needed base-devel git cmake python usbutils libarchive
git clone https://github.com/DarkStar1129/xc90-diagnostics.git
cd xc90-diagnostics/cachyos-driver
python -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance
makepkg --verifysource
makepkg -C --syncdeps 2>&1 | tee makepkg-0.2.3.log
makepkg --packagelist
```

**Record the package digest now, at build time, and keep the archive.** Acceptance later compares the
installed system against this exact archive, and the digest you record here is the trust anchor. It is
never computed from the archive during acceptance.

```bash
pkg=$PWD/mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar.zst   # the exact name from makepkg --packagelist
sha256sum "$pkg" | tee -a ~/mongoose-build-digests.txt       # keep this record outside the repository
sudo pacman -U "$pkg"
pacman -Qi mongoose-j2534-cachyos
pacman -Ql mongoose-j2534-cachyos
```

`makepkg` verifies every local checksum and the upstream commit. Its `check()` then runs:
- upstream CTest (three SocketCAN tests skip without `vcan`);
- the doctor, SDK, health, native-binding, provenance and acceptance-integration tests;
- the C ABI assertions;
- an export check of the library it just built.

Do not use `--nocheck`. If anything fails, stop and keep the log.

The optional packages, only when you deliberately need them (never the acceptance reference):

```bash
sudo pacman -U mongoose-j2534-cachyos-devtools-0.2.3-1-x86_64.pkg.tar.zst
sudo pacman -U mongoose-j2534-cachyos-socketcan-0.2.3-1-x86_64.pkg.tar.zst
```

After installing or upgrading, reload udev and replug the adapter:

```bash
sudo udevadm control --reload-rules
```

## Physical adapter acceptance procedure (v0.2.3; adapter only)

**Never connect the OBD-II side during this procedure.** Run everything as your normal user in Bash, keep
every JSON file locally, and redact serial numbers before sharing anything. Stop at the first unexpected
result and keep its output. Do not retry in a loop, reflash or reset.

Set these once. `pinned` is the digest you recorded at build time; do not recompute it here.

```bash
repo=/absolute/path/to/xc90-diagnostics                       # the reviewed Git checkout you built from
pkg=/absolute/path/to/mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar.zst
read -r -p 'Package SHA-256 recorded at build time: ' pinned
acc=(--package "$pkg" --package-sha256 "$pinned")
```

1. Prepare: close VIDA, the Windows VM, any bridge and serial terminals. Install only the default
   package. Make sure `LD_PRELOAD`, `LD_LIBRARY_PATH`, `LD_AUDIT` and `PYTHONPATH` are unset. Unplug and
   replug the USB cable.
2. **Independent provenance check, before trusting the installed SDK** (FU-1). A modified installed
   verifier cannot vouch for itself, so this runs the verifier from the **reviewed Git checkout**. No code
   from the supplied archive is ever extracted or executed:
   ```bash
   ( set -euo pipefail  # FU-1 standalone check
     [[ "$pinned" =~ ^[0-9a-f]{64}$ ]] || { echo 'recorded digest missing or malformed' >&2; exit 1; }
     git -C "$repo" diff --quiet HEAD -- cachyos-driver/mongoose_j2534/provenance.py   # verifier unmodified
     python3 -I "$repo/cachyos-driver/mongoose_j2534/provenance.py" "${acc[@]}" > accept-00-provenance.json
   ); echo "step2-exit=$?"
   ```
   Expect `step2-exit=0` and `"eligible": true`. Any other exit status is a failure; stop:
   - 1: verification failed (reason codes in the JSON);
   - 2: usage error;
   - 3: internal error.

   The verifier compares the archive with the recorded digest **before** any tool reads it. It then:
   - compares the installed library, SDK sources, bytecode and entry points with the archive;
   - checks for stray module files, and package ownership and version;
   - confirms the archive's `provenance.py` equals this reviewed verifier (`verifier_source_mismatch`
     otherwise).
3. USB identity:
   ```bash
   lsusb -d 18e1:
   journalctl -k -b --no-pager | grep -Ei 'cdc_acm|ttyACM|18e1' | tail -20
   ```
   Expect exactly one `18e1:0104` device and one `ttyACMn` bound by `cdc_acm`. Any other ID: stop, and
   note the ID and the label on the adapter.
4. Preflight. Neither command opens the adapter. `report` loads the library only in an isolated worker,
   and only after the pre-load verification passes.
   ```bash
   mongoose-doctor --json > accept-01-doctor.json; echo "exit=$?"
   mongoose-health "${acc[@]}" report > accept-02-report.json; echo "exit=$?"
   ```
   Expect:
   - `ready_for_bench`, exit 0 and `"ok": true`;
   - driver `cdc_acm`, `ID_MM_DEVICE_IGNORE` 1, access true, an empty `loader_environment.set`;
   - **`acceptance.passed: true`**, with outcome `software_provenance_and_preflight_accepted`.
     `acceptance.operation.adapter_tested` is false: a report never accepts the adapter. Without an
     adapter attached the outcome is `software_provenance_only`, and the exit status is 1. A run without
     the package options is a development run (`development_only`) and is never acceptance evidence;
   - the library worker's provenance checkpoints `preload` and `postload` both `ok`;
   - the same library sha256 in doctor, the report and the archive (`provenance.package.library_sha256`).

   Record `revision` (USB bcdDevice). Doctor is a supplementary cross-check only.
5. One adapter-only cycle, using the exact node from step 3:
   ```bash
   mongoose-health "${acc[@]}" bench --node /dev/ttyACM0 --adapter-only > accept-03-bench.json; echo "exit=$?"
   ```
   Expect:
   - exit 0, `acceptance.passed: true`, outcome `adapter_bench_accepted`;
   - open, version, battery_mv and close all `ok`, and `cleanup_confirmed: true`;
   - provenance checkpoints `preload`, `postload`, `before_open` and `after_close` all `ok`;
   - firmware should read `1.1.16.0`. **Any other firmware: stop and record it. Do not update the
     firmware.** A battery reading of 0 mV is normal with OBD disconnected.

   The worker builds its own reference from the archive and digest, verifies before loading, checks the
   mapped library before opening, and checks again after closing. It opens only the adapter the parent
   selected, re-checking the USB identity before and after open, and never moves to another adapter.
6. Repeatability and USB stability:
   ```bash
   mongoose-health "${acc[@]}" bench --node /dev/ttyACM0 --adapter-only --cycles 3 --deadline 45 > accept-04-repeat.json
   mongoose-health watch --seconds 60 --interval 1 > accept-05-watch.json
   ```
   Expect exit 0 and `adapter_bench_accepted` only if **every** cycle passed, including all of its provenance
   checkpoints. Every cycle verifies against the same reference. Before each cycle the health parent
   re-checks the library it verified, and each worker enforces that fingerprint before loading and before
   opening. A library that changes stops the run before any further adapter operation (`rejected`).
7. **Busy-port refusal** (tests the health tool's visible-holder refusal only):
   ```bash
   python3 -I -c 'import os, signal, sys; os.open(sys.argv[1], os.O_PATH | os.O_CLOEXEC); signal.pause()' /dev/ttyACM0 &
   holder=$!; sleep 1
   mongoose-health "${acc[@]}" bench --node /dev/ttyACM0 --adapter-only --expect-refusal busy > accept-06-busy.json; echo "exit=$?"
   kill "$holder"
   ```
   Expect exit 0 with outcome `expected_refusal_confirmed`, problem `busy`, and no bench cycle.
   `--expect-refusal busy` never starts a worker or opens the adapter. If the refusal does not happen, it
   exits 1 with `expected_refusal_not_observed`. The same holder with an ordinary `bench` (no
   `--expect-refusal`) exits 1, so a refusal can never be mistaken for a successful bench.
   - The holder opens the node with `O_PATH`, which is intended to avoid the tty driver's normal open
     operation: no serial bytes, and no deliberate modem-control change.
   - An ordinary serial-port open (a terminal program, or even `exec 3<>/dev/ttyACM0`) runs the cdc_acm
     open path, which can send CDC-ACM control-line (DTR/RTS) requests to the adapter. **Do not** fall
     back to `screen` or any other conventional tty-opening program. If the `O_PATH` holder cannot be run
     as written, record the drill as not run.
   - This does **not** test the upstream driver's own exclusive locking (`flock`/`TIOCEXCL`).
   - The holder's actual USB behaviour on the physical adapter is **unverified**; do not claim USB silence
     without a capture.
8. SDK probe, a secondary cross-check (not a substitute for steps 5–6):
   ```bash
   mongoose-sdk "${acc[@]}" probe --device tty:/dev/ttyACM0 --adapter-only > accept-07-probe.json; echo "exit=$?"
   ```
   Expect exit 0, with outcome `adapter_probe_accepted`.
9. Replug drill: with no command running, unplug, wait 10 s, replug, and repeat steps 4 and 5. Record any
   change of node or devnum. Never unplug during an active native call.
10. Repeat step 2 at the end; the installed files must still match.

Acceptance means steps 2–10 match expectations and the files are kept. The KVM hand-over and Windows
comparison belong to v0.3.0. Report results in `docs/agents/HANDOFF.md`, as a summary only; share only
sanitized evidence through the approved-inputs workflow.

## Python upgrades

The SDK is installed into `/usr/lib/python3.X/site-packages`, which is standard for Arch Python packages.
Arch rebuilds its own Python packages when Python's minor version changes; a locally built package is not
rebuilt automatically. After CachyOS upgrades Python to a new minor version, `mongoose-sdk` and
`mongoose-health` print rebuild instructions instead of a traceback. Rebuild with:

```sh
cd xc90-diagnostics/cachyos-driver && makepkg -f && sudo pacman -U mongoose-j2534-cachyos-[0-9]*.pkg.tar.zst
```

Check with `pacman -Qo /usr/lib/python3.*/site-packages/mongoose_j2534/__init__.py` and
`python -c 'import mongoose_j2534'`. The native library and udev rule are unaffected by Python upgrades.
The alternatives were rejected or left open:
- A private module directory would stop `import mongoose_j2534` working for Workbench and your own scripts.
- A `.pth` file or `PYTHONPATH` edit would change Python's import path globally.
- A strict `python<3.(X+1)` dependency would make `pacman -Syu` refuse the Python upgrade until you
  rebuild. That is an owner decision.

Acceptance of this layout on CachyOS is pending.

## SDK quick start

```sh
mongoose-sdk abi        # Python layout only; no library load
mongoose-sdk exports    # loads /usr/lib/libmongoose_j2534.so; no adapter calls
mongoose-sdk probe --device tty:/dev/ttyACM0 --adapter-only    # opens, reads version and voltage, closes
mongoose-sdk --package "$pkg" --package-sha256 "$pinned" exports   # acceptance mode (FU-1), see below
```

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

- `Driver(library=...)` accepts only an absolute path to a library built from the pinned upstream ABI.
  It is not compatible with other J2534 libraries or Windows DLLs.
- Use one process and one adapter at a time, and always use the context manager. A failed open, close or
  receive marks the `Driver` faulted: close it, unplug, inspect, and start a fresh process.
  Nothing is retried automatically.
- `Version.firmware` comes from the adapter. `driver` and `api` are constants in the upstream library
  (`0.1.0-experimental`, `04.04`). `read_battery_mv()` is rounded to 100 mV by the library, as the vendor
  DLL does.

### Experimental receive API (not for the vehicle yet)

`connect_can(bitrate=..., extended=..., acknowledge_bus_risk=True)` opens one raw CAN channel with a
wildcard pass filter. `read_can(count, timeout_ms)` returns a `ReadBatch` with these fields:
- `status`: the native status, never rewritten. 0 means all requested, or everything queued for a zero
  timeout; 9 means fewer than requested before the timeout; 16 means empty.
- `native_count`: the count the native call reported.
- `frames`: every message that passed validation, in native order.
- `invalid`: `(native index, reason)` for each rejected message.
- `problems`: SDK validation and data-loss reasons.

`batch.complete` is true only when the native status is 0, at least one message was returned, every
message validated, and there was no loss or contract problem. `batch.data_lost` is true when a message was
rejected or the driver reported loss.

Exceptions: no batch attached to an exception ever claims to be complete.
- `ReadLossError` (a `J2534Error`): the library reported lost or discarded frames (`ERR_BUFFER_OVERFLOW`,
  `ERR_INVALID_MSG`). `.batch` holds what was delivered.
- `DataError`: SDK validation failed. Either a message was malformed (the other messages are still in
  `.batch.frames`, and the malformed ones are listed in `.batch.invalid`), or status and count
  disagree. `.batch` is `None` if the reported count exceeded the buffer, in which case nothing was read.

There is no transmit method. Opening a channel is **not** electrically silent: the controller may ACK and
send error frames. Timestamps are a 32-bit device microsecond counter that starts at open and wraps after
about 71.6 minutes. Do not use this API on the XC90 before bus, bitrate, ID width and electrical
behaviour are established.

## Health tool

- `report`: USB identity, binding, access, udev, process holders, package and ABI. The library is loaded
  in an isolated worker, and its path and sha256 are recorded, along with `loader_environment`. **Never
  opens the adapter.**
- `bench`: adapter-only open, version, voltage and close in a separate process. At most 5 cycles and
  120 s per worker. Stops at the first failure or USB change. Refuses root and busy ports. If the worker
  times out or crashes, adapter cleanup is unconfirmed (`cleanup_confirmed: false`): unplug before testing
  again.
  - The parent passes the selected adapter's identity to the worker (USB path, bus/device number,
    revision, node, rdev, driver, owner/mode, access). The worker refuses a mismatch, re-checks
    immediately before open, and checks again after open. If it changed, it closes and reports `changed`.
  - A change in the instant between the last check and the native library's own `open(2)` cannot be
    excluded from userspace. Upstream narrows it by re-checking VID/PID and taking `flock`+`TIOCEXCL`.
    A re-enumeration in that window is caught by the check after open, but by then the adapter-management
    open sequence has already been sent to whatever device was there.
- `watch`: USB metadata polling only.

### Provenance (FU-1) and acceptance mode

`--package <archive> --package-sha256 <digest recorded at build time>` (global options, before the
subcommand, always together) switch `mongoose-health report|bench` and `mongoose-sdk exports|probe` into
acceptance mode. Each process builds its own reference from the archive; no verdict or reference is ever
passed in. The health parent passes its verified file fingerprint to each worker only as a continuity check:
a worker refuses before load and before open if its library differs from it, and it never takes the value
as provenance. The sequence is:

1. environment eligibility (installed SDK copy, isolated interpreter, no `LD_*` overrides);
2. the pinned archive: digest equals the recorded one; name `mongoose-j2534-cachyos`, `x86_64`; version
   consistent with the SDK; exact, single, regular members (bsdtar only decompresses, and Python's
   `tarfile` selects members by exact name);
3. the installed system against the archive: library (stripped package member) by hash, path and
   symlinks; every SDK `.py`, packaged `.pyc` and entry point by hash; no stray module files, directories
   or symlinks in the SDK directory; the modules actually imported come from the verified copy; pacman
   ownership and installed version (supplementary, not content evidence). **A failure stops here: the
   native library is not loaded;**
4. load the library;
5. `/proc/self/maps` must show the verified file (same device, inode and path) and no deleted or
   conflicting `libmongoose_j2534` mapping, and the file's fingerprint, including ctime, must be unchanged.
   **A failure means no adapter open;**
6. the same check again immediately before open;
7. only the approved adapter-management calls (open, version, voltage, close);
8. the same check after close. A failure there makes the run fail even though the operations completed;
9. the report: `provenance` with checkpoints, reasons, the recorded package digest, the archive basename
   and `.BUILDINFO` hash, expected and observed library hashes, and the file fingerprint. Non-system
   paths are redacted.

The health parent also validates every worker's provenance report strictly against its own check:
- fields and types;
- the recorded digest, the package summary, and the expected and observed hashes;
- the resolved path and the complete fingerprint;
- unique, ordered and boolean checkpoints, with the required stages present;
- eligibility consistent with the reasons.

It fails closed on anything missing, malformed or contradictory, and on a library that changes between
bench cycles.

**The `acceptance` block** (health report/bench and `mongoose-sdk exports`/`probe`) has four separate
parts:
1. `environment`: eligibility of the interpreter, SDK copy and loader environment;
2. `provenance`: package and native library across the parent, every worker, every cycle and every
   checkpoint;
3. `operation`: whether the requested operation completed, its problem code, and whether the adapter was
   exercised (`adapter_tested`);
4. `outcome` and `passed`.

`passed` is the only pass/fail verdict. In acceptance mode the exit status is 0 exactly when it is true,
and `ok` equals it. The success outcomes are:

| Command | Success outcome | Adapter accepted? |
|---|---|---|
| `report` | `software_provenance_and_preflight_accepted` | no |
| `exports` | `software_provenance_accepted` | no |
| `bench` | `adapter_bench_accepted` | yes |
| `probe` | `adapter_probe_accepted` | yes |
| `bench --expect-refusal busy` | `expected_refusal_confirmed` (negative drill) | no |

Other outcomes:
- `software_provenance_only`: the software verified, but the operation did not complete, for example no
  adapter;
- `rejected`;
- `development_only`: no package options. It never passes, and the exit status then reflects the
  operation only.
An explicitly supplied reference that fails is an acceptance failure; it never falls back to a development
run. Without the options, runs are development runs (`provenance.mode: development`, never eligible).

Limits, stated in every report:
- this identifies the mapped file; it does not prove every mapped byte;
- dependencies (libstdc++, libgcc_s, libc) and the Python interpreter are not verified;
- a check-to-load race remains (narrowed, not eliminated);
- a modified verifier cannot attest to itself, hence the standalone check in acceptance step 2;
- none of this protects against a compromised privileged host.

`pacman -Qo` on the `/usr/lib/libmongoose_j2534.so` symlink reports the owner of the link itself, not of
its target. It is the resolved-path check that binds the default path to the verified library.

The installed `mongoose-health` and `mongoose-sdk` run as `/usr/bin/python3 -I`: `PYTHONPATH`, the user
site directory and the current directory cannot supply the SDK. The worker is isolated the same way and
imports only the parent's own SDK copy and the standard library. `LD_PRELOAD`, `LD_LIBRARY_PATH` and
`LD_AUDIT` are inherited and listed (names only), because they change which native code loads.

Every report has an `acceptance` block. It is `eligible: false`, with reasons, when:
- the SDK is not the installed package copy;
- the parent honoured Python import overrides;
- any loader override is set.

Development from the repository stays supported, explicitly:
`python -m mongoose_j2534.health report` from `cachyos-driver/`, or
`PYTHONPATH=/path/to/cachyos-driver python -m mongoose_j2534.health …`. Such runs are labelled
development, not acceptance. Exit codes: 0 ok, 1 reported
failure or change, 2 invalid arguments. Reports contain no serial or VIN fields, but paths and device
descriptions may identify your machine.

## Remove and roll back

```sh
sudo pacman -R mongoose-j2534-cachyos-socketcan mongoose-j2534-cachyos-devtools   # if installed
sudo pacman -R mongoose-j2534-cachyos
sudo udevadm control --reload-rules    # then replug the adapter
```

If you started a SocketCAN instance yourself, first run `sudo systemctl stop mongoose-socketcan@<if>`
and remove any `vcan` interface you created. Removal does not touch files you installed by hand under
`/usr/local` or `/etc`; inspect those separately. To roll back to 0.2.1, check out commit `1bc08ce`, build
it and `pacman -U` the result. Upgrading from 0.2.1 to 0.2.2 moves the upstream tools out of the default
package; install `-devtools` if you used them.

## Release acceptance checklist

Run before tagging any development release; record the results in `TEST-RESULTS.txt`.
1. `python -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance`,
   plus `test_native` with `MONGOOSE_TEST_LIBRARY` pointing at a built library.
2. `./make-sdk-tarball.sh`, then `git diff --exit-code mongoose-python-sdk-*.tar.gz`: the tarball is
   reproducible and matches the tree. `test_packaging` checks that the tree, tarball, checksums,
   versions and manifests agree.
3. A clean build: `makepkg -C --syncdeps`. Then a **rebuild drill** without `-C`: put any bytes into
   `src/stage/usr/lib/libmongoose_j2534.so.0.1.0`, run `makepkg -f`, and confirm with `bsdtar -xOf` that
   the packaged library equals `strip --strip-unneeded` of `src/build/libmongoose_j2534.so.0.1.0` (makepkg
   strips while packaging, which is why the package member, never the build tree, is the FU-1 reference).
   `_stage` always restages, and verifies the staged library against the build.
4. Record the package digest at build time, install, check with `pacman -Ql`, run the standalone
   provenance check from the reviewed checkout (acceptance step 2), and remove.
5. Adapter acceptance: the procedure above, as a separate milestone.

## Tests

```sh
python -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance
MONGOOSE_TEST_LIBRARY=/usr/lib/libmongoose_j2534.so python -m unittest -v test_native   # installed library
```

`test_native` skips unless `MONGOOSE_TEST_LIBRARY` is set. It uses invalid handles and an unmatched serial
only, and never opens a device. `test_provenance` and `test_acceptance` use synthetic file trees and
package archives; the native `Driver` is replaced by a recorder that only notes construction and calls.
The real-`bsdtar` case skips if `/usr/bin/bsdtar` is absent. `test_packaging` runs from this repository only. The latest results are
in [TEST-RESULTS.txt](TEST-RESULTS.txt). There is no simulated adapter. The only test doubles are small
stand-ins for single native calls.

## Vendor reference and research

`vendor-reference.json` and `vendor-inventory.py` fingerprint the Windows installers without executing
them. The static analysis (32-bit `monpj432.dll` identical to the one upstream reverse-engineered,
18 exports including `PassThruFirmwareUpdate`, embedded firmware 1.1.16.0, 32-bit registry view) is in
`review/REVIEW-v0.2.1.md` section 4 and `RESEARCH.md`. Never call firmware-update functions, and never
update adapter firmware because a version differs. Keep the Windows VIDA installation as the reference.

Licensing: upstream code and documentation are LGPL-2.1-or-later. Upstream is fetched intact, and its
LICENSE is installed in each package. Overlay files are offered under the same licence. No vendor software
is included.
