# 0.1.27 validation

342 unittest tests passed on the development Linux runtime. Python sources parse with Python 3.8 grammar; release ZIP integrity checked. No live car or Windows 7 GUI test performed here.

New tests cover complete/truncated/cumulative/duplicate/independent debug logs, source and metadata mismatch, missing requests, channel reset, extra response frames, size/input guards, unknown condition defaults, invalid conditions, immutable per-check condition copies, and all seven supplied 0.1.26 CEM/body captures.

Actual six-file analysis: exact byte-prefix relationships, 4000 complete CEM key replies after de-duplication. All seven Workbench body checks agree with the debug log and recover RPM/voltage replies. Transport and live body capture modules are unchanged. Session changes only attach validated user-reported conditions before the existing capture procedure.

Limitations: narrow captured debug format; long wrapped messages are not reconstructed; malformed or truncated evidence is not a complete reply. Imported traffic is never replayed. Key-bit meanings and body fault status/counters remain unknown. Historical screenshot values are references, not automatic decodings. Early TCM timeouts have not been reproduced or fixed. No claim of Windows 7 GUI validation.
