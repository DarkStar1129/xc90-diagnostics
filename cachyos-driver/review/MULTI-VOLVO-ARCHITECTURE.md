# Multi-Volvo architecture and compatibility registry — design

Status: **design only** (owner instruction, 2026-12-02). Nothing here enables a protocol or a vehicle
operation. The registry is planned for v0.4.3 and platform profiles for v0.6.1.

Platform priorities are research targets, **not compatibility claims**:
1. P2: primary development and physical validation on the owner's 2007 XC90 3.2 AWD (TF-80SC).
2. P1: C30, S40, V50.
3. P3: keep upstream's validated XC60 functionality working.
4. P80: legacy protocol research.
5. SPA and CMA: future research, subject to adapter and gateway limits.

The upstream driver (`dgcarr/Mongoose-USB-2-OBDII-Linux-Driver`) stays the native base, pinned and
unforked.

## 1. Layers

```
 ┌──────────────────────────────────────────────────────────────────────────────────────────┐
 │ 4  Application integration                                                               │
 │    XC90 Workbench · Data Collector · other Python apps · SocketCAN apps · 3rd-party J2534 │
 ├───────────────────────────────────────────┬──────────────────────────────────────────────┤
 │ 3  Vehicle compatibility (pure data+Python)│  registry: platform, model/year, variant,   │
 │    no ctypes, no device access              │  ECUs, buses, required capabilities, evidence│
 ├───────────────────────────────────────────┴──────────────────────────────────────────────┤
 │ 2  General J2534 protocol capabilities                                                   │
 │    raw CAN 11/29-bit · ISO15765 11/29-bit · pin-switched CAN · others only with evidence │
 │    = upstream libmongoose_j2534 (C++) + mongoose_j2534 SDK capability description        │
 ├──────────────────────────────────────────────────────────────────────────────────────────┤
 │ 1  Hardware transport                                                                    │
 │    cdc_acm tty · discovery (sysfs VID/PID) · firmware id · lifecycle · error mapping      │
 │    = upstream src/tty.cpp, session.cpp; mongoose-doctor / mongoose-health                 │
 └──────────────────────────────────────────────────────────────────────────────────────────┘
```

**Dependency rule:** each layer depends only on the layer below it.
- Layers 1–2 never import, read or embed vehicle data. **No vehicle or ECU definition goes into the native
  USB driver or the SDK core.**
- Layer 3 never calls ctypes or opens a device. It answers "what would this vehicle feature need, and how
  well is it evidenced?".
- Layer 4 combines the two answers with an owner's explicit approval before any live operation.

| Layer | Owns | Today | Must not |
|---|---|---|---|
| 1 Transport | tty open/lock, framing, sequence, timeouts, disconnect, firmware string, VBATT | upstream `src/tty.cpp`, `session.cpp`, `codec.cpp`; overlay doctor/health | know protocols beyond adapter management; reconnect automatically |
| 2 Protocol | J2534 calls, channel and filter lifecycle, per-protocol encoders, ReadMsgs semantics | upstream `src/j2534.cpp`, `can.cpp`, `isotp.cpp`; SDK `Driver` (open, version, vbatt, raw CAN RX) | contain addresses, DIDs or vehicle logic; enable transmit without an explicit caller decision |
| 3 Vehicle | platform/model/variant profiles, ECU and bus descriptions, evidence states | not built (v0.4.3). Today this knowledge sits in `workbench/xc90/*` and VIDA research | open devices; turn evidence into permission |
| 4 Application | UI, sessions, request policy, write guards, reports | Workbench (Windows J2534 backend), Collector | bypass layers 2–3, or treat a registry state as approval |

### Capability description (layer 2, proposed for v0.4.x)

A static, testable table keyed by **library identity** (pinned commit and `.so` sha256) and **backend**
(`linux-native` or `windows-vendor`). It is never inferred by probing hardware.

```json
{"backend": "linux-native", "library": {"upstream_commit": "d146b1e…", "sha256": "…"},
 "capabilities": {
   "raw_can_11": {"state": "upstream_verified", "evidence": "upstream docs/VALIDATION.md (XC60, hours of traffic)"},
   "raw_can_29": {"state": "research_only", "evidence": "channel opens; receive from a real 29-bit bus untested (upstream plan.md:261-264)"},
   "iso15765_11": {"state": "upstream_verified", "evidence": "upstream docs/VALIDATION.md"},
   "iso15765_29": {"state": "unsupported", "evidence": "refused in upstream src/j2534.cpp:228-231"},
   "can_ps_pins_3_11": {"state": "unsupported", "evidence": "not implemented upstream"},
   "kline_iso9141_14230": {"state": "unsupported", "evidence": "not implemented upstream"},
   "j1850": {"state": "unsupported"}, "can_fd": {"state": "unsupported", "evidence": "not advertised by the vendor registry"},
   "doip": {"state": "unsupported", "evidence": "USB CAN/K-line adapter; no Ethernet"}}}
```

