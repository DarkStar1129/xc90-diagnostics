# Driver research and evidence gates — 0.1.1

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
3. Add offline ABI tests and mock library fixtures, separate driver process and explicit device selection. Compare error codes and lifecycle behavior with Windows using equivalent benign operations. No unsupported protocol claims from symbols alone.
4. Review existing known-good VIDA diagnostics and determine actual P2 bus and addressing. Confirm adapter electrical behavior in an appropriate bench environment before CAN attachment. Raw 29-bit CAN and 29-bit ISO-TP are separate features. A bridge refusing outgoing frames is not proof of electrical listen-only operation. No blind bitrate sweeps.
5. Controlled read-only vehicle validation, stationary with stable battery support. Stop on anomalous voltage, warnings, timeouts, new DTCs, bus errors or disconnection. Compare against known-good VIDA. No security access, programming, actuator commands, clearing codes, firmware or configuration changes.
6. Native Workbench and Collector backend only after evidence supports individual functions. Secondary bus pin switching remains unimplemented; research must establish hardware support before code changes. Maintain Windows fallback.

## Actual local validation
13 overlay unittest cases pass; shell syntax checked. Vendor inventory executed on both supplied ZIP files. Full upstream build and C ABI check against actual header pending on CachyOS. No hardware tests. No GitHub changes.
