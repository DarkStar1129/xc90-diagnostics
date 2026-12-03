# Independent review: Mongoose JLR CachyOS edition v0.2.1

Reviewer: Claude (Anthropic). Date: 2026-12-02. Repository `DarkStar1129/xc90-diagnostics`, base commit
`1bc08ce`, directory `cachyos-driver/`. Everything marked **verified** was executed and observed in this
session; everything else is labelled as an assumption, a recommendation or a research question.

## 0. Status after v0.2.2 (updated 2026-12-02, after owner approval)

| Finding | Status in v0.2.2 | Evidence |
|---|---|---|
| MJ-01 frame loss on receive | **Fixed** (owner approved the `core.py` change). `ReadLossError.batch`, `ReadBatch.complete`, status/count contract validation, partial batches on `DataError` | `test_sdk` (MJ-01 cases); `test_native` against the built `.so`, plain and ASan+UBSan |
| MJ-02 worker imports | **Fixed and extended.** `python -I` plus a bootstrap: ignores cwd, `PYTHON*` and user site; `LD_*` inherited but reported by name | `test_health` (cwd, PYTHONPATH, command, loader-env cases) |
| MJ-03 tarball drift | **Fixed.** `make-sdk-tarball.sh` (reproducible), `test_packaging` | drift drill; three identical rebuilds |
| MJ-04 Python upgrade | **Mitigated, acceptance pending.** Standard site-packages layout kept; wrappers print rebuild steps; alternatives documented | wrapper test; needs a CachyOS Python upgrade to accept |
| MJ-05 transmit tools / root unit | **Fixed.** Split package: default, `-devtools`, `-socketcan`; `Restart=no` drop-in; nothing enabled | `makepkg` build of all three; pacman install/remove; systemd 255 shows the drop-in overriding Restart |
| MJ-06 doctor library path | **Fixed.** Absolute default, `--library`, realpath and sha256 | `test_doctor` |
| MJ-07, MJ-13, MJ-17 | **Fixed** | tests |
| MJ-12, MJ-18 | Open (low); MJ-12 needs hardware drill H6 (MJ-11 is fixed as GPT-MJ-04) | — |
| GPT-MJ-01 batch completeness (ChatGPT, PR #3) | **Fixed.** `complete` requires native 0, a count, validated messages, no loss and no contract problem; native status kept separately | `test_sdk` sweep: no exception batch claims completeness (the reviewed head failed 16 cases) |
| GPT-MJ-02 frames after a malformed message | **Fixed.** Independent validation; all valid frames kept; `invalid` lists native indices | `test_sdk` |
| GPT-MJ-03 parent import isolation | **Fixed.** Wrappers run `python3 -I`; `acceptance` block (installed SDK, no Python or loader overrides) | `test_sdk` (PYTHONPATH plant; venv-installed SDK loads), `test_health` |
| GPT-MJ-04 adapter identity (= MJ-11) | **Fixed.** Expected identity passed to the worker; checked before and after open; no reconnection | `test_health` (re-enumeration, node reuse, second adapter, ownership, change after open) |
| GPT-MJ-05 stale staging | **Fixed** (reproduced first: a stale library was packaged). `_stage` always restages and verifies against the build | `test_packaging`; makepkg rebuild drill |

### 0.1 Follow-up findings from ChatGPT's final review (deferred; not v0.2.2 work)

ChatGPT accepted v0.2.2 as a development baseline (**CONDITIONAL GO**, review of `eb612c6`). These are
recorded for later milestones and were deliberately **not implemented** in v0.2.2.

| ID | Finding | Milestone | Notes and evidence |
|---|---|---|---|
| FU-1 | Acceptance evidence must verify the native library actually selected against the expected build or package identity, **including when `--library` overrides the default** | 0.2.3 | Today doctor and health record path and sha256, and `acceptance` checks the SDK and loader environment, but not the library's identity. Proposal: eligible only if the library's sha256 equals the package-owned `/usr/lib/libmongoose_j2534.so.0.1.0` (checked against `pacman -Qkk` and the package file list) or a hash the owner pinned; any other `--library` makes the run not eligible. **Implemented in the 0.2.3 candidate** (`mongoose_j2534/provenance.py`): pinned makepkg archive, SDK/bytecode/entry-point integrity, `/proc/self/maps` identity, health and SDK acceptance mode; `--library` overrides are always ineligible. Independent review and CachyOS/hardware runs pending |
| FU-2 | Isolate `mongoose-doctor`'s native library check | 0.3.1 | Doctor still calls `ctypes.CDLL` in-process. Reuse the health worker (`python -I`, subprocess, deadline) |
| FU-3 | Keep valid data when upstream returns partial messages with *other* terminating errors | 0.3.1, after verifying the upstream contract | Upstream `src/can.cpp:252` throws `stopped_` (e.g. `ERR_DEVICE_NOT_CONNECTED`) **inside** the read loop, after an earlier iteration may already have copied frames, so `*count` can be > 0 with a non-loss status. The SDK currently raises without a batch. First confirm the contract (upstream tests or issue), then extend the GPT-MJ-01 batch rules |
| FU-4 | Stronger adapter identity at the native transport boundary | 0.3.1, upstream-first | The userspace check-to-`open(2)` window cannot be closed in Python. Options to propose upstream: verify identity **after** `open()` via the fd (`fstat` rdev → sysfs → VID/PID/devnum) before any command is sent, or accept an already-opened fd |
| FU-5 | Bind only the native functions the public SDK uses (= MJ-18) | 0.3.1 | Leave transmit and periodic functions unbound, and test that they are unbound |

Owner-revised roadmap: section 7. v0.3.0 design: [`V0.3.0-DESIGN.md`](V0.3.0-DESIGN.md). Multi-Volvo design:
[`MULTI-VOLVO-ARCHITECTURE.md`](MULTI-VOLVO-ARCHITECTURE.md).

Contents: 1 Executive summary · 2 Baseline · 3 Engineering audit · 4 Windows driver research ·
5 Upstream comparison · 6 Capability matrix · 7 Roadmap · 8 v0.3.0 comparison framework plan ·
9 Test results · 10 Changes made and proposed · 11 Hardware test plan (adapter only).

---

## 1. Executive summary

**Overall quality.** The v0.2.1 overlay is careful, conservative and honest about what it has not tested.
Its safety posture is good: explicit device selection, adapter-only acknowledgements, no transmit API, no
retries, subprocess isolation and bounded deadlines. The Python ABI matches the upstream header exactly.
The weaknesses are in how the pieces are wired together, not in the ABI: a data-loss path in the receive
API, a worker that can import the wrong code, and a packaging layout that can silently drift from the
tested code or break on a Python upgrade.

**Architecture.** Keeping the upstream userspace driver on the kernel `cdc_acm` tty is the right design for
CachyOS. It needs no DKMS, no kernel headers and no rebuild on kernel updates, and it is the default
upstream uses. Leaving the libusb backend off (`-DMONGOOSE_LIBUSB=OFF`) is also correct, because libusb
would have to detach `cdc_acm` from the interface. **A custom kernel driver is not needed.** The upstream
native code is of high quality. It built with zero warnings under `-Wall -Wextra -Wpedantic -Wconversion
-Wshadow` with GCC 13 and with Clang 18 using `-Werror`. Its CTest suite passes, and it ran clean under
ASan and UBSan.

**Maturity.** Experimental. Nothing in this repository has run against a physical adapter. Upstream has
hardware evidence from one adapter on a 2017 XC60, using the same firmware (1.1.16.0) and the same Windows
driver package as yours (section 4).

**Major risks, in order.**
1. **XC90 coverage gap (structural, not a bug).** Your car's high-speed modules use 29-bit ISO15765
   (ECM, TCM, BCM, SAS, DEM). Its low-speed modules use pin-switched CAN_PS on pins 3/11 at 125 kbit/s
   (CEM, DIM, CCM, UEM, REM and others). The pinned library supports **neither**. Until that changes,
   native Linux cannot replace Windows for any XC90 module read.
2. The receive API discards frames that upstream delivers together with an overflow or malformed-frame
   status (MJ-01).
3. Packaging: the SDK is installed into a Python-version-specific path (MJ-04). The package also puts
   upstream's transmit-capable tools and a root systemd unit that restarts itself on failure onto the
   system (MJ-05).

**Most important improvements.** Apply MJ-01 (proposed patch below). Then do a first `makepkg` plus an
adapter-only bench on CachyOS. Then build v0.3.0 **on top of upstream's existing Windows/Linux script
harness** instead of writing a new one. After that, make 29-bit ISO15765 the first protocol milestone,
because without it the XC90 gets nothing.

**Ready for adapter-only hardware testing?** **Yes, with conditions:** build with the v0.2.2 changes, keep
the adapter off the OBD port, run as a normal user, and follow section 11. Nothing in the SDK or the health
tool can open a CAN channel or transmit unless code explicitly calls `connect_can(...,
acknowledge_bus_risk=True)`, and no command does that.

---

## 2. Baseline (verified)

| Item | Value |
|---|---|
| Reviewed overlay | v0.2.1 at repo commit `1bc08ce` (`cachyos-driver/`) |
| Upstream pin | `d146b1ee52cb4dbd1c53301b9a4817f7364f2050` = upstream `master` **HEAD** (2026-09-20, 79 commits). Tag `v0.1.0` = `5bb1e93`, 5 commits earlier. **No newer upstream commits exist**, so there is nothing to update. |
| PKGBUILD local checksums | All four matched the files (`mongoose-doctor`, `mongoose-abi-check.c`, `test_doctor.py`, `mongoose-python-sdk-0.2.1.tar.gz`) |
| SDK tarball vs tree | Byte-identical for all 9 files |
| Vendor archives | x64 ZIP `c20b0507…b150`, x86 ZIP `3813364…d5bb` match `vendor-reference.json` |
| Toolbox archive | **Not attached in this session.** The Toolbox statements in `RESEARCH.md` could not be re-verified. |

---

## 3. Detailed engineering audit

Line numbers refer to v0.2.1 (`git show 1bc08ce:<path>`). "HW" means hardware is needed to validate.

### Confirmed defects

**MJ-01 — Medium — SDK receive drops frames on data-loss statuses.**
`mongoose_j2534/core.py:195` allows only statuses 0, 9 and 16 from `PassThruReadMsgs`.
*Evidence:* upstream `src/can.cpp:246-283` copies queued frames into the caller's buffer and sets `count`,
and only then throws `ERR_BUFFER_OVERFLOW` (18) or `ERR_INVALID_MSG` (10). `src/j2534.cpp:288` passes
`*count` by reference, and upstream `docs/VALIDATION.md:403` describes this as intended ("a stalled
consumer gets ERR_BUFFER_OVERFLOW, not a silently short batch"). The SDK raises before it reads `count`.
The frames have already been removed from the native queue, so they are lost.
*Reproduced:* the new tests in `review/proposed/0001-…patch` fail 3/3 against v0.2.1 and pass with the patch.
*Impact:* capture gaps exactly when the bus is busiest, which defeats the purpose of reporting an overflow.
*Fix (proposed, not applied, because the repo's skill requires owner approval for `core.py`):* accept 10 and
18, decode what was delivered, and raise `J2534Error` with `.batch` set. The existing "fault, then close and
reopen" policy is kept. *HW:* not needed for the fix. Observing a real overflow needs a busy bus.

**MJ-02 — Medium — health worker could run code from the current directory.** *Fixed in 0.2.2.*
`mongoose_j2534/health.py:157` started the worker with `python -m mongoose_j2534.health`, and `-m` puts the
current directory first on `sys.path`. Running `mongoose-health` from a directory that contains a
`mongoose_j2534/` package, such as this source checkout or anything else, replaces the installed worker.
*Reproduced:* a planted package made `isolated()` return `{"ok": true}` without loading any native library.
*Fix:* the worker now runs with `-P` and a `PYTHONPATH` pinned to the parent's own package root.
*Test:* `test_health.test_worker_ignores_package_in_cwd`.

**MJ-03 — Medium — packaged SDK can drift from the tested SDK.** *Fixed in 0.2.2.*
`PKGBUILD` builds the SDK from a committed tarball, while the repository tests run the tree. Nothing tied
the two together: editing a `.py` file without regenerating the tarball would pass every test and still
ship the old code. *Fix:* a new `test_packaging.py` checks that the tarball matches the tree byte for byte,
that every PKGBUILD checksum matches its file, and that the versions agree. The tarball name is now derived
from `${pkgver}`, and the tarball is built reproducibly (sorted entries, fixed mtime/owner, `gzip -n`).
A drill confirmed the test fails on a one-line drift.

### Packaging and integration concerns (not fixed: they need a CachyOS `makepkg` run or an owner decision)

**MJ-04 — Medium — SDK installed into version-specific `site-packages`.** `PKGBUILD:55` installs into
`/usr/lib/python3.X/site-packages`. After a CachyOS Python minor upgrade, `mongoose-sdk` and
`mongoose-health` fail with `ModuleNotFoundError` until the package is rebuilt; the README already admits
this. *Recommendation:* install the pure-Python SDK under `/usr/lib/mongoose-j2534-cachyos/python/` and
have the wrappers (`#!/usr/bin/python3 -P`) add that directory to `sys.path`. Alternatively, pin
`depends=('python>=3.X' 'python<3.(X+1)')` so pacman refuses the upgrade instead of breaking at run time.
*HW:* no, but it needs a CachyOS `makepkg`/`pacman -U` test.

**MJ-05 — Medium (safety posture) — the package installs upstream tools that can transmit.** `cmake
--install` (`PKGBUILD:52`) puts these on `PATH`:
- `mongoose-client`, which runs any step script, including `write`, `periodic` and `setconfig`;
- `mongoose-example-obd`, which sends an OBD request;
- `mongoose-socketcan`;
- `mongoose-socketcan@.service`, which runs as root, opens the default single adapter (NULL selector),
  passes `--transmit` when edited to, and has `Restart=on-failure` with `RestartSec=5s`, so it reopens the
  adapter automatically after a failure.

None of these is enabled by default, and the README says not to use them. Still, the last point conflicts
with this project's "no automatic recovery" rule. *Recommendation (owner decision):* until v0.4, either
install these under `/usr/lib/mongoose-j2534-cachyos/upstream-tools/` instead of `/usr/bin`, or delete the
unit in `package()`. *HW:* no.

**MJ-06 — Low — `mongoose-doctor` and the SDK can check different libraries.** `mongoose-doctor:70` loads
`libmongoose_j2534.so` through the dynamic-linker search path. The SDK and health tool use the absolute
`/usr/lib/libmongoose_j2534.so`. A leftover `/usr/local` build or an `LD_LIBRARY_PATH` can make doctor pass
on a library the SDK never loads. *Recommendation:* give doctor the same `--library` default, and have the
health report record the library's `realpath` and SHA-256. Better still, default to the SONAME path
`libmongoose_j2534.so.0` so an ABI major bump is noticed (upstream: "before 1.0 the ABI can change with the
minor version").

**MJ-07 — Low — a failed open permanently disables a `Driver`, with a misleading message.**
`core.py:111` raises "Create a fresh Driver after a failed close" even when it was an *open* that failed.
Upstream fully tears down a failed open (`j2534.cpp:178-189`; the `Session` destructor stops the
transport). Keeping the conservative policy is fine; the message is fixed in the proposed patch.

**MJ-11 — Low — the bench worker re-checks the node but not the identity.** `health.py:140` accepts any
supported adapter on the node; it does not require the one the parent selected. Existing mitigations:
upstream checks VID/PID again at open (`src/tty.cpp:177-186`), takes `flock` and `TIOCEXCL`, and the parent
compares identity after each cycle. *Recommendation:* pass the expected identity tuple to the worker.

**MJ-13 — Low — wrapper shebangs.** `#!/usr/bin/env python3` picks up an activated venv's interpreter,
which cannot see the system SDK. Use `/usr/bin/python3` in the packaged wrappers.

**MJ-17 — Low — CLI error JSON loses the J2534 status.** `__main__.py:33` prints `str(exc)` only. Add
`status` and `status_name` for `J2534Error`, as `health.py` already does.

**MJ-18 — Low — write-capable functions are bound with valid argtypes.** `abi.SIGNATURES` binds all 14
exports, including `PassThruWriteMsgs`, `StartPeriodicMsg` and `SetProgrammingVoltage`, and `Driver._lib`
can be reached from Python. That is a policy boundary, not a security boundary; the README says so. For the
Workbench Linux backend (LINUX_NATIVE M5: "no request/UDS/raw methods"), bind only the functions that are
actually called, and assert in a test that the others carry no argtypes.

### Informational findings (needed for correct comparisons)

- **MJ-08 — version strings.** Upstream `PassThruReadVersion` reads only the firmware from the adapter
  (`cGetValue 0x2b`, `j2534.cpp:467`). The "driver" and "api" strings are constants: `0.1.0-experimental`
  and `04.04` (`j2534.cpp:470-471`). The Windows DLL returns `MongoosePro JLR FW:x BL:y SN: <serial>` and
  `MongoosePro JLR J2534 Library v1.1.16.0`. Comparing API versions therefore tells you nothing. The firmware
  string must be parsed, and the **serial number must be redacted** before anything is shared.
- **MJ-09 — voltage.** Upstream rounds `READ_VBATT` to the nearest 100 mV, ties upward (`j2534.cpp:579-583`),
  copying the vendor DLL. Compare readings with a tolerance of at least ±100 mV.
- **MJ-10 — timestamps.** `Frame.timestamp_us` is a 32-bit device microsecond counter that starts at zero on
  `cOpenDevice` (upstream `NOTES.md`). It wraps after about 71.6 minutes. Document the wrap; do not treat
  it as wall-clock time.
- **MJ-12 — killed worker.** If a deadline kills the worker after `PassThruOpen`, the adapter never
  receives `cCloseDevice` (opcode 5). The kernel releases the tty, `flock` and `TIOCEXCL`, but the adapter
  firmware's state is not known. The next process starts a new sequence space; `Session` matches responses
  by source and sequence number only, not by expected response opcode (`session.cpp:77-79`), mirroring the
  vendor. A late response from the killed session could therefore, in a narrow window, be taken as the
  answer to the new session's command with the same sequence number. `tcflush` at open shrinks this window
  without closing it. Telling the user to unplug before testing again is the right mitigation and is kept.
  *HW:* hardware test H6.
- **MJ-14 (upstream).** Upstream's permission hint says "join group dialout" (`src/tty.cpp:35`). On Arch
  the group is `uucp`, and `uaccess` is better. Worth an upstream issue.
- **MJ-15.** The git source uses `SKIP`, with the commit checked again in `prepare()`, which is acceptable.
  Recent pacman versions can checksum VCS sources; run `updpkgsums` on CachyOS and adopt the value if it
  is not `SKIP`.
- **MJ-16.** `TEST-RESULTS.txt` and `README.md` say the native build and C ABI check were never run. They
  have now been run (section 9), but not on CachyOS.

### Answers to the specific review questions

| Question | Answer |
|---|---|
| ABI widths and sizes on x86-64 | **Verified** three ways: C `_Static_assert` against the pinned header (GCC 13 and Clang 18), Python `ctypes.sizeof`/`offsetof`, and calls into the real `.so`. Scalar 4, pointer 8, `PASSTHRU_MSG` 4152 (Data at 24), `SCONFIG` 8, `SCONFIG_LIST` 16 (ptr at 8), `SBYTE_ARRAY` 16 (ptr at 8). |
| Signatures, return type, calling convention | `abi.SIGNATURES` matches header lines 46-59 exactly. Return type `int32_t`, which matches `c_int32`. No `__stdcall` on Linux (header lines 4-10). |
| ctypes at run time | **Verified against the real library, and under ASan+UBSan:** `Open` (explicit tty, bad selector, 300-byte name), `ReadVersion`, `Ioctl(READ_VBATT)`, `ReadMsgs`, `SetProgrammingVoltage` and `GetLastError(NULL)` all return the documented status codes, with no sanitizer reports. |
| Pointer lifetime | Buffers (`create_string_buffer`, message arrays, `U32`) are Python locals that stay alive for the duration of each call. Upstream keeps no caller pointer after a call returns. No problem found. |
| Thread safety | The SDK serialises calls with an `RLock`. Upstream `GetLastError` is `thread_local`, and the SDK reads it on the same thread straight after the failing call, which is correct. `read_can` holds the lock for up to 2 s, so `close()` waits at most 2 s. Acceptable. |
| Can passive reporting open the adapter? | **No.** `report` and `watch` only stat device nodes, read sysfs and `/proc/*/fd`, and run `udevadm info`. They never open a tty. `report` *loads* the native library in a child process; upstream has no load-time I/O and reads no environment variables (verified by source grep). |
| Can the device change between preflight and open? | Yes; the window cannot be closed from userspace. Layered mitigations: the worker re-checks, upstream re-checks VID/PID, `flock`+`TIOCEXCL`, and the parent compares identity afterwards (see MJ-11). |
| Can killing the worker leave the adapter uncertain? | Yes; see MJ-12. Reported as `cleanup_confirmed: false`. |
| Kernel driver needed? | No. |
| Report privacy | No USB serial or VIN fields. Upstream error text has no serial. **The Windows** version string contains the serial (MJ-08), so v0.3.0 must redact it. |

---

## 4. Windows driver research report

Method: static only. `unzip` → `msiinfo`/`msiextract` (msitools 0.103) → `pefile` 2024.8.26 →
`osslsigncode verify`. **No vendor binary was executed.** Extracted files stayed in the session scratchpad
and are **not** in git.

### Hashes (SHA-256)

| File | x64 package | x86 package |
|---|---|---|
| ZIP | `c20b0507a1e224b849b68e6c91ff7932284791cc48054c2ceb72527aab8db150` | `3813364894130e00661bc668f825d211061b10407bbe09fcee4997e359bba5d3` |
| MSI | `4dc6d9f2c7f4379b8af4dcecf8a79ef3ba9d5fd190f7cd689c6cd0cac555f96f` | `0cc048d9e38da82a3f9b4a8275460daac1179989c325394a3268d6f021e25c01` |
| `monpj432.dll` | `2710726fdd174f32b5e703e310cfce047a663451edbb3e35ca0c8eeff6929413` | **identical** |
| `dtmonpro.sys` | `c3a5b6dbda2eb38cf4aa46c2c1660148f4ff0b7f51d96e1bcfe6875e29c12b4a` | `80c1bba1bc162644c5721df754aa27d049198562e707abb13771f7434590b21d` |
| `MPConfigApp.exe` | `ab4f2e6632e30ee3aa433c0816ccc8aa5460db9054c0f51612c2cbb4d7dd7c72` | identical |
| `j2534_loader.dll` | `2db6388fbc85cc0214f0773fc0d0b1fbd0d259cc25f4c91a1cf300f779a5fc18` | identical |
| `monpjaguar.inf` | `4775ff66…9a81` | `1935dfee…8ce8` (differs only in the `NTAMD64`/`NTx86` decoration) |

### Confirmed findings

1. **The DLL is the one upstream reverse-engineered.** Upstream `docs/WINDOWS-FINDINGS.md:11-12` and its
   capture metadata record `monpj432.dll` = `2710726F…6929413` and `dtmonpro.sys` = `C3A5B6DB…2B4A`, which are
   exactly the x64 files here. Upstream's protocol work therefore applies directly to your Windows stack.
   Whether your *adapter* runs firmware 1.1.16.0 still needs a hardware read (H3).
2. **MSI properties** (from the Property table, not string scraping): ProductName `J2534 MongoosePro JLR`;
   ProductVersion `01.01.16.00`; Manufacturer `Drew Technologies, Inc.`; built with WiX 3.8 on
   **2014-06-12** (the ZIP timestamps of 2023-12-20 are from repackaging). ProductCodes are
   x64 `{C253988F-…2E69}` and x86 `{0BA06BEC-…B914}`; UpgradeCodes differ by architecture.
3. **The J2534 DLL is 32-bit in both packages** (PE32 i386). The x64 MSI installs it as a 32-bit component
   (Component attribute 4, not 256) under `Program Files (x86)`. Only the KMDF kernel driver is 64-bit.
   Consequences: any Windows reference tool must be a 32-bit process (VIDA and Workbench's 32-bit Python 3.8
   already are), and on x64 Windows the registry entry is in the **32-bit view** (`WOW6432Node`).
4. **Registry** (`HKLM\SOFTWARE\PassThruSupport.04.04\Drew Technologies Inc. - MongoosePro JLR`):
   `FunctionLibrary`, `ConfigApplication` (MPConfigApp.exe), `Name`, `Vendor`, and these protocol flags:
   CAN, ISO15765, ISO14230, ISO9141, J1850PWM, CAN_PS, ISO15765_PS, ISO14230_PS, ISO9141_PS and
   UART_ECHO_BYTE_PS. **J1850VPW and SW_CAN_PS are not advertised.** CAN_PS is the protocol your CEM path
   uses.
5. **INF:** binds the whole device `USB\VID_18E1&PID_0104` (no other IDs) to the KMDF 1.9 service
   `dtmonpro`, class `VehiclePassThru` `{FB1CF0C4-B412-451f-9F04-DF7537A5003C}`, DriverVer 09/26/2012 1.1.0.0.
   Windows does **not** use the inbox CDC-ACM driver. On KVM passthrough the guest binds the whole device, so
   the host must not be holding `/dev/ttyACM*` at that moment.
6. **DLL exports (18):** the 14 standard J2534 functions plus `PassThruFirmwareUpdate`,
   `PassThruReadDetails`, `PassThruGetNextCarDAQ` and `PassThruSetIncomingMsgCallback`. **Any comparison tool
   must never resolve `PassThruFirmwareUpdate` or `PassThruSetProgrammingVoltage`**; upstream's
   `windows_reference.c` never loads the latter. `ReadDetails` and `GetNextCarDAQ` are undocumented: do not
   call them without vendor documentation or captures.
7. **Embedded firmware** (RT_RCDATA): 5005 = "MongoosePro Jaguar Firmware" 1.1.16.0, board 5, 112,780 bytes;
   5006 = "MongoosePro Jaguar Bootloader" 1.1.8.0, 19,876 bytes. This matches upstream `PROTOCOL.md:466-471`.
   It means the Windows package can reflash the adapter. Keep Toolbox/ConfigApp "update" functions away from
   the test adapter.
8. **Signatures (verified with `osslsigncode` for `monpj432.dll` and both `dtmonpro.sys`):** Authenticode
   SHA-1 by "Drew Technologies, Inc." (VeriSign Class 3 Code Signing 2010 CA), timestamped 2014-06-10 (DLL)
   and 2012-09-26 (driver). The embedded digest equals the computed digest in each case. `MPConfigApp.exe` and
   `j2534_loader.dll` contain a signature directory, but it was not verified. **The certificate chain was not
   evaluated for any file.**
9. Other components: `MPConfigApp.exe` (MFC, links `j2534_loader.dll`), `pthreadVC2.dll` 2.8.0.0, VC++ 2010
   runtime merge modules, WdfCoInstaller01009, and `MongoosePro User Manual.pdf` (not opened).

### Unresolved

- The adapter's actual firmware, bootloader, USB `bcdDevice` and serial (needs H2/H3).
- What `PassThruReadDetails` returns. It might give a Toolbox-like "device details" view, but don't call it
  blind.
- Toolbox 3 internals: the archive was not supplied here.
- The wire format of 29-bit ISO15765 filters and CAN_PS pin switching. These can only be resolved by
  capturing VIDA's own read-only traffic with USBPcap on Windows (section 7, v0.4/v0.5).

---

## 5. Upstream comparison

**What our overlay adds:** a pinned Arch package with checks; `mongoose-doctor`; a fixed-width Python SDK;
`mongoose-health` (report/bench/watch with subprocess isolation); and the vendor fingerprinting tool.

**Where we duplicate upstream:**

| Ours | Upstream equivalent | Verdict |
|---|---|---|
| `mongoose-abi-check.c` | `tests/abi.c` (CTest `c_abi`) | Keep ours; it adds `SBYTE_ARRAY` and `ExtraDataIndex` checks. Consider sending them upstream. |
| `mongoose-sdk exports` | CTest `symbols` (exactly 14 versioned exports) | Keep. It proves *Python* can bind them, which is a different claim. |
| `mongoose-doctor` USB discovery | `mongoose-diag --list` | Partial overlap. Ours adds permissions, udev and MM checks. |
| Planned v0.3.0 Windows utility | `tools/windows_reference.c` + `tools/scripts/*.txt` + `mongoose-client --script` | **Do not rewrite.** Both stacks already run the same step scripts and print the same log lines. Build v0.3.0 on this (section 8). |
| Planned v0.4.0 SocketCAN | `mongoose-socketcan` + systemd unit, tested on a car | Already there. What remains is packaging, documentation and a safety review, not development. |

**Upstream changes since the pin:** none (the pin is HEAD).
**Upstream features worth adopting:** the step-script harness and Windows capture kit (`docs/CAPTURING.md`),
the replay fixtures, and the write-confirmation semantics (`TX_DONE` counting).

**External references** (checked in this session where noted):

| Repo | Licence | Use |
|---|---|---|
| jakka351/j2534 | **No licence file** (checked) | Reference only. Direct libusb on interface 0, bulk EPs 0x81/0x02; commits an aarch64 `.so` and pcaps. Different transport. Copy no code. |
| MarvinParanoid/VolvoDiagToolkit | MIT (checked) | P1 V50 with raw 29-bit Volvo framing at 500k/125k; a VIDA logging proxy. A useful *method* reference, but P1 ≠ P2: definitions must not be reused without XC90 evidence. |
| erickramer42/havne, bisak/openport-j2534, rnd-ash/OpenVehicleDiag and others | per `RESEARCH.md` (not re-checked) | Architecture reference only. GPL-3.0 code must not be copied into this LGPL/standard-library project. |

---

## 6. Capability matrix

Columns: **U** = verified by upstream hardware testing (XC60, same firmware and driver);
**O** = verified by our own hardware testing; **I** = implemented but unverified on our hardware.

| Capability | U | O | Status for XC90 on Linux |
|---|---|---|---|
| USB enumeration `18e1:0104` via `cdc_acm` | yes | no | Implemented; unverified here |
| Open / close / firmware version / READ_VBATT | yes | no | I (SDK, health bench) |
| Raw CAN 11-bit receive, 500k | yes (hours) | no | I (SDK `read_can`) |
| Raw CAN 29-bit channel | opens; transmit accepted with no bus; **receive of real 29-bit traffic never tested** | no | Unknown |
| ISO15765 11-bit | yes | no | Not exposed by the SDK. Not useful on XC90 HS (it is 29-bit). |
| **ISO15765 29-bit** (ECM, TCM, BCM, SAS, DEM; OBD `18DB33F1`) | refused by the library (`j2534.cpp:228-231`) | — | **Unsupported**: needs a capture of the filter layout, then native work |
| **CAN_PS pins 3/11, 125k, 29-bit** (CEM, DIM, CCM, UEM, REM…; `0x000FFFFE` framing) | not implemented | — | **Unsupported**: needs a capture of the pin-switch wire commands |
| J1850, K-line (ISO9141/14230) | not implemented | — | Unsupported; the XC90 does not need them for these modules |
| Listen-only / no-ACK mode | not available; upstream "listen-only" means only that transmit is refused | — | **Unknown.** Opening a CAN channel may ACK frames and send error frames. |
| Periodic messages, filters, IOCTL config | yes (CAN) | no | Not exposed (by design) |
| SocketCAN bridge | yes (XC60) | no | Packaged and disabled; out of scope until v0.4 |
| Programming voltage, firmware update | not implemented / never called | — | Unsupported by policy |

**Before expanding to any XC90 module**, establish all of the following:
(1) per-module bus, bitrate, ID width and addressing, from **your** VIDA logs (the repo already has
HS/LS maps in `workbench/xc90/manufacturer_service.py:16-19`);
(2) whether the adapter ACKs while the channel is open;
(3) the 29-bit ISO15765 and CAN_PS wire formats, from USBPcap captures of VIDA on the same adapter;
(4) one fixed, read-only request per module, compared byte for byte with VIDA's exchange;
(5) battery support and stop conditions (the repo notes 11.4–11.9 V readings: fix that first).
**Never reuse P1 or XC60 definitions without XC90 evidence.**

---

## 7. Roadmap (owner-revised again 2026-12-02; v0.3.0 onwards provisional; none implemented)

| Version | Milestone | Gate / acceptance | HW |
|---|---|---|---|
| 0.2.2 | Final reliability and safety corrections (this release, including the PR #3 corrections) | Section 0; `TEST-RESULTS.txt`; README release checklist | no |
| 0.2.3 | Native CachyOS and physical adapter acceptance | README procedure: makepkg log; `acceptance.eligible` true; firmware recorded, **never updated** | adapter only |
| 0.3.0 | Windows/Linux comparison framework | `V0.3.0-DESIGN.md` §9; discrepancies reviewed, not auto-attributed | adapter only |
| 0.3.1 | Reliability and process isolation | Unplug, killed worker (MJ-12), reopen and KVM hand-over drills; still no automatic recovery | adapter only |
| 0.4.0 | General-purpose 29-bit ISO15765 research | USBPcap of VIDA's own read-only HS traffic (separate approval); filter and addressing layout decoded; not vehicle-specific | Windows side, vehicle connected (approved) |
| 0.4.1 | Native 29-bit ISO15765 implementation | Upstream-first; replay fixtures; byte-for-byte equal to the captures | adapter |
| 0.4.2 | XC90 P2 high-speed diagnostic validation | One read-only request per module vs VIDA; registry entries become `locally_verified` | vehicle (approved) |
| 0.4.3 | Multi-platform Volvo compatibility registry | `MULTI-VOLVO-ARCHITECTURE.md` §2; validator; no profile enables live operations | no |
| 0.5.0 | Secondary CAN research | Captures of CAN_PS (pins 3/11) channel setup | Windows side (approved) |
| 0.5.1 | General J2534 pin-switching implementation | Upstream-first; generic, not XC90-specific | adapter |
| 0.6.0 | XC90 P2 low-speed diagnostic validation | As 0.4.2, for low-speed modules | vehicle (approved) |
| 0.6.1 | Additional Volvo platform research profiles | P1, P3, P80, SPA/CMA entries, all `research_only` / `upstream_verified` / `externally_verified` until tested locally | no |
| 0.7.0 / 0.8.0 | Native Data Collector / Workbench integration | LINUX_NATIVE M5 first (status-only), then read-only per verified feature | — |
| 0.9.0 / 0.9.1 | Graphical adapter and compatibility centre; external validation and reporting | Reports contain no VIN or serials; externally reported results stay `externally_verified` | — |
| 1.0.0 | Stable release for **explicitly validated** capabilities only | Every claim backed by `locally_verified` or `upstream_verified` evidence | yes |

## 8. v0.3.0 Windows/Linux comparison framework — implementation plan

> Superseded in detail by [`V0.3.0-DESIGN.md`](V0.3.0-DESIGN.md), which adds the gaps found when reading
> upstream's runner: no tty selector in `mongoose-client`, and a serial in the PnP metadata.

**Principle:** compare the *same step script* run by both stacks. Upstream already provides this: the
Windows side is `mongoose-reference.exe <monpj432.dll> --script F` (Win32; cross-compiled cleanly here with
`i686-w64-mingw32-gcc -Werror`), and the Linux side is `mongoose-client --script F`. Both print identical
log lines apart from `utc_100ns=`. v0.3.0 adds an allowlist, a normaliser, a schema, a diff and redaction.
It does not add a new driver client.

**Proposed files:**
- `cachyos-driver/compare/allowlist.json`: the SHA-256 of each permitted upstream script. Adapter-only:
  `b1-open-close`, `b1-open-close-x3`, `b2-version`, `b3a-close-twice-expectfail`,
  `b3b-invalid-device-expectfail`, `b3d-open-twice`, `f1-vbatt`. The runner refuses any script whose hash is
  not listed, or that contains `connect`, `write`, `periodic`, `setconfig`, `filter` or `ioctl`.
- `cachyos-driver/mongoose_j2534/compare.py`: parse a script log into a report; `diff(a, b)`; redact.
  Standard library only. Also Python 3.8-compatible, so the Windows Collector can reuse the parser.
- `cachyos-driver/compare/schema/adapter-run-1.json`: JSON Schema.
- `mongoose-compare run --script b2-version --node /dev/ttyACM0 --adapter-only` (Linux) and
  `mongoose-compare diff linux.json windows.json`. On Windows, a PowerShell wrapper around upstream
  `capture.ps1` plus `windows_metadata.ps1` (hashes, OS, VM or not).
- Tests: synthetic logs in both formats; serial redaction; refusal of non-allowlisted scripts; diff
  classification.

**Report schema (summary):** `schema`, `stack` (`windows-vendor` | `linux-native`), `host`
(OS, kernel or build, `virtualized`, hypervisor, USB controller), `driver` (DLL/so hash and version strings,
redacted), `adapter` (firmware, bootloader, `usb_revision`, `serial_sha256` with a per-report salt, never the
raw serial), `script` (name, sha256), `steps[]` (`op`, `status`, `status_name`, `values`, `elapsed_ms`),
and `conditions` (`obd_connected: false`, `ignition`, `notes`).

**Comparison classes and the factor they point to:**

| Field | Expected difference | Attribution |
|---|---|---|
| firmware / bootloader | equal | a mismatch means **firmware** (or a different adapter) |
| driver / api strings | always differ (MJ-08) | **implementation**; informational only |
| status codes per step | equal | a mismatch means **native implementation** (or vendor quirk); a real finding |
| vbatt | within ±100 mV; 0 is normal off-vehicle | **firmware/hardware** |
| timings | Linux native, Windows bare metal and Windows KVM each get their own baseline | **OS/VM passthrough**. Never compare timings across hosts without the same host baseline. |
| open twice / close twice error codes | equal | **implementation** |

Separate the factors by changing one at a time: (a) Windows bare metal vs Windows KVM with the same adapter
gives the **VM effect**; (b) Windows KVM vs Linux native on the same host gives the **driver effect**;
(c) a firmware difference shows up in field 1.

**Possible now (no hardware):** allowlist, parser, schema, diff, redaction, cross-compiling the Win32
harness, and tests on synthetic logs. **Needs hardware:** every real report, and the VM-vs-bare-metal timing
baselines.

**Acceptance criteria:**
- `b1`, `b2`, `b3*` and `f1` produce schema-valid reports on both stacks;
- `diff` reports no status-code mismatches, or each one is explained in `docs`;
- no raw serial appears in any committed or exported file (checked with `scan-sensitive`);
- the runner refuses a modified or non-allowlisted script (tested);
- the adapter is never connected to OBD during these runs (recorded acknowledgement).

---

## 9. Test results (this session)

Environment: Ubuntu 24.04 container (not CachyOS), x86_64, Python 3.13.18, GCC 13.3.0, Clang 18.1.3,
CMake 3.28.3. No Tk, no `vcan` kernel support, no adapter.

| Command | Result |
|---|---|
| `python3 -m unittest test_doctor test_sdk test_health` (v0.2.1) | **56 OK** (reproduced) |
| same + `test_packaging` (v0.2.2) | **60 OK** |
| Extracted v0.2.2 tarball: `python -m unittest test_sdk test_health` (as in `check()`) | OK |
| Proposed patch 0001: `test_sdk` | 22 OK. The same tests against v0.2.1: 3 errors (the defect) |
| Upstream `cmake … -DMONGOOSE_LIBUSB=OFF -DMONGOOSE_HARDENING=ON -DBUILD_TESTING=ON` (PKGBUILD flags) + `ctest` | **0 warnings**; 16 passed, 3 skipped (`socketcan_bridge`, `volvo_guide`, `socketcan_load`: no `vcan`) |
| GCC `-DMONGOOSE_SANITIZERS=ON` (ASan+UBSan) + `ctest` | 16 passed, 3 skipped, no sanitizer reports |
| Clang 18 `-Werror` RelWithDebInfo + `ctest` | 16 passed, 3 skipped. (A Clang *sanitizer* build failed to link: this container lacks `libclang_rt.asan`. That is an environment limit, not a defect.) |
| `cc`/`clang -std=c11 -Wall -Wextra -Werror` `mongoose-abi-check.c` | builds and runs (both compilers) |
| `python -m mongoose_j2534 --library build/libmongoose_j2534.so exports` | 14 exports bound; ABI as expected |
| SDK → real `.so` error paths (section 3), normal and under ASan+UBSan | all expected statuses; no reports |
| `i686-w64-mingw32-gcc -Werror tools/windows_reference.c` | PE32 i386 builds |
| `bash -n PKGBUILD` | OK |
| Repo suites: Workbench / Collector / evidence / Py3.8 grammar | 386 run with 6 Tk-only errors (matches HANDOFF baseline) / 88 OK / 13 OK / ok |

**Not run:** `makepkg`, `namcap`, pacman install/remove (no Arch environment); SocketCAN CTests (no
`vcan`); anything that needs the adapter or a vehicle.

---

## 10. Changes made

The original review commits (`f42d53c`, `1407b36`, `35e01b1`) carried MJ-02 and MJ-03, with MJ-01 as a
proposed patch. After owner approval, the v0.2.2 implementation commit applies MJ-01 and adds MJ-05,
MJ-06, MJ-07, MJ-13, MJ-17 and the MJ-04 mitigation. The applied patch is kept in `review/proposed/` as
the record of what was approved. The file list and test record are in `CLAUDE_HANDOFF_MONGOOSE_JLR.md`.

## 11. Adapter-only hardware test plan (v0.2.3; OBD side disconnected)

> The exact CachyOS commands are in `README.md`, "Physical adapter acceptance procedure".

Do these in order and stop at the first unexpected result. Keep the JSON locally and redact serials.

| # | Step | Expect |
|---|---|---|
| H1 | Build: `makepkg --syncdeps` (do not use `--nocheck`); keep the full log | CTest/ABI/SDK checks pass |
| H2 | Plug in USB only; `lsusb -d 18e1:`; `mongoose-health report` | One `18e1:0104`; `cdc_acm`; MM ignore = 1; access OK; record `bcdDevice` |
| H3 | `mongoose-health bench --node <tty> --adapter-only` | open, version and vbatt succeed. Firmware is 1.1.16.0 (anything else: stop and record it). Voltage may be 0. |
| H4 | `--cycles 3`, then `watch --seconds 60` | Repeatable timings; no re-enumeration |
| H5 | Failure drill: start the bench while `screen <tty>` holds the port | Refused as `busy` |
| H6 | Unplug and replug, wait 10 s, run H3 again. Separately, *only if you choose to*, run with `--deadline 5`, unplug during it, and record how the next open behaves | Documents MJ-12; no automatic recovery |
| H7 | Close everything on the host, then pass the device to the Windows 11 KVM guest; run upstream `b2-version` there | Same firmware; record the VM timing baseline |

Never connect the OBD side during H1–H7. Never run `mongoose-client`, `mongoose-socketcan` or the
example during this phase.