The `windows-vendor` backend advertises its protocols in the registry (vendor MSI, verified statically):
CAN, ISO15765, ISO14230, ISO9141, J1850PWM, and the `_PS` variants of CAN, ISO15765, ISO14230 and ISO9141.
**"Advertised" is not "verified"**: each entry starts as `research_only` until it is captured or tested.

### Application interface (layer 4 → 1/2)

Applications use a backend object that declares what it can do, not a hardware-specific class:
- `capabilities() -> {name: state}`;
- `status()`: discovery, firmware and voltage;
- `open_session(profile, approved_operations)`.

An operation runs only if all of these hold:
- the backend supports the capability (`locally_verified` or `upstream_verified` for that backend);
- the vehicle feature's registry state permits it (section 2.3);
- the application's own guard allows it;
- for live vehicle operations, there is a recorded owner approval.

Workbench already follows this pattern on Windows (explicit capabilities and class-level checks).
LINUX_NATIVE M5 gives Linux a status-only backend first.

## 2. Compatibility registry (design)

### 2.1 Validation states

| State | Meaning | May enable live operations? |
|---|---|---|
| `locally_verified` | Observed by the owner on their own vehicle and adapter, with evidence kept (trace, report hash, date) | Only with a recorded owner approval of that exact operation |
| `upstream_verified` | Observed by upstream on upstream's hardware and vehicle | **No.** It informs research; it needs local verification before live use on another vehicle |
| `externally_verified` | Reported by another project or document with traceable evidence | **No** |
| `research_only` | Derived from VIDA data, captures, decompiles or documentation; not executed | **No** |
| `unsupported` | Known not to work, or not implemented, for this backend or adapter | No |
| `unknown` | No evidence either way | No |

A **vehicle profile never enables anything by itself.** A profile entry is a statement of evidence. The
effective state of a feature is the **weakest** of the vehicle-feature state and the states of every
driver capability it requires, on the backend in use. Live use additionally needs an approval record
outside the registry (for example the owner-decision log in `docs/agents/HANDOFF.md`).

### 2.1a Four separate concepts (accepted 2026-12-02)

The registry must never merge these into one field:

| Concept | Question it answers | Example values | Who changes it |
|---|---|---|---|
| **Implementation status** | Does code exist for this capability or feature, on which backend? | `not_implemented`, `implemented`, `refused_by_design` | code changes and their tests |
| **Evidence provenance** | Where does the claim come from? | the validation states above, plus source, revision and date | evidence review |
| **Hardware validation** | Was it exercised on real hardware, which adapter, firmware and vehicle, and with what result? | `none`, `adapter_only`, `vehicle_read_only`, plus the run reference | recorded test runs |
| **Live-operation authorization** | Is a live operation permitted? | `not_authorized` (default), `authorized_read_only` with the approval reference | the owner only, recorded outside the registry data |

Implemented code with upstream evidence is still `not_authorized` on the owner's car until it is
hardware-validated there and the owner approves it. The owner's 2007 XC90 is the primary physical
reference vehicle. Other platforms can carry documented external or upstream evidence, but are never
shown as `locally_verified` without an actual local test.

### 2.2 Entry schema (draft, `volvo-compat-1`)

```json
{
  "schema": "volvo-compat-1",
  "id": "p2-xc90-2007-32-ecm-obd-dtc-read",
  "platform": "P2",
  "model": "XC90",
  "model_years": {"from": 2007, "to": 2007, "note": "only years with evidence; widen only with evidence"},
  "configuration": {"engine": "3.2 (engine code to confirm)", "transmission": "TF-80SC", "drive": "AWD", "market": null},
  "target": {"kind": "ecu_feature", "ecu": "ECM", "feature": "read emissions DTCs (OBD service 03/19)"},
  "bus": {"name": "HS-CAN", "pins": [6, 14], "bitrate": 500000, "id_width": 29},
  "addressing": {"request": "0x18DA10F1", "response": "0x18DAF110", "functional": "0x18DB33F1"},
  "required_capabilities": ["iso15765_29"],
  "evidence": [{"kind": "repository_code", "source": "DarkStar1129/xc90-diagnostics",
                "path": "workbench/xc90/j2534.py", "revision": "1bc08ce",
                "method": "Windows vendor J2534 backend, VIDA-correlated", "date": "2026-12"}],
  "state": "locally_verified",
  "state_by_backend": {"windows-vendor": "locally_verified", "linux-native": "unsupported"},
  "limitations": ["Linux blocked by iso15765_29 (upstream refuses 29-bit ISO15765)"],
  "hardware_testing": {"adapter": "MongoosePro JLR", "firmware": "unverified", "vehicle_connected": true},
  "implementation": {"windows-vendor": "implemented", "linux-native": "not_implemented"},
  "hardware_validation": {"windows-vendor": "vehicle_read_only", "linux-native": "none"},
  "live_operation_authorization": "see owner decision log (never stored as enabled here)",
  "live_operations": "read_only",
  "privacy": "no VIN, serials or raw traces in this file; private evidence referenced by hash only"
}
```

