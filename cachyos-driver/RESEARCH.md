# Driver research and evidence gates — 0.2.0

## Sources and scope
- https://github.com/dgcarr/Mongoose-USB-2-OBDII-Linux-Driver — primary transport, fixed-width ABI, upstream LGPL-2.1-or-later; keep pinned commit unchanged.
- https://github.com/jakka351/j2534 — independent Mongoose USB captures and early handshake research; no license identified from metadata, reference only, no copied code.
- https://github.com/MarvinParanoid/VolvoDiagToolkit — MIT; Volvo P1 VIDA trace and database correlation; application-layer reference, not P2 validation.
- https://github.com/erickramer42/havne — MIT; isolation, replay, test design; Linux SocketCAN reference.
- https://github.com/bisak/openport-j2534 — GPL-3.0; Tactrix comparison methodology only. Its native unsigned-long ABI is different from ours.
- https://github.com/rnd-ash/OpenVehicleDiag — GPL-3.0; transport abstraction reference.
- https://github.com/Xplatforms/J2534_OIP_Wrapper — GPL-3.0; emulation/testing concepts only.
- https://github.com/SenseiIssei/Caruspex — MIT; multi-transport diagnostic application reference.
- https://github.com/jeremyhahn/ecutools — GPL-3.0; general diagnostic architecture reference.
- https://github.com/bad-antics/blackflag-ecu — MIT; general diagnostic application reference.
- https://github.com/iDoka/awesome-canbus — CC0; resource index.
- https://github.com/jgamblin/CarHackingTools — MIT; resource/tooling reference.

Only the first six supplemental repositories' README files were examined; other supplemental repositories were classified from metadata. No third-party code beyond the existing pinned upstream is incorporated. No proprietary binaries, firmware or decompiled vendor code distributed.

## Evidence gates
1. Build and verify package. Confirm actual USB VID/PID, USB revision, CDC-ACM binding, local permissions, 14 exported names. A USB revision is not necessarily a firmware version.
2. Adapter-only identity, open/close, version and battery reading where possible without a vehicle. Compare against known-good Windows J2534 reports. Keep logs local; redact serials before sharing. No arbitrary raw command replay or firmware operations.
3. Add offline ABI tests and explicit device selection, then consider separate driver process isolation. No simulated adapter is planned. Compare error codes and lifecycle behavior with Windows using equivalent benign operations. No unsupported protocol claims from symbols alone.
4. Review existing known-good VIDA diagnostics and determine actual P2 bus and addressing. Confirm adapter electrical behavior in an appropriate bench environment before CAN attachment. Raw 29-bit CAN and 29-bit ISO-TP are separate features. A bridge refusing outgoing frames is not proof of electrical listen-only operation. No blind bitrate sweeps.
5. Controlled read-only vehicle validation, stationary with stable battery support. Stop on anomalous voltage, warnings, timeouts, new DTCs, bus errors or disconnection. Compare against known-good VIDA. No security access, programming, actuator commands, clearing codes, firmware or configuration changes.
6. Native Workbench and Collector backend only after evidence supports individual functions. Secondary bus pin switching remains unimplemented; research must establish hardware support before code changes. Maintain Windows fallback.

## Actual local validation
13 overlay unittest cases pass; shell syntax checked. Vendor inventory executed on both supplied ZIP files. Full upstream build and C ABI check against actual header pending on CachyOS. No hardware tests. No GitHub changes.

## Toolbox 3 installer (additional local evidence)

- Archive: `J2534Toolbox3Installer-1.msi_.zip`; MSI member `J2534Toolbox3Installer 1.msi`, 29,491,200 bytes, ZIP member timestamp 2024-09-13 13:24:38 (not an authenticated release date).
- Archive SHA-256: `8701e0c5223c15adf7776c65b0f1de601dba9ed62faae2293b966b4fae781d1b`. MSI SHA-256: `7665360ac9ba16507d490e9a68600e6f4346aa9185896d2ebae18e7e5a0e5f94`.
- Static MSI compound-file signature and embedded strings identify `J2534Toolbox 3 Installer`, product version `3.5.30.0`, manufacturer `J2534 LLC`, and a .NET Framework 4.0 prerequisite. The file table strings reference `DrewTech.Driver.J2534.dll` (adjacent version marker 1.2.0.0), `DrewTech.Driver.OBD2.dll` (1.3.2.0), `DrewTech.Toolbox.Components.DeviceCheck.dll`, `DrewTech.Toolbox.Components.Diagnostics.dll`, `J2534 Toolbox User Guide.chm` and Windows `libusb0.dll` / `libusb0.sys`.
- These are static string observations, not an extracted MSI table, executed device test or verified digital signature. No proprietary code or installer is distributed. No new wire-protocol evidence or native Linux ABI follows from these filenames. The Toolbox can be used on the existing Windows machine to compare benign firmware/API/voltage information if supported by the installed utility, with OBD disconnected; avoid updates, programming and remote support features.
- 0.2.0: 32 Python tests passed (19 SDK, 13 prior preflight); no simulated adapter included. Real native library compilation and adapter calls remain untested.

