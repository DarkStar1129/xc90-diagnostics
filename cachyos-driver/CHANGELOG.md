# Changelog — Mongoose JLR CachyOS edition

Development releases. None is a stable or hardware-validated release. The upstream native driver stays
pinned at `dgcarr/Mongoose-USB-2-OBDII-Linux-Driver` `d146b1ee52cb4dbd1c53301b9a4817f7364f2050`.

## 0.2.2 — Reliability, packaging and safety corrections (2026-12-02)

Corrections from the independent review (`review/REVIEW-v0.2.1.md`, finding IDs MJ-nn). No new vehicle
protocol, no change to the upstream pin, native code, wire protocol, adapter commands or CAN behaviour.

### PR #3 acceptance corrections (ChatGPT review GPT-MJ-01 to GPT-MJ-05, on head `1c54de8`)
- **GPT-MJ-01, batch completeness.** `ReadBatch` keeps the native `status` unchanged and adds
  `native_count`, `invalid` and `problems`, plus the property `data_lost`.
  - `complete` now requires: native status 0; at least one message; every message validated; no loss;
    no status/count contract problem.
  - Previously a `DataError` raised after status 0 could carry a batch with `complete=True`. A sweep over
    statuses, counts, timeouts and malformed positions confirms no exception batch claims completeness;
    the old code failed 16 cases.
- **GPT-MJ-02, independent validation.** Messages are now validated independently. Every valid message is
  kept, including those **after** a malformed one, and rejected ones are listed as `(native index, reason)`
  in `batch.invalid`. This is safe because each message is a fixed-size element of an SDK-owned array and
  raw CAN has no state between messages. Nothing is decoded when the reported count exceeds the buffer.
- **GPT-MJ-03, parent isolation.** The installed `mongoose-sdk` and `mongoose-health` run as
  `#!/usr/bin/python3 -I`. A new `acceptance` block (health report; `mongoose-sdk exports`/`probe`)
  marks a run not eligible when the SDK is not the installed copy, the parent honoured `PYTHONPATH`-style
  overrides, or `LD_*` loader overrides are set. Repository development still works explicitly through
  `python -m`.
- **GPT-MJ-04 / MJ-11, adapter identity.** The parent passes the selected adapter's identity to the worker
  (`--expect-identity`). The identity covers USB path, bus and device number, revision, node, rdev,
  driver, owner/mode and access. The worker refuses a mismatch, checks again immediately before open, and
  checks after open (closing and reporting `changed`). It never switches to another adapter. The remaining
  check-to-`open(2)` window is documented in the README.
- **GPT-MJ-05, stale staging.** `_stage` reused `src/stage`, and a `makepkg -f` without `-C` packaged a
  planted stale library (reproduced). It now always discards and reinstalls the staging root and verifies
  that the staged library equals the build output. Covered by a static test and a rebuild drill; the
  release checklist is in the README.

### SDK (`mongoose_j2534`)
- **MJ-01, frame loss on receive.** `Driver.read_can()` used to discard frames that the native library
  delivers together with `ERR_BUFFER_OVERFLOW` (18) or `ERR_INVALID_MSG` (10).
  **Public API change:** it now raises the new `ReadLossError`, a subclass of `J2534Error`, whose `.batch`
  holds the delivered frames. `ReadBatch` gained the fields `native_count`, `invalid` and `problems`, and
  the properties `complete` and `data_lost`. Code that builds a `ReadBatch` itself and relies on
  `complete` must pass `native_count`. Existing `except J2534Error` handlers still catch it. As before, the driver
  is marked faulted (close and reopen).
- `ReadBatch.complete` (new): `True` only for status 0. A timeout-partial (9) or empty (16) read is never
  complete.
- ReadMsgs results are validated against upstream's contract before use. The reported count may never
  exceed the buffer: nothing is decoded, and `DataError.batch` is `None`. Status and count must agree:
  0 needs at least one frame, and exactly the requested number when a timeout was given; 9 needs a
  timeout and 0 < n < requested; 16 needs n = 0. A violation raises `DataError`, with the frames that
  passed validation in `.batch`. A malformed frame keeps the valid frames before it.