- Field rules: `model_years` covers only evidenced years. `configuration` is never widened silently,
  because a TF-80SC entry says nothing about another transmission. `evidence[].revision` is mandatory,
  and `state_by_backend` is mandatory.
- `live_operations` is one of `none` / `read_only` / `requires_separate_approval`. Writes are never
  represented as enabled.
- Storage (proposed): a public `compat/volvo/*.json` holds only shareable evidence references. A private
  overlay `private/compat/` (git-ignored) holds the owner's local evidence as hashes, dates and
  summaries. The loader merges them read-only and never uploads them.
- Validation: a standard-library validator, with tests that reject any entry whose `live_operations`
  exceeds what its effective state allows.

### 2.3 Initial research entries (examples, to be created in v0.4.3; states as of this review)

| Platform | Model / config | Feature or ECU | Bus / capability needed | State (linux-native) | State (windows-vendor) | Evidence |
|---|---|---|---|---|---|---|
| P2 | XC90 2007 3.2 AWD | ECM OBD DTC read | HS-CAN 500k, 29-bit ISO15765 | unsupported | locally_verified | this repo `workbench/xc90/j2534.py` (Windows path) |
| P2 | XC90 2007 | TCM (TF-80SC) parameter reads | HS-CAN, 29-bit ISO15765 `0x18DA18F1` | unsupported | research_only: seen in the owner's VIDA traces; whether Workbench read them live is to be confirmed | `workbench/xc90/trace_index.py`, `tcm_parameters.py` |
| P2 | XC90 2007 | CEM, DIM, CCM, UEM, REM (low speed) | CAN_PS pins 3/11, 125k, 29-bit, `0x000FFFFE` framing | unsupported | research_only: seen in VIDA logs; the live CEM read in `body_live.py` is to be confirmed | `workbench/xc90/body_live.py`, `body.py`, `manufacturer_service.py:16-19` |
| P1 | V50 2007 D4164T (Bosch EDC16C31) | ECM, ABS, CEM parameters | 500k raw 29-bit CAN, Volvo framing | research_only (raw 29-bit receive untested on Mongoose) | externally_verified **on a VXDIAG adapter, not a Mongoose** | MarvinParanoid/VolvoDiagToolkit (MIT) `compatibility.yaml` |
| P1 | V50 2007 | DIM and cabin modules | 125k CAN_PS | unsupported | research_only | same; marked untested there |
| P3 | XC60 (upstream reports "2017 XC60 D5 AWD") | OBD-II reads, raw CAN | HS-CAN 500k, 11-bit | upstream_verified | upstream_verified | upstream `docs/VALIDATION.md`, `docs/VOLVO.md`. The platform label is the reviewer's assignment; confirm |
| P80 | 850/S70/V70/C70 (years tbd) | any | unknown; possibly K-line based (unverified) | unsupported (no K-line upstream) | unknown | none yet; needs VIDA/document evidence |
| SPA / CMA | later models | any | unknown; may need CAN-FD or DoIP and may be gateway-limited | unsupported (no CAN-FD/DoIP) | unknown (no CAN-FD/DoIP advertised) | none yet |

The ECM/TCM/CEM rows restate evidence that is already in this repository's committed Workbench code; no
new private data is added. Every state above must be re-confirmed when the registry is created.

### 2.4 What must hold before a platform's live features are considered

1. Per-ECU bus, bitrate, ID width, addressing and framing, from **that platform's** evidence. Never copy
   from another platform: P1 ≠ P2 ≠ P3.
2. The required driver capability is `locally_verified` on the backend in use.
3. One fixed read-only request per feature, matched byte for byte against VIDA on that vehicle.
4. Electrical behaviour understood (ACK and error frames while a channel is open).
5. An owner approval record for that exact operation. Writes, clearing, security access, programming and
   immobilizer functions are out of scope for the registry entirely.

## 3. Reference projects

| Project | Licence | Use here |
|---|---|---|
| dgcarr/Mongoose-USB-2-OBDII-Linux-Driver | LGPL-2.1+ | Native base (layers 1–2); pinned; changes go upstream first |
| MarvinParanoid/VolvoDiagToolkit | MIT | Registry precedent: `compatibility.yaml` separates "definition exists" from "tested"; P1 evidence (different adapter) |
| jakka351/j2534 | **no licence file** | Reference only (libusb endpoints); copy nothing |
| erickramer42/havne | MIT | Isolation and replay testing ideas |
| bisak/openport-j2534 | GPL-3.0 | Methodology only; incompatible ABI (native `unsigned long`); copy nothing |
| rnd-ash/OpenVehicleDiag | GPL-3.0 | Transport-abstraction ideas only; copy nothing |

Keep proprietary vendor binaries, private vehicle data and sensitive diagnostic evidence out of every
distributable package. VIDA-derived facts enter the public registry only as references and summaries the
owner has approved.
