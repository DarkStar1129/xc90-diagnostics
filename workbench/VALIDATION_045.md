# Validation 0.1.45

- 427 automated tests passed: 421 inherited + 6 added (multiple subcases).
- Fake J2534 ctypes transport exercised the fixed functional emission clear,
  successful acknowledgment, negative response, missing response after possible
  actuation, native error and remaining faults. No automatic repeat; normal
  read allowlist still rejects Service 04. Preflight rejects low voltage,
  RPM, VIN/identity mismatch, missing confirmation, changed state/audit,
  expiry, cancellation and unnecessary clearing (no stored/pending codes).
- Prepared/armed audit, independent raw-field review, maintenance linkage
  without status change, private evidence bundle and changed pre-report rejection.
- Actual private SQL archive 20261129-170134-042623 imported into temporary DB.
  Actual six service documents decoded without errors from the two user exports.
  DIM report: 11 service-related metadata rows, 7 parent-block groups.
- Linux Xvfb smoke: main UI and disconnected clear button, service workspace
  with actual DIM metadata. Cross-app synthetic audit/bundle round trip matched.
- Python 3.8 syntax checks and release manifest verified during packaging.
- No physical Windows 7, Mongoose DLL or ECU operation test. No claim of live
  vehicle compatibility. No new manufacturer-specific commands; no SRI write.
- Active prototype uses a functional broadcast, not ECM-only scope. Configured
  ECM responder only; permanent DTCs, other responders, and complete freeze-frame
  capture are not independently covered. User-selected evidence is not parsed.