## 0.2.1 health diagnostics

The Toolbox component inventory motivated adapter health checks but is not evidence of its runtime behavior or additional native commands. This release uses only the existing native SDK open/version/READ_VBATT/close interface, plus Linux metadata and bounded subprocesses. No vendor binaries, fake adapter, wire changes, pin switching or CAN channel use in the health utility. Local validation: 56 Python tests (including 24 new health tests), covering selection, access, USB change detection, timeout/crash reporting, missing native library, argument bounds and stop-on-failure policy. Native build and physical tests remain pending.

## 0.2.2 independent review (Claude, 2026-12-02)

Full evidence: `review/REVIEW-v0.2.1.md`. This section supersedes two statements above: "Full upstream
build and C ABI check against actual header pending" and "Only … README files were examined".

- **Upstream:** the pin `d146b1e` is upstream `master` HEAD (no newer commits). It was built in an Ubuntu
  24.04 container, not CachyOS:
  - GCC 13: no warnings; CTest 16 passed, 3 skipped (no `vcan`).
  - Clang 18 with `-Werror`: same CTest result.
  - GCC ASan+UBSan: same CTest result, no reports.
  - The C ABI assertions pass with both compilers.
- **SDK ABI:** verified against the real `.so`, both plainly and under ASan and UBSan.
- **Windows installers (static only; nothing executed):**
  - MSI Property table: `J2534 MongoosePro JLR` 01.01.16.00, built with WiX 3.8 on 2014-06-12.
  - `monpj432.dll` sha256 `2710726f…6929413` is i386 in **both** installers, identical to upstream's
    reverse-engineered DLL. On x64 Windows it installs as a 32-bit component, so it registers in the
    32-bit registry view (`WOW6432Node`).
  - The DLL has 18 exports: the 14 standard ones plus `PassThruFirmwareUpdate`, `PassThruReadDetails`,
    `PassThruGetNextCarDAQ` and `PassThruSetIncomingMsgCallback`.
  - Embedded RT_RCDATA images: firmware 1.1.16.0 and bootloader 1.1.8.0 (board 5).
  - The registry advertises CAN, ISO15765, ISO14230, ISO9141, J1850PWM, and the `_PS` variants of CAN,
    ISO15765, ISO14230 and ISO9141, plus UART_ECHO_BYTE_PS. It does not advertise J1850VPW.
  - INF: `USB\VID_18E1&PID_0104` binds to the KMDF 1.9 driver `dtmonpro` (class `VehiclePassThru`).
  - Authenticode (Drew Technologies, Inc.; VeriSign) digests match for the DLL and the driver. The
    certificate chain was not evaluated.
  - The vendor version string embeds the adapter **serial**; any comparison must redact it.
- **Rules for any future Windows reference tool:**
  - build and run it 32-bit;
  - read `HKLM\SOFTWARE\WOW6432Node\PassThruSupport.04.04` on x64;
  - use `__stdcall`;
  - parse `FW:x BL:y SN:z` and redact the serial;
  - never resolve or call `PassThruFirmwareUpdate` or `PassThruSetProgrammingVoltage`;
  - never update firmware because a version differs.
- **External references checked:**
  - jakka351/j2534 has **no licence file** (direct libusb, interface 0, bulk 0x81/0x02) and is reference
    only.
  - MarvinParanoid/VolvoDiagToolkit is MIT, but covers a P1 V50 and is not P2 evidence.
- **The adapter's actual firmware is still unverified.** See the acceptance procedure in `README.md`.
- XC90 evidence already in this repository (`workbench/xc90/manufacturer_service.py`) shows that the
  high-speed modules use 29-bit ISO15765 and the low-speed modules use CAN_PS on pins 3/11 at 125k. The
  pinned library supports neither.
