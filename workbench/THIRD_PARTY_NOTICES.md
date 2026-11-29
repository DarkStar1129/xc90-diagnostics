# Sources and attribution — 0.1.5

The new scheduler, conservative decoder and bounded J2534 capture were written
for Workbench. No GPL project source or proprietary VIDA database is bundled.
Protocol research is a starting point, not verified XC90 compatibility.

Reviewed 2026-10-12:

- MarvinParanoid/VolvoDiagToolkit, MIT:
  https://github.com/MarvinParanoid/VolvoDiagToolkit
  `python/volvo_diag/poll.py`: scheduling/backoff/freshness ideas.
  `python/volvo_diag/protocol/volvo.py`, blob
  `5fb0d1cacb5f4c494008534bb0ad6ed33202b4d2`: AE 1B and B9 FB framing.
  `docs/volvo-protocol.md`, blob
  `0a7dc9363a6f543b750bb2cd988fd8833474ca04`: reference vehicle and limits.
  `python/volvo_diag/transport/j2534.py`: vendor-specific bus access must not
  be assumed portable. Its VXDIAG low-speed path is not used here.
- Alfaa123/Volvo-CAN-Gauge:
  https://github.com/Alfaa123/Volvo-CAN-Gauge
  Reference for ECM address 7A and vehicle-specific compatibility limits.
  No code copied.
- Tigo2000/Volvo-VIDA, GPL-3.0:
  https://github.com/Tigo2000/Volvo-VIDA/blob/main/ECU-Commands.txt
  Corroborates read versus write service meanings. No code copied.
- Existing OBD/J2534 references remain applicable:
  https://www.csselectronics.com/pages/obd2-pid-table-on-board-diagnostics-j1979
  https://elmelectronics.com/wp-content/uploads/2020/05/ELM327DSL.pdf
  https://quantexlab.com/en/develop/j2534/pt_start_msgfilt.html
  https://quantexlab.com/en/develop/j2534/pt_readmsg.html

VolvoDiagToolkit MIT notice retained for the referenced implementation:

Copyright (c) 2026 worialhat

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## 0.1.5 recorded request path

The new xc90/volvo_uds.py implementation was written against the user-supplied
VIDA communication recording. No VIDA source, diagnostic database or vendor
DLL is redistributed. Previous raw-CAN reference credits above concern the
retained legacy experiment, not the source of the new physical request mapping.

## 0.1.9 offline VIDA inspector

The log inspector is an original implementation based on user-provided logs.
GitHub project research is documented in GITHUB_FINDINGS.md. No source from
those projects or proprietary database content was copied into this release.

## 0.1.30 / Collector 0.4.0 research references (2026-11-28)
- https://github.com/MarvinParanoid/VolvoDiagToolkit/blob/main/scripts/carcom-module.ps1 (MIT), CarCom schema and parameter extraction joins.
- https://github.com/tomekness/volvo-vida-claude/blob/main/.claude/commands/vida_readout.md (MIT), DiagSwdlSession schema and fault/freeze-frame query relationships.
Independent implementation, no third-party executable or proprietary database included.
