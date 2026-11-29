# Module evidence update for 0.1.18

In XC90_2007_398409(3).log, keep sessions separate: 2026-10-16 21:10:43,
2026-10-17 08:15:30 and 2026-10-17 20:22:49. Each contains one of each:

| Target | Request | Response | Interpretation |
| --- | --- | --- | --- |
| BCM 01 | 19 02 20 | 59 02 2A | Positive reply, availability 2A, no DTC entries for requested mask |
| DEM 1A | 19 02 20 | 59 02 FF | Positive reply, availability FF, no DTC entries for requested mask |
| Target 32 | 19 02 20 | 59 02 FF | Positive reply, availability FF, no DTC entries for requested mask |

Request/response IDs use the existing 18DA<target>F1 / 18DAF1<target> pattern.
This is vehicle-specific VIDA evidence, not a completed Workbench hardware test.
Only these three new target/request pairs were added. Nonempty DTC decoding is
covered with synthetic data, not newly observed real faults. No all-status claim.
Target 32 still has no established name. No CEM fault request was observed in
these sessions. Existing ECM/TCM operations are unchanged.

The remainder records earlier evidence; its pending-feature notes are historical.
TCM D904 temperature is now supported as documented in TCM_PARAMETER_EVIDENCE.md.

# Additional module identity evidence for 0.1.13

The supplied 2012D vehicle log contains three sessions and four readouts.
New Workbench requests are limited to identity reads observed with replies in
that log. No arbitrary address scan, traffic replay or security access is used.

Update for 0.1.14: all six identification targets returned four of four fields
in the supplied 0.1.13 hardware report. Target 32's name remains unverified.

| Target | Display name | Request CAN ID | Reply CAN ID | Observed hardware identifier |
| --- | --- | --- | --- | --- |
| 01 | BCM | 18DA01F1 | 18DAF101 | 30793447 AA |
| 1A | DEM | 18DA1AF1 | 18DAF11A | 30783198 AA |
| 32 | Target 32 (name unverified) | 18DA32F1 | 18DAF132 | 30798171 |

The addresses use the existing 29-bit, 500 kbit/s ISO-TP path. Physical-address
filters are temporary and removed after each read; the OBD configuration is
retained. Transport code is unchanged from 0.1.12. Extending the target allowlist
enabled new on-car paths, subsequently verified by the supplied 0.1.13 test.

| Request payload | Field | Recorded field length, excluding 62 + DID |
| --- | --- | --- |
| 22 F1 10 | Diagnostic identifier | 24 bytes |
| 22 F1 91 | Hardware identifier | 24 bytes |
| 22 F1 8C | Serial number | 16 bytes |
| 22 F1 88 | Software identifier | 24 bytes |

Positive replies begin with 62 and the complete requested DID. The existing
decoder checks field length, printable ASCII and trailing zero padding.
Serial values from the user's car are not included in this distribution.

Observed positive reply counts across the four readouts:

| Target | F110 | F191 | F18C | F188 |
| --- | ---: | ---: | ---: | ---: |
| 01 | 4 | 4 | 4 | 4 |
| 1A | 4 | 4 | 4 | 4 |
| 32 | 4 | 4 | 1 | 3 |

Target 32 has three unmatched serial reads and one unmatched software read.
Do not treat those gaps as proof of physical absence. Its diagnostic identifier
is 30710733 AC and software identifier is 31313882 AE, but the module's name
has not been established, so the GUI keeps the address rather than guessing.
BCM diagnostic/software identifiers are 30667559 AA / 30773988 AA;
DEM diagnostic/software identifiers are 30759356 AB / 30785482 AA.

## Naming references and boundaries

- XeMODeX's P2 brake-control-module listings include hardware 30793447:
  https://xemodex.com/us/product/brake-control-module-for-volvo-p2-platform-repair-service/
- The upstream volvo-ddd 2005 XC70 definition associates DEM with address 0x1A:
  https://github.com/vtl/volvo-ddd/blob/master/data/2005_xc70_b5254t2_aw55_us.h

Those references support labels, not interchangeability of sensor formulas.
The live request basis is this car's supplied VIDA log. No upstream source code
has been copied. The XC70's engine/transmission configuration differs from this
XC90's B6324S / TF-80SC; its temperature and transmission parameter definitions
are not imported.

## Sensor work still awaiting evidence

The existing standard OBD engine measurements remain available when the ECU
advertises support. Voltage display uses the existing control-module-voltage
PID 42 and the adapter's existing voltage IOCTL; these are distinct sources.

Identity replies alone do not establish a sensor's request, byte layout, scale,
units or valid range. A next useful VIDA capture pairs a selected, labeled
sensor with its request/reply bytes and displayed value, preferably at two
states. TCM transmission-fluid temperature is still pending that evidence.
No new proprietary temperature, gear, pressure, wheel-speed or AWD measurement
is claimed in 0.1.13. No fault reads were added for the new identity targets.
