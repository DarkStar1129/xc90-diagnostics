# XC90 Workbench 0.1.24 — body fault reporting

This release interprets the five selected body-module captures collected on
2026-10-29. Windows 7 / Python 3.8 32-bit / existing MongoosePro JLR driver remains
the target. No dependency or driver changes are required.

## What changed
- CEM / Body now has **Read selected body faults** (formerly raw capture).
- Validates the captured response CAN IDs for CEM 40, CCM 29, UEM 47, REM 46 and AUD 6D.
- Recognizes the observed single-frame empty AE1B reply and three-frame one-record
  layout. Displays the fault code and known VIDA-derived description.
- Preserves six undecoded status/counter bytes per record. Active/history status
  is unknown; a returned code does not establish a currently failing component.
- Retains AUD's observed 7EAE23 intermediate replies without discarding the later
  complete fault response. No meaning is assigned to those intermediate bytes.
- Saved 0.1.23 JSON files can be reviewed with the new decoder without the car.
- Adds fault_result to newly exported body fault checks and corrects their old
  CEM/key-only description. Review recomputes from raw frames rather than trusting
  a stored decoded result.

## Preserved behavior and limits
CEM key-status/ignition request bytes, response decoding, channel setup, bounded
capture duration, cleanup and engine recovery are unchanged. Reads remain
serialized. No erasing, programming, activations or new module requests are added.

Decoder support is deliberately narrow: unexpected source/metadata, malformed,
missing, duplicate/reordered frames, unsupported layouts, cancelled or failed
captures remain UNKNOWN. This is not a general multi-record Volvo fault decoder.
An empty reply means no records returned by this specific AE1B query; it is not a
whole-module or whole-car health certification. The raw capture status remains
in JSON for compatibility; fault_result carries the interpretation separately.


---
## Historical notes

# 0.1.23 selected body fault captures

CEM / Body now provides a module selector (CEM, CCM, UEM, REM, AUD) and
Capture fault reply (raw). One fixed AE1B read is sent per click through the
validated 125k connection. It captures up to 3 seconds, with bounded receive
iterations/frame retention, then stops the periodic message, closes the channel,
reopens OBD and checks engine RPM/voltage. Existing 6C41 and 1A04 checks remain.

This release captures raw traffic, not decoded body fault codes. A completed
capture does NOT mean the selected module replied or that it is fault-free.
Raw frames include source IDs and flags in exported JSON. All frames passing
through the recorded filter are retained; no guessed module-source matching or
legacy fault multiframe decoding is applied. No new erase/programming commands.

First test: retain 0.1.22, extract this ZIP separately. Original working key,
stationary, ignition II, engine off, normal battery support. Close VIDA and
Toolbox vehicle checks. Connect, select CCM (29), click Capture fault reply (raw)
once, and export JSON. Send that JSON and the corresponding MonProJLR debug log.
Check engine recovery says verified. No drive or repeat VIDA scan is required.
If cleanup/recovery fails, export the failure and disconnect; do not repeatedly
retry. The other targets are available for later individual validation.

317 prior tests plus 2 new tests pass (319 total); the new test loops over all
five module targets. Python 3.8 grammar checked. Real hardware/UI testing of this
new operation is pending. Saved CEM review also displays raw fault captures;
CEM byte comparison remains limited to the two validated CEM parameter blocks.


## Earlier release notes

# Body communication support in 0.1.22

Evidence source: supplied MonProJLR_2026-10-29_08-48-49_0725.txt.
CAN_PS 0x8004, flags 0x100, 125000 baud. J1962_PINS 0x030B; LOOPBACK 0;
BIT_SAMPLE_POINT 68. PASS_FILTER mask/pattern 00000001, no flow control.
Periodic frame ID 000FFFFE, payload D800000000000000, interval 4000ms.
CEM request ID 000FFFFE, payload CD40A66C41010000.
Reply source 00800003: 8F40E66C41 + 3 data bytes; 49 + final data byte and zeros.
611 response pairs in the supplied capture contain E66C411E234300.

Implemented live scope: one selected CEM 6C41 or 1A04 read per check. No arbitrary frame input,
log replay, legacy body fault scan, key programming or individual flag decoder.
Existing high-speed CEM identity target50 differs from body target40.
The connection lifecycle is adapted to one channel at a time, not an exact replay
of VIDA's simultaneous high/low-speed operation. Additional A3 VIDA setup traffic
is omitted pending understanding. 6C41 and cleanup/engine recovery passed the supplied 0.1.21 car test.
The newly exposed 1A04 read still needs a Workbench car test.

The temporary periodic message is explicitly stopped before filter removal,
channel disconnect and device close. Any nonzero cleanup return prevents reopen.
Normal/error/cancel exits attempt cleanup. On successful cleanup the OBD adapter
channel reopens. Session then verifies RPM and ECU-voltage replies unless stopped.
Read timeout is 3 seconds, receive iterations and retained frames are bounded.
Native driver calls may still block; cancellation is cooperative.

Offline support remains CEM/CCM/UEM/REM/AUD fixed AE1B reads plus CEM6C41 and
REM D0D1/6C0A blocks. Legacy EE1B bytes are not UDS5902 fault records.
Known raw blocks E66C411E234300 and E66C413F235308 have paired VIDA screenshots;
individual flags and key counts are not inferred from those two examples.

## 1A04 evidence
Request: ID000FFFFE, payload CD40A61A04010000.
Reply: ID00800003, payload CD40E61A041E0000 (673 instances in the VIDA trace).
Accept only CD40E61A04 + one data byte + two zero padding bytes.
Retain E61A04xx raw; do not assign an ignition position from one example.

## Offline review
body_review.py reconstructs frames before accepting saved raw_status. Latest
retained attempt is authoritative per request; checks retain insertion order and
at most 20 records. Comparison reports changed data-byte values only. It does
not infer flag meanings, key counts, encryption or authentication decisions.
