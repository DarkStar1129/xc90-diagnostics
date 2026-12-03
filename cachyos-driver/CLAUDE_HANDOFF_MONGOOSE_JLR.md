# Claude handoff — Mongoose JLR CachyOS edition 0.2.3 (FU-1 integration; acceptance candidate)

For ChatGPT's independent review, another developer, or the owner. Verify; don't take it as fact.
**v0.2.3 is an acceptance candidate: software-verified in a container, not hardware-validated, not
stable.** The v0.2.2 handoff is kept below as history.

## Where to look (v0.2.3)

| Item | Value |
|---|---|
| Branch | `feature/mongoose-v0.2.3-acceptance` (base `2fed5aa`, ChatGPT docs) |
| Implementation commit | `fd68ec4` (code, tests, packaging, tarball, README, CHANGELOG) |
| Documentation commit | the commit after `fd68ec4` (this file, TEST-RESULTS, acceptance plan, HANDOFF); its hash is the PR head given in the chat handoff |
| Draft PR | see `docs/agents/HANDOFF.md` (opened after this commit; **not merged**) |
| Diff to review | `git diff 2fed5aa..<head> -- cachyos-driver docs/agents AGENTS.md README.md` |
| Unchanged | `core.py`, `abi.py`, the upstream pin `d146b1e`, wire protocol, CAN and adapter commands, `workbench/`, `data-collector/` |
| Owner approvals used | 2026-12-03: FU-1 production integration (F1–F3 and the lower-severity corrections), the O_PATH drill design, v0.2.3 candidate packaging, push and a draft PR. No merge, release, hardware or vehicle work |

## What changed

| Area | Change | Files |
|---|---|---|
| FU-1 core | `provenance.py`: pinned-archive reference (`build_reference`), exact archive reading via bsdtar `@-` + `tarfile`, bounded tools (`run_bounded`), `AcceptanceCheck` with stages `preload`/`postload`/`before_open`/`after_close`, `/proc/self/maps` parsing and identity (`parse_maps`, `mapping_problems`), `validate_report` for worker reports, `development_report`, standalone `main()` | `mongoose_j2534/provenance.py` |
| Health | `--package`/`--package-sha256`; the parent gates before any worker; the worker builds its own check (`acceptance_check()`), with no load on a pre-load failure and no open on a post-load or before-open failure; the after-close check is part of the verdict; the parent validates each worker report; the same reference every bench cycle; the parent re-checks the file before every cycle and passes its fingerprint to each worker, which refuses before load or open on a change; report schema 3 with `provenance` and an `acceptance` block (environment / provenance / operation / outcome / passed; `--expect-refusal busy`) | `mongoose_j2534/health.py` |
| SDK CLI | The same sequence for `exports`/`probe`; acceptance failures exit 1, with the provenance report on stderr | `mongoose_j2534/__main__.py` |
| Tests | 27 provenance tests (synthetic trees/archives, fake bsdtar for timeout/oversize/failure, real-bsdtar zstd case) and 15 integration tests (Driver replaced by a call recorder; worker and SDK gating; consistency; bench cycles; malformed worker reports; O_PATH holder); 2 new packaging tests | `test_provenance.py`, `test_acceptance.py`, `test_packaging.py` |
| Packaging | 0.2.3; `libarchive` dependency; tarball/script/checksums/`check()` include the new module and tests | `PKGBUILD`, `make-sdk-tarball.sh`, tarball |
| Docs | README build-time digest record, acceptance steps with the standalone check and acceptance mode, O_PATH drill replacing screen; CHANGELOG 0.2.3; acceptance plan gates updated; prototype review marked superseded with a disposition table | `README.md`, `CHANGELOG.md`, `review/V0.2.3-ACCEPTANCE.md`, `review/proposed/FU1-REVIEW.md` |

Design notes for review:
- `bsdtar` never selects members (its arguments are patterns). It only converts the package to a plain
  pax stream; Python `tarfile` applies exact names, rejects duplicates and checks member types.
- `Reference` objects are built only by `build_reference()`. The worker and the SDK each call
  `health.acceptance_check()`, which builds a fresh one from the archive path and digest. The parent
  compares worker reports with its own reference (`validate_report`).
- Mapping identity uses device + inode + path of every `libmongoose_j2534*` mapping and of every mapping
  of the verified inode. Together with the fingerprint (including ctime), this shows the verified file was
  mapped and not rewritten in place in between. It does not prove every mapped byte.
