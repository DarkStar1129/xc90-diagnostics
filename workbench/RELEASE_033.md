# 0.1.33 — Recorded diagnostic transport and vehicle network explorer

## Install
Keep 0.1.32 as fallback. Extract into a separate folder, close older Workbench,
and back up `%LOCALAPPDATA%\XC90 Workbench\research.sqlite3`. Launch `Launch_Workbench.bat`.
Python 3.8.10 (32-bit) and Windows 7 remain targets. No new dependencies.

## Vehicle network explorer
Open **Session review > Vehicle network explorer** while disconnected.
Choose a historical VIDA snapshot from the dropdown, then click a module node.
The conceptual powertrain, gateway, cabin and unverified groups are not a wiring diagram.
Orange = a DTC reported in selected evidence; blue = identification or parameter observations;
gray = not established in this snapshot (NOT absent). The detail panel shows diagnostic
part numbers, reference/observed logical targets, DTCs, variant mismatch warnings and
observed request count with source lines. A partial or headerless snapshot is identified.
No current vehicle status is asserted. SRS/audio grouping is deliberately not treated
as a verified wiring network. The local SQLite library seeds four bundled snapshots.

## J2534 transport laboratory
Open **Session review > J2534 transport laboratory** disconnected.
Choose a profile, choose a scenario, click Run. Click a result row for diagnostic details.
The three bundled fixtures contain 62, 84 and 60 scoped exchanges respectively, derived
from the Nov 27 cold, Nov 28 off and Nov 28 idle Mongoose Workbench logs. The fixtures
contain scoped 29-bit ISO15765 ordinary OBD, fixed TCM raw reads, and supported DTC masks;
identification traffic, VIN, serials, low-speed raw CAN, and other services are excluded.
The original J2534.open/request/uds_request/close code runs against an injected Python
fake DLL object, not a native DLL. Recorded receive batches preserve accepted replies
and logged status, including partial-buffer timeout status. TX indications and unrelated
frames are counted by the indexer but are not reproduced exactly in this fake. The clock
advances deterministically per read call, not at original recorded wall-clock timing.
Timeout, negative, wrong-responder, malformed, driver-error and partial-timeout scenarios
are synthetic overlays, explicitly labeled; no absent response is invented in recorded mode.
Missing/exhausted request fixtures return no matching response. No real hardware fallback.
This is a scoped API test harness, not a full Windows DLL, CAN/ISO-TP wire simulator,
low-speed bus emulator or a vehicle model. Identity and low-speed switching replay are deferred.

Import fixture accepts Collector 0.4.4 INDEX_TRACE output; for a multi-trace archive
select the trace number. For CLI (from Workbench directory):
```
py -3.8-32 -m xc90.transport_replay --profile nov28_off --scenario recorded
py -3.8-32 -m xc90.transport_replay --profile nov28_idle --scenario timeout
py -3.8-32 -m xc90.transport_replay --fixture "E:\trace.json" --trace-number 1
```

## Collector 0.4.4 import
The existing SQL importer accepts optional body_configs.csv and freeze_frame_index.csv,
with hash and row-count validation. Body candidates are surfaced in SQL research history
and metadata search. Matching part/variant metadata is not vehicle approval. Existing
SQL exports remain supported. No new decoder approval, no live transport modification,
no writes or key programming. Do not publish the raw research ZIP or live capture logs.

## References (design inspiration only)
Havne: https://github.com/erickramer42/havne (ADR-0025, testing and recording architecture)
VolvoDiagToolkit: https://github.com/MarvinParanoid/VolvoDiagToolkit (CarCom and provenance)
Caruspex: https://github.com/SenseiIssei/Caruspex (module visualization and simulated tests)
openport-j2534: https://github.com/bisak/openport-j2534 (driver comparison methodology)
New code is independently implemented; no third-party repository code copied.
