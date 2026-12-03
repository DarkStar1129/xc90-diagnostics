# Changelog — Mongoose JLR CachyOS edition

Development releases. None is a stable or hardware-validated release. The upstream native driver stays
pinned at `dgcarr/Mongoose-USB-2-OBDII-Linux-Driver` `d146b1ee52cb4dbd1c53301b9a4817f7364f2050`.

## 0.2.3 — Native CachyOS and adapter acceptance candidate (2026-12-03)

An acceptance **candidate**: not hardware-validated and not a stable release. It adds automated FU-1
provenance verification and the adapter-only acceptance procedure. No change to the upstream pin, native
code, `core.py`, wire protocol, CAN behaviour or adapter commands.

### FU-1 provenance (`mongoose_j2534/provenance.py`, new)
Production integration of the reviewed prototype (`review/proposed/`, kept as review evidence), with
Claude's review findings F1–F12 implemented.
- **Trusted reference (F3).** The retained makepkg archive (stripped library) is the reference. It is
  accepted only when its SHA-256 equals the digest recorded at build time, which is supplied by the user
  and never computed during acceptance. The archive's name, architecture and version are checked, and so
  is SDK-version consistency. The `-devtools` and `-socketcan` archives are refused. The report carries
  the recorded digest, the archive basename and the `.BUILDINFO` hash.
- **Exact archive reading.** bsdtar only decompresses (to a plain pax stream, `@-`); Python's `tarfile`
  selects members by exact name. Duplicate entries, unsafe names and unexpected member types (symlink,
  FIFO or hard link where a file is expected) are refused. Output size (128 MiB), archive size (64 MiB)
  and tool time (30 s) are bounded, and tool errors are normalized to `ProvenanceError` codes
  (`tool_missing`, `tool_failed`, `tool_timeout`, `output_too_large`, …).
- **Installed SDK integrity (F1).** Every SDK `.py`, packaged `.pyc` and entry point (`mongoose-sdk`,
  `mongoose-health`, `mongoose-doctor`) is compared byte for byte with the archive. Stray module files
  (`.py`, `.pyc`, extension modules, `.pth`), directories and symlinks in the SDK directory fail the
  check. The modules actually imported must come from the verified copy. pacman ownership and the
  installed version are checked as supplementary evidence. A failed ownership query keeps the expected
  hashes in the report and has its own reason code.
- **Mapped library (F2).** After load, before open and after close: `/proc/self/maps` must show the
  verified device, inode and path. Missing, deleted, conflicting or path-mismatched `libmongoose_j2534`
  mappings fail; paths with spaces and multi-digit hex device numbers are parsed. The file fingerprint
  (device, inode, size, mtime, ctime) must be unchanged.
- **Standalone check.** `python3 -I provenance.py --package … --package-sha256 …` needs only the standard
  library. It is run from the reviewed Git checkout, never from code taken out of the archive under test
  (GPT-FU1-01).
- **Reports.** Every report lists its limitations (file identity rather than every byte; dependencies and
  interpreter unverified; a narrowed race; no self-attestation; no defence against a compromised
  privileged host). Non-system paths are redacted.

### Acceptance mode in health and the SDK
- `--package` and `--package-sha256` (global options, always together) on `mongoose-health report|bench`
  and `mongoose-sdk exports|probe`.
- The sequence is: environment → pinned package → installed SDK and library → load → mapping →
  before-open → approved adapter-management calls only → after-close → report.
  - A failed pre-load check means no native load.
  - A failed post-load or before-open check means no adapter open.
  - A failed after-close check fails the run.
- The health parent gates before dispatching any worker. Each worker rebuilds its own reference. The
  parent validates every worker report against its own reference and fails closed on malformed or
  inconsistent reports. Every bench cycle uses the same reference, and a library that changes between
  cycles fails.
- **Public behaviour changes:**
  - the health report schema is now 3 (see FU1-03), with new `provenance` and `acceptance` blocks;
  - `mongoose-sdk exports|probe` output gains a `provenance` block;
  - acceptance-mode failures exit 1.
  - Development runs without the options behave as before and are labelled ineligible.

### Independent acceptance review corrections (GPT-FU1-01 … 04)
- **Standalone verification fails closed (FU1-01).**
  - The README step 2 is a `set -euo pipefail` subshell. It refuses a missing or malformed recorded
    digest before anything runs. It runs `provenance.py` from the reviewed checkout, after checking with
    `git diff` that the file is unmodified, and it prints `step2-exit=N`.
  - The recorded digest is checked before bsdtar is started. The verifier compares its own bytes with
    the archive's `provenance.py` (reason `verifier_source_mismatch`).
  - Exit codes: 0 verified, 1 failed, 2 usage, 3 internal error (as redacted JSON).
  - An executable test runs the README block with a booby-trapped archive. Across a mismatched, invalid,
    missing, uppercase or swapped digest, the archive's code never executes and the printed status is
    nonzero.
- **Library continuity before each bench cycle (FU1-02).**
  - The health parent passes its verified fingerprint to each worker as
    `--expect-library-fingerprint`; a malformed value exits 2. The worker still rebuilds its own reference
    from the pinned archive, and it refuses before the native load and before the open if its fingerprint
    differs (`library_fingerprint_changed`). The fingerprint is a continuity check, not provenance.
  - The parent re-checks the file before every cycle (`between_cycles`), and post-load and after-close
    checks remain. A change stops the bench without further adapter operations.
- **Authoritative acceptance result (FU1-03).**
  - The health report schema is now 3. Its `acceptance` block (also in `mongoose-sdk` output) has
    separate `environment`, `provenance` and `operation` parts, plus `outcome` and `passed`.
  - Provenance reasons include every bench cycle's worker. In acceptance mode, `ok` and the exit code
    equal `acceptance.passed`.
  - Outcomes:
    - `adapter_bench_accepted`;
    - `software_provenance_and_preflight_accepted` (report without an adapter: no adapter acceptance
      implied);
    - `expected_refusal_confirmed` (`bench --expect-refusal busy`, which starts no worker);
    - `software_provenance_only`, `rejected` and `development_only` (development runs never claim
      eligibility).
- **Strict parent-side report validation (FU1-04).** `validate_report` checks:
  - required fields, types and mode, and the recorded digest;
  - the package summary, the expected and observed hashes and the resolved path;
  - the complete fingerprint, compared with the parent's;
  - checkpoints: unique, in canonical order, every required stage present, boolean results;
  - consistency between `eligible`, the reasons and the checkpoints.

  Malformed input of any type yields a problem list and never an uncontrolled exception.

### Busy-port drill
The README step that used `screen` is replaced by an `O_PATH` holder. It is intended to avoid the tty
driver's normal open, so no CDC-ACM control-line request is expected, though that is unverified on the
adapter. It tests the health tool's visible-holder refusal only, not upstream's `flock`/`TIOCEXCL`.

### Packaging
- Version 0.2.3. The default package depends on `libarchive` (bsdtar).
- The SDK tarball gains `provenance.py`, `test_provenance.py` and `test_acceptance.py`; `check()` runs
  them.
- The README documents recording the package digest at build time.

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