- The installed wrappers run `/usr/bin/python3 -I`; SDK eligibility also requires the imported module
  files to be in the verified set.

## Actual results (full record: `TEST-RESULTS.txt`)

- 149 driver tests: all pass with `MONGOOSE_TEST_LIBRARY`; without it 144 pass and 5 are **skipped**. SDK,
  native, provenance and acceptance tests (84) are clean against the ASan+UBSan library. A mutation check
  of nine safeguards is all caught.
- Upstream GCC / ASan+UBSan / Clang `-Werror`: each 16 passed and 3 **skipped** (no vcan). The ABI check
  passes with GCC and Clang.
- `makepkg -C` (Ubuntu container, pacman 6.0.2; `-d`, local git seed, `--holdver`): 0 warnings,
  `check()` passes, three packages built. Throwaway-root install and removal is clean.
- Real-tool end-to-end on an installed 0.2.3 package:
  - README step 2 is eligible, with 16 files verified;
  - `exports` (real native load and maps check) is eligible;
  - `health report` acceptance is eligible (ok=false only because there is no adapter);
  - 11 negative scenarios each produce the expected reason and gate, including "native library not
    loaded" and "adapter not opened";
  - the gate-B shell passes and fails closed on a typo.
- Repository suites are identical to main's baseline (Workbench 405 with 6 Tk-only errors; Collector 93;
  evidence 13; manifests; Py3.8 grammar).
- **Not run:** CachyOS build, namcap and install; vcan tests; Tk GUI tests; Windows; adapter (gates C–D);
  vehicle; the O_PATH holder on a real ttyACM node and its USB behaviour; Python-upgrade acceptance.

## GPT-FU1-01..04 corrections (2026-12-03, implementation `99261a2`)

- FU1-01: README step 2 is a fail-closed subshell that runs `provenance.py` from the reviewed checkout (never
  archive code), refuses a malformed digest, checks `git diff`, and prints `step2-exit`. The verifier
  compares the digest before bsdtar starts and self-checks against the archive copy. Exit codes are 0/1/2/3.
- FU1-02: `--expect-library-fingerprint` from the parent is a continuity check only. The worker still
  rebuilds its own reference and refuses before load and before open on a change, and the parent runs
  `file_unchanged()` before each bench cycle.
- FU1-03: health schema 3; `acceptance_summary()` is the single verdict for health and the SDK. Every
  cycle's provenance problems feed it, and the exit code and `ok` equal `passed`. A no-adapter report is
  `software_provenance_only`, and `--expect-refusal busy` gives `expected_refusal_confirmed`.
- FU1-04: `validate_report()` is strict and never raises.
- Evidence: `TEST-RESULTS.txt` (174 tests, 15/15 mutants caught, makepkg, real-tool E2E).

## Known limitations (also in every acceptance report)

- File and mapping identity, not attestation of every mapped byte. Dependencies (libstdc++, libgcc_s,
  libc) and the Python interpreter are not verified.
