# Claude handoff — Mongoose JLR CachyOS edition 0.2.2 (PR #3 acceptance corrections)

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