- `DataError` takes an optional `batch` argument; `J2534Error.batch` defaults to `None`.
- A failed open now says "Previous open or close failed; create a fresh Driver" (MJ-07).
- `mongoose-sdk` CLI error JSON adds `operation`, `status`, `status_name` and `detail` for J2534 errors
  (MJ-17).

### Health and preflight
- **MJ-02, worker isolation.** The worker runs as `python -I -c <bootstrap> <sdk-root>`. It no longer
  searches the current directory, `PYTHONPATH`, `PYTHONHOME`, `PYTHONSTARTUP` or the user site
  directory, so it always runs the parent's own SDK copy. `LD_PRELOAD`, `LD_LIBRARY_PATH` and `LD_AUDIT`
  are still inherited, because sanitizers and debuggers rely on them. The report lists which of them are
  set (names only) in `loader_environment`.
- The report records the native library's real path and SHA-256.
- **MJ-06.** `mongoose-doctor` checks the same absolute library as the SDK (`/usr/lib/libmongoose_j2534.so`,
  or `--library`) and reports its real path and SHA-256. Relative paths are refused.
- **MJ-13.** Entry points use `#!/usr/bin/python3`. If the SDK is not importable, for example after a
  Python minor upgrade, they print rebuild instructions instead of a traceback.

### Packaging
- **MJ-05, split package.** `mongoose-j2534-cachyos` (default) no longer installs transmit-capable upstream
  tools or the SocketCAN service:
  - `mongoose-j2534-cachyos-devtools`: `mongoose-diag` (has `--transmit-probe`), `mongoose-client`
    (runs step scripts with writes) and `mongoose-example-obd`.
  - `mongoose-j2534-cachyos-socketcan`: `mongoose-socketcan` and `mongoose-socketcan@.service`, plus a
    drop-in setting `Restart=no`. It is never enabled or started.
  - Each file is assigned by explicit manifest. The build fails if upstream installs an unassigned file.
- **MJ-03.** The SDK tarball is reproducible (sorted, fixed mtime/owner, `gzip -n`) and named from
  `pkgver`. `test_packaging.py` checks it against the tree, verifies every PKGBUILD checksum and version
  string, and checks the package manifests.
- `check()` also runs `test_native.py` against the library just built (invalid handles only; no device
  opened). The SDK is byte-compiled at package time.
- **MJ-04 (open).** The SDK is still installed into the version-specific `site-packages`, as is standard
  for Arch Python packages. It must be rebuilt after a Python minor upgrade. Acceptance on CachyOS is
  pending; see README "Python upgrades".

## 0.2.1 — Expanded adapter health diagnostics

- New `mongoose-health` utility with three modes:
  - `report`: USB, permissions, udev, package, ABI and isolated library checks. Never opens the adapter.
  - `bench`: explicit tty plus adapter-only acknowledgement. Open, version, voltage and close in a separate
    process, with timings. At most 5 cycles and 120 s per worker. Stops at the first failure. Refuses root
    and busy ports.
  - `watch`: bounded USB metadata polling. Never opens the adapter or loads the library.
- JSON reports with guidance. No serial or VIN fields, but review reports before sharing.

## 0.2.0 — Native Python J2534 SDK

- `mongoose_j2534` (Python 3.11+, ctypes, fixed 32-bit scalars, native pointers) for the pinned library.
- All 14 exports bound. Public API: open, close, version, battery voltage and experimental raw CAN
  receive only. No transmit, ISO-TP, security, programming, reset, DTC clearing or arbitrary IOCTL.
- `mongoose-sdk abi | exports | probe`.

## 0.1.1 — Enhanced preflight and vendor research

- All 14 export names checked; other `18e1` devices reported as unsupported; USB revision and speed
  reported; multiple adapters refused; C11 ABI assertions compiled against the pinned header;
  `vendor-inventory.py`.

## 0.1.0 — Initial CachyOS packaging

- PKGBUILD pinned to the upstream commit, udev rule with uaccess and ModemManager exclusion,
  `mongoose-doctor`, install and rollback documentation.