- A modified installed verifier cannot attest to itself. The standalone check run from the reviewed Git
  checkout (unmodified per `git diff`, self-compared with the archive's copy) is the independent path, but it still trusts the interpreter and the standard library.
- Trust rests on the digest recorded at build time. The code cannot tell whether a digest was recorded
  honestly and independently; gate E review must match it to the build log.
- A check-to-load race remains, narrowed by the fingerprint and mapping checks. There is no protection
  against a compromised privileged host or a modified pacman database (pacman evidence is supplementary).
- The worker's expected fingerprint is supplied by the parent and is only a continuity check, not
  provenance. These checks are not cryptographic attestation of a running process.
- The O_PATH drill tests only the health tool's holder refusal. Its USB silence is unverified, and
  upstream `flock`/`TIOCEXCL` is not exercised.

## Unresolved findings and next steps

- Open: FU-2 to FU-5 (0.3.1), MJ-12 (hardware drill), MJ-04 Python-upgrade acceptance, and a `usbmon`
  confirmation of the O_PATH holder if wanted.
- Next: ChatGPT reviews the draft PR → the owner runs gates A–D on CachyOS with the adapter (OBD
  disconnected), following `cachyos-driver/README.md` exactly → sanitized evidence → gate E sign-off.

### Native CachyOS acceptance commands (summary; the README has the full procedure)

```bash
git clone https://github.com/DarkStar1129/xc90-diagnostics.git && cd xc90-diagnostics
git switch feature/mongoose-v0.2.3-acceptance && cd cachyos-driver
sudo pacman -Syu --needed base-devel git cmake python usbutils libarchive
python -m unittest -v test_doctor test_sdk test_health test_packaging test_native test_provenance test_acceptance
makepkg --verifysource && makepkg -C --syncdeps 2>&1 | tee makepkg-0.2.3.log
pkg=$PWD/mongoose-j2534-cachyos-0.2.3-1-x86_64.pkg.tar.zst
sha256sum "$pkg" | tee -a ~/mongoose-build-digests.txt      # build-time record (the trust anchor)
sudo pacman -U "$pkg"
# Then README "Physical adapter acceptance procedure" steps 1-10, with
# acc=(--package "$pkg" --package-sha256 "$pinned") where pinned comes from that record.
```

### Sanitized hardware evidence to provide (keep raw files local; share only summaries)

- The gate-A record: Git revision, makepkg log result (pass/fail counts, skips), tool versions, the
  package digest (not secret), and `pacman -Qi` version.
- Step 2: `eligible`, reason codes, `verified_files`, library sha256.
- Steps 4–6: `acceptance.eligible`, `provenance.mode`, checkpoint list with ok flags, USB `revision`,
  driver binding, firmware string (1.1.16.0 expected; record, never update), battery mV,
  `cleanup_confirmed`, timing summary, and watch change count.
- Step 7: exit code and problem code (`busy` expected), and whether any bench cycle ran (none expected).
- Steps 8–10: probe eligibility, replug observations (node/devnum changes), and the final step-2 result.
- Never: adapter serial, VIN, home-directory paths, raw kernel logs with serials, or screenshots. Run
  `scan-sensitive` before sharing.

---

# History: v0.2.2 handoff (PR #3 acceptance corrections)

For ChatGPT's final acceptance review, another developer, or the owner. Verify; don't take it as fact.
Evidence: `review/REVIEW-v0.2.1.md` (§0 status of every finding), `TEST-RESULTS.txt`, `CHANGELOG.md`,
`review/V0.3.0-DESIGN.md`, `review/MULTI-VOLVO-ARCHITECTURE.md`.

## Where to look

| Item | Value |
|---|---|
| Pull request | https://github.com/DarkStar1129/xc90-diagnostics/pull/3 (**draft; not merged; no release**); reconciled with main `ce97551` by merge `99b57c0` |
| Branch | `claude/gifted-dirac-74nn8r` |
| Previously reviewed head | `1c54de852739b81acc79c29d41e677e5dc4a1492` (ChatGPT review) |
| Corrections (code, packaging, tests, README/CHANGELOG) | `f538467` |
| Documentation (this file, test record, design docs, HANDOFF, LINUX_NATIVE) | the commit after `f538467`; its hash is the PR head and is reported in the chat handoff |
| Diff to review | `git diff 1c54de8..<head> -- cachyos-driver docs/agents` |
| Upstream pin | `d146b1ee52cb4dbd1c53301b9a4817f7364f2050`, unchanged; no native, wire, CAN or adapter change |
| Owner approvals used | 2026-12-02: GPT-MJ-01..05 corrections including `core.py`; keep the split package and the standard site-packages layout; no strict Python upper bound; push to PR #3; no merge or release |

## Final acceptance status and reconciliation with main

- ChatGPT's final review of `eb612c6`: **CONDITIONAL GO for 0.2.2 as a development baseline.** It is not
  hardware-validated and not production-ready. GPT-MJ-01..05 were accepted through source review; the
  multi-Volvo architecture was accepted in principle.
- PR #3 had fallen 2 commits behind main (`ce97551`: Workbench 0.1.49, Collector 0.6.1). It was
  reconciled by the **normal merge commit `99b57c0`** (parents `eb612c6` and `ce97551`), with no rebase
  and no force-push. The final PR head is the docs commit after `99b57c0`, given in the chat handoff.
- Conflict resolution: the only conflict was `docs/agents/HANDOFF.md` "Recently done". Both sides'
  entries were kept, and every other main change merged unchanged. Verified with `git diff`:
  - `workbench/`, `data-collector/`, `AGENTS.md` and `README.md` at the merge are identical to main;
  - `cachyos-driver/` is identical to the accepted `eb612c6`;
  - the upstream pin is unchanged.
- Follow-up commit (documentation only):
  - version rows in `AGENTS.md` and `README.md` now say CachyOS tooling 0.2.2 (development), with the
    driver test command updated;
  - the HANDOFF expected-count table is updated to 0.1.49/0.6.1 (465 with Tk, 405 without, Collector 93);
  - FU-1 to FU-5 are recorded (`review/REVIEW-v0.2.1.md` §0.1 and `LINUX_NATIVE.md`);
  - the registry's four separate concepts are recorded (`MULTI-VOLVO-ARCHITECTURE.md` §2.1a).
- Post-merge regression equals main's baseline (see the end of `TEST-RESULTS.txt`).

## Corrections in `f538467`

| ID | Problem (reviewed head) | Correction | Files | Tests |
|---|---|---|---|---|
| GPT-MJ-01 | `ReadBatch.complete` was `status == 0`, so a `DataError` after status 0 could carry `complete=True` | `ReadBatch(frames, status, native_count, invalid, problems)`; `status` stays native. `complete` = status 0 ∧ native_count > 0 ∧ all frames validated ∧ no loss ∧ no contract problem. `data_lost` property | `mongoose_j2534/core.py` | `test_sdk`: all eight requested cases, plus a sweep (the reviewed head fails 16 cases; now 0) |
| GPT-MJ-02 | Decoding stopped at the first malformed message | Each message is validated independently. All valid frames are kept in native order; `invalid=((index, reason), …)`. Count > buffer: nothing decoded, `batch=None`. **Rationale:** each element is a fixed-size struct in an SDK-owned array; raw CAN carries no cross-message state; `DataSize` is bounds-checked before slicing | `core.py` | `test_valid_frames_after_malformed_are_kept` |
| GPT-MJ-03 | The installed parent wrappers honoured `PYTHONPATH` and similar | `#!/usr/bin/python3 -I`. `acceptance` block (health report; `mongoose-sdk exports`/`probe`) is not eligible when the SDK is not the installed copy, the parent honoured `PYTHONPATH`/`PYTHONHOME`/`PYTHONSTARTUP`/`PYTHONUSERBASE`, or `LD_PRELOAD`/`LD_LIBRARY_PATH`/`LD_AUDIT` is set. Development works through explicit `python -m` | `mongoose-sdk`, `mongoose-health`, `health.py`, `__main__.py` | `test_sdk` (planted SDK on PYTHONPATH ignored; a venv-installed SDK loads under `-I`; rebuild guidance), `test_health` (acceptance cases, child isolation) |
| GPT-MJ-04 (= MJ-11) | The worker re-selected by node only | The parent passes `identity_key` (USB path, id, bus, devnum, revision, node, rdev, driver, owner/mode, access) via `--expect-identity`. The worker refuses a missing or mismatched identity, re-checks immediately before `open`, and checks after `open` (then closes and reports `changed`). It never switches adapter. The residual check-to-`open(2)` window is documented in the README | `health.py` | `test_health`: re-enumeration (at revalidation and just before open), node reuse, second adapter on the node, ownership and access change, change after open, identity passed by bench, CLI without identity |
| GPT-MJ-05 | `_stage` reused `src/stage`, so `makepkg -f` without `-C` packaged stale files | Reproduced first (planted bytes were shipped). Now `rm -rf` and reinstall on every call, plus `cmp` of the staged library against the build output | `PKGBUILD` | `test_packaging.test_stage_is_rebuilt_from_current_build`; makepkg rebuild drill (README release checklist) |

**Public API (documented in CHANGELOG/README):** `ReadBatch` gained `native_count`, `invalid`,
`problems` and `data_lost`; `complete` is stricter. `ReadLossError` (a `J2534Error`) and
`DataError.batch` are unchanged in kind.

## Test results (actual; full record in `TEST-RESULTS.txt`)

- **Driver tooling, 105 tests:** doctor 15, SDK 37, health 42, packaging 6, native 5. All pass with
  `MONGOOSE_TEST_LIBRARY` set to the built library. Without it, 100 pass and the 5 native tests are
  **skipped**. SDK plus native (42) are clean against the ASan+UBSan library.
- **Upstream** (GCC, GCC ASan+UBSan, Clang 18 `-Werror`): each 16 passed, **3 skipped** (no `vcan`).
  The ABI check passes with GCC and Clang.
- **`makepkg -C`** (pacman 6.0.2 on Ubuntu; `-d`, local git seed, `--holdver`): all three packages
  built and `check()` passed. The rebuild drill shows no stale bytes, and the packaged library equals the
  stripped build output. A throwaway-root `pacman` install and remove is clean; the wrappers carry `-I`.
- **Repository:** Workbench 386 run, 6 Tk-only errors (baseline); Collector 88; evidence 13; Py3.8
  grammar ok. The sensitive-data scan is clean.
- **Not run:** CachyOS makepkg/namcap/install; SocketCAN CTests; Windows; adapter; vehicle; MJ-01 on a
  real overflowing bus; identity checks against real re-enumeration; Python-upgrade acceptance.

## Reproduce

```sh
git clone https://github.com/DarkStar1129/xc90-diagnostics.git && cd xc90-diagnostics
git switch claude/gifted-dirac-74nn8r && cd cachyos-driver
python -m unittest -v test_doctor test_sdk test_health test_packaging test_native
git clone https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver.git /tmp/up
git -C /tmp/up checkout d146b1ee52cb4dbd1c53301b9a4817f7364f2050
cmake -S /tmp/up -B /tmp/b -DCMAKE_BUILD_TYPE=None -DBUILD_TESTING=ON -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_HARDENING=ON
cmake --build /tmp/b && ctest --test-dir /tmp/b
MONGOOSE_TEST_LIBRARY=/tmp/b/libmongoose_j2534.so python -m unittest -v test_sdk test_native
./make-sdk-tarball.sh && git diff --exit-code mongoose-python-sdk-0.2.2.tar.gz
# On CachyOS: makepkg -C --syncdeps, then the rebuild drill in README "Release acceptance checklist".
# GPT-MJ-01 regression against the old code:
git show 1c54de8:cachyos-driver/mongoose_j2534/core.py > /tmp/old_core.py   # swap in, run test_sdk: 16 sweep failures
```

## Physical adapter acceptance (v0.2.3; OBD disconnected)

Use the README "Physical adapter acceptance procedure". New pass criteria in this revision:
- `acceptance.eligible` is true in the doctor/health/SDK outputs (installed package, no Python or loader
  overrides);
- the bench worker completes the identity checks before and after open;
- firmware is recorded (1.1.16.0 expected) and **never updated**.

## Design work (documentation only; not implemented)

- `review/MULTI-VOLVO-ARCHITECTURE.md`:
  - four layers (transport, J2534 protocol, vehicle compatibility, application);
  - no vehicle data in the driver;
  - registry schema `volvo-compat-1` with the states `locally_verified`, `upstream_verified`,
    `externally_verified`, `research_only`, `unsupported` and `unknown`;
  - effective state = the weakest of the feature state and the required capability states; a profile
    never enables a live operation;
  - example P2/P1/P3/P80/SPA-CMA entries.
- `review/V0.3.0-DESIGN.md`:
  - outcomes `equal`, `expected_difference`, `observed_discrepancy` and `not_comparable`, with candidate
    factors (OS, host, VM, USB passthrough, firmware, adapter state, driver, measurement variability) —
    never an automatic "driver defect";
  - the runner depends on `-devtools` and enforces the adapter-only allowlist itself.
- The owner-revised roadmap is in `review/REVIEW-v0.2.1.md` §7 and `docs/agents/LINUX_NATIVE.md`.

## Outstanding

- Deferred follow-ups FU-1 to FU-5 (`review/REVIEW-v0.2.1.md` §0.1):
  - 0.2.3: verify the selected library's identity, including with `--library`;
  - 0.3.1: isolate doctor's library check; keep partial data on other terminating errors (upstream
    `src/can.cpp:252`, contract to verify); stronger identity at the native boundary; bind only the used
    functions (= MJ-18).
- MJ-12 (killed-worker drill, needs hardware); MJ-04 acceptance on CachyOS.
- Upstream issues to report, not fork: the `dialout` hint on Arch; `mongoose-client` has no `tty:`
  selector.
- The adapter's firmware, bootloader and USB revision are unverified. Toolbox 3 was not supplied.

## Decisions for the owner

1. Merge PR #3 after ChatGPT verifies the reconciliation.
2. Whether to tag 0.2.2 (development) after merge.
3. When to run the v0.2.3 adapter-only acceptance.

## Safety constraints honoured

No firmware flashing or update calls, no module resets, no DTC clearing, no security access, no
immobilizer changes, no CAN transmission, no automatic recovery or reconnection, no simulated adapter, no
new native protocol work. No vendor binary was executed or committed.
