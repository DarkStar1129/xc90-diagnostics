# Release 0.1.28 validation

- 348 unittest tests passed on Linux (342 inherited + 6 new).
- Python 3.8 grammar compatibility checked for all Python sources.
- Real November 27 standalone log and v0.1 archive give identical source SHA-256 and parsed results.
- New tests cover session isolation, response-pending handling, wrong headers, archive v1/v2 reconstruction and hash rejection, variant-warning semantics, voltage advisory, and protected output source.
- No real Windows 7 GUI, J2534, or vehicle access in this environment. Existing live paths are unchanged. Retain previous release until locally validated.
- Full simulation/replay and new live labels/scaling are deliberately deferred. Evidence import does not execute vehicle traffic.
