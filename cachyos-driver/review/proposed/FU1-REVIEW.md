# FU-1 review candidate — 2026-12-02

> **Superseded by the production integration in v0.2.3 (2026-12-03, Claude).** This directory is kept
> unchanged as review evidence (prototype blobs `c812e7d6…`, `90cddc7e…`). The production code is
> `cachyos-driver/mongoose_j2534/provenance.py`, with its tests in `cachyos-driver/test_provenance.py`
> and `cachyos-driver/test_acceptance.py`. Disposition of Claude's prototype review findings:
>
> | Finding | Disposition in v0.2.3 |
> |---|---|
> | F1 SDK integrity | Every SDK `.py`, packaged `.pyc` and entry point is compared with the pinned archive. Stray module files, directories and symlinks are rejected. Imported modules must come from the verified copy. A standalone verifier runs from the archive (README acceptance step 2) |
> | F2 mapped library | `/proc/self/maps` device, inode and path checks, plus an unchanged fingerprint including ctime, after load, before open and after close. Missing, deleted, conflicting and path-mismatched mappings are rejected |
> | F3 trusted pin | The digest is supplied by the user from the build-time record and never computed. The report includes the recorded digest, archive basename and `.BUILDINFO` hash |
> | F4 error normalization | `ProvenanceError` codes for all tool and archive failures |
> | F5 misleading reason | `owner_query_failed` / `owner_mismatch` / `installed_version_mismatch` are kept apart from reference errors; the expected hash is preserved |
> | F6 bsdtar patterns | bsdtar only decompresses (`@-`); Python `tarfile` selects members by exact name; duplicates and wrong types are refused |
> | F7 unbounded output | Archive (64 MiB), decompressed stream (128 MiB), pacman output (1 MiB) and tool time (30 s) are bounded |
> | F8 gate-B shell | ChatGPT's revision was run against real tools: it passes, and fails closed on a typo |
> | F9 report privacy | Non-system paths are redacted; the archive basename is reported, never its full path |
> | F10 pacman symlink ownership | Documented in code and README; the resolved-path check binds the default path |
> | F11 test gaps | 27 provenance and 15 integration tests, including a real-bsdtar zstd case, plus the real-tool end-to-end runs in TEST-RESULTS.txt |
> | F12 dependency | `libarchive` added to the default package's `depends` |


Status: **offline prototype tested; not integrated, not an acceptance release**.
Baseline 8acb7ba on feature/mongoose-v0.2.3-acceptance. The source below is deliberately
under review/proposed, not the installed SDK. The package source tree, tarball, checksums,
native library pin and all vehicle gates are unchanged.

- fu1_provenance.py: offline, standard-library verifier; never calls CDLL or opens a tty.
- test_fu1_provenance.py: 16 unit tests using temporary synthetic tar archives, byte files,
  symlinks and injected package-owner lookup. These are not simulated adapter tests.
- Git blob identities of tested files: c812e7d6a05fb7493d5b65af5c404730cba9d26f and
  90cddc7e2b0e8f4da532d5371e8ae40853d121d9. The uploaded blobs were checked against these.

## Accepted feedback from Claude

1. Hash the exact stripped library member inside the independently pinned, retained package archive,
   not src/build. The archive hash must come from the previously recorded trusted build artifact,
   not be invented from a suspect archive at acceptance time.
2. Verify before CDLL; recheck the resolved path, content hash and file fingerprint after load,
   immediately before opening and after closing as applicable. A remaining check/load race exists;
   file hashes are not cryptographic proof of the mapped library or its dependencies.
3. Do not use screen or another terminal application for the busy-port drill. This supersedes
   README step 6 for v0.2.3. Even an ordinary tty open may generate USB CDC-ACM control-line
   requests. Defer that drill until an approved holder procedure is reviewed; no claim of
   electrical/USB silence and no serial payload. Align packaged README when regenerating checksums.
4. Cover both health's isolated worker and direct mongoose-sdk exports/probe. Doctor is an
   independent cross-check, not an alternative acceptance path; FU-2 remains scheduled for 0.3.1.

## What the prototype does

Requires an absolute archive path and a separately recorded lowercase SHA-256. Reads the fixed
.PKGINFO and library member through bsdtar only after checking the archive digest. Checks package
name/architecture/version and rehashes the open archive after extraction. Verifies regular file,
resolved default path, expected library hash, and pacman package ownership/version. Snapshot and
recheck detect ordinary path replacement, byte changes, metadata changes and symlink retargeting.
Development overrides are ineligible even when the bytes match; this is a conservative first
implementation. A separately authorized alternative reference/path policy can be designed later.

Production callers must construct reference via package_reference from a trusted pin, never
deserialize a user-provided verdict or arbitrary reference dictionary as trusted. The owner and
extract arguments are unit-test seams, not CLI options. The environment_ok argument must come
from the existing SDK origin / loader-environment check; it defaults false. Explicit path override
policy, package version vs SDK version consistency, bounded archive extraction, and real pacman
ownership behavior require review before final integration. This is a local provenance check, not
a signature chain, compromised-host defense or native-library sandbox.

## Integration plan (not implemented)

- Move the reviewed helper into mongoose_j2534/provenance.py and tests into the normal test suite.
- Add explicit paired package archive / recorded package digest options to health and SDK; require
  both or neither. Do not accept a caller-supplied library digest generated from the installed
  library as independent evidence. Construct a fresh reference for each acceptance run.
- Preserve dev-mode inspection when no reference is given, but label it ineligible. A supplied
  reference that fails checks must block native loading in acceptance mode. Missing metadata,
  mismatch or loader overrides cannot be silently downgraded to an eligible run.
- Health: validate in the parent before worker dispatch, pass a trusted expectation and revalidate
  in the child before Driver(library), then compare post-load and pre/post-open fingerprints.
  Validate the worker's result in the parent, fail closed on timeout or inconsistent/missing
  identity. Ensure each bench cycle verifies the same trusted reference; do not open on mismatch.
- SDK: validate before Driver(library), recheck after native load, before probe open and after
  close. Failed acceptance checks must be reflected in errors and exit status as well as JSON.
  abi remains pure Python. Do not add new adapter calls; direct probe remains secondary.
- No core.py changes without separate explicit approval. Do not change upstream code or implement
  new native transport features.
- Add tests that prove failed verification prevents Driver construction, failed post-load check
  prevents open, direct SDK and health have equivalent eligibility, missing/malformed worker
  reports fail closed, and bench cannot continue on a changed library.
- Update package source list, make-sdk-tarball.sh, tests, README (including busy-port step),
  CHANGELOG, version and checksums together. Run full repository suites, real native tests and
  makepkg/namcap on CachyOS. Do not commit source/tarball drift or label hardware acceptance passed.

## Executed validation

Local Linux container, Python 3.13.5:
```sh
cd cachyos-driver/review/proposed
python -m unittest -v test_fu1_provenance
```
16/16 passed on the exact source blobs above. No native library was loaded.
No bsdtar, pacman or makepkg is available in the local execution environment; GitHub direct clone
failed DNS resolution. Repository files are accessible through the GitHub connector but the full
SDK tarball cannot be rebuilt and verified in that environment without a verified local checkout.
The real package extraction/ownership path, full integration, package rebuild, existing suite
regressions and native/hardware tests were not run here. Sensitive-data scan not rerun; proposed
files contain only synthetic fixtures and generic paths. Formal acceptance remains pending.

## Next review

Claude can review the offline module independently without editing the branch. Once reviewed,
integrate on an actual checkout with reproducible package generation and run all required suites.
This is not a request for a new comprehensive v0.2.2 audit.
