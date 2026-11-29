# TCM raw parameter evidence for 0.1.14

Source: supplied successful VIDA2014D vehicle log, session starting
2026-10-16 21:10:43, plus VIDA(4).log and TCM Screenshot.png.
Physical request ID: 18DA18F1. Reply ID: 18DAF118. Existing 29-bit / 500k transport.

The log contains the following repeated positive replies. Counts below were
reproduced using the new offline summary; no unit/scaling inference is required.

| DID | Payload bytes | Matching replies | Distinct payloads |
| --- | ---: | ---: | ---: |
| DCE4 | 1 | 1067 | 1 |
| DFB5 | 1 | 1017 | 1 |
| DFB6 | 1 | 983 | 1 |
| D904 | 2 | 957 | 1 |
| DD02 | 1 | 868 | 2 |
| D900 | 2 | 820 | 28 |
| E504 | 1 | 792 | 1 |
| DF08 | 1 | 766 | 1 |
| DFB2 | 1 | 748 | 1 |
| D912 | 2 | 704 | 1 |

All 8,722 requests in this selected set have matching positive headers and
expected byte lengths. This is not a claim that every request in the full VIDA
log succeeded. There are other reads, warnings and errors outside this set.
The new allowlist contains only these ten DIDs at TCM address 18, using service
22. It does not import all log requests or add entries from user-supplied files.

The screenshot shows Oil temperature 41 C. D904 replies carry 00 29, which is
41 as an unsigned big-endian integer. VIDA's parameter-selection sequence also
supports this candidate association. One observed value does not establish the
full scale, sign representation or sentinel handling. The application does not
label the bytes as a verified temperature. Other numeric/status parameters are
likewise left as raw bytes.

VIDA(4).log records TCM parameter references for ECU variant 1323. These include
DIDs and TextIds, but not the text labels or conversion formulas. E509 and DCF3
appear as selection references without the repeated traffic used here; neither
is added to the live allowlist. The summary never automatically joins reference
rows from one file to reads in another or treats a selection as a successful read.

The supplied XPS documents describe transmission parameters and their meaning;
they do not supply the diagnostic byte layout needed for a verified decoder.
No documents, proprietary database contents, user screenshots or full vehicle
logs are redistributed in this package. Tests use small protocol fixtures and
fictional simulation payloads.

## Updated hardware baseline

The supplied 0.1.13 Workbench report records all six identification targets
returning four identity fields each, 139 of 139 complete request outcomes, no
reported issues and 53 adapter-voltage samples. The guided check verifies engine
reads after its module reads. No timed recording runs are present in that report.

This validates identification/voltage paths in 0.1.13; it does not validate the
new raw-parameter operations in 0.1.14. Target 32's module name remains unresolved.

## Morning capture update (0.1.15 development)

The supplied 0.1.14 report records 138/138 complete request outcomes, no reported
issues, all ten raw TCM parameter replies and a separate D904 reply. Both D904
reads at approximately 08:13 return 00 19 (decimal 25). Two guided checks pass;
there are no timed engine recordings. This verifies the fixed raw request paths
on the user's car, not the new timed repetition loop.

The later VIDA session starting 2026-10-17 08:15:30 contains 2,210 matching D904
replies: 1,578 of 00 1A and 632 of 00 1B. The screenshot/XPS displays 26 C,
matching 00 1A (decimal 26); the 00 1B values have no separate 27 C screenshot.
The copied vehicle log also contains the older 957 replies at 00 29, so sessions
must remain separate. Paired screenshot points are 26 C and 41 C. Positive-range
scale is strongly supported, but these observations do not establish negative
temperature encoding, all sentinel values or the warmer operating range.

## Evening warm capture (0.1.16)

Supplied Trans Temp.png shows TCM oil temperature 63 C. The new evening session
starting 2026-10-17 20:22:49 in XC90_2007_398409(3).log contains 589 D904 positive
replies, all 62D904003F. Older sessions in that cumulative log were counted
separately. VIDA(6).log selects variant 1323 / TextId 9670 / D904.

XC90-20261017-202804.json is hardware 0.1.15: TCM recording #1 has 20/20 valid
D904 replies, all 003F, with mean scan-start interval 2.1224 s. Requested duration
60 s; manually stopped at 40.607 s. No automatic-duration hardware validation.
Engine adaptive recording has 146/146 successful reads; six module identities
succeeded. The retained 200 transport records all completed; 81 older transport
records were evicted, so do not claim all 281 were checked from that ring.
RPM samples are 0; coolant 74 C. VIDA and Workbench were sequential, not concurrent.

Decoder profile: F110 30774456 AB, F188 31216194 AB. Positive big-endian Celsius
is corroborated at 26, 41 and 63 C. 0..200 C values outside those points remain
provisional; negative/sentinel encodings and full-range accuracy remain unverified.
Only the display/review/graph derives units; raw exports remain intact.

## Morning automatic completion (0.1.17 development)

XC90-20261018-105819.json identifies itself as 0.1.15 / hardware. Requested 60 s,
actual 60.013 s, status duration reached. 29/29 valid D904 responses; nineteen
0014 and ten 0015, provisionally 20 and 21 C. Coolant 19 C; retained RPM samples
0. No later engine samples. All 115 retained transport requests completed;
no request eviction and no recorded issues. This closes the 0.1.15 timer gate,
not the 0.1.16 GUI or post-recording engine-communication checks.
