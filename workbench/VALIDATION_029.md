# 0.1.29 validation

- 352 automated tests passed (348 inherited + 4 new), Linux Python runtime.
- Every Python source parses with Python 3.8 grammar; actual Win7 runtime pending.
- Actual original, Workbench and cold VIDA capture ZIP imports: first 83 keys / 12,406 responses; cold 67 keys / 4,881 responses; old VIDA in Workbench ZIP flagged historical. Earlier session embedded in cumulative log deduplicates with original. Library retains exactly two distinct normalized session snapshots and 150 distinct keys; capture notes retained independently. Explicit CLI selection and persistence smoke tested.
- No changes to transport, J2534 driver binding, live request allowlists, diagnostic polling, or existing decoder files. SAS is a display association only; legacy operation keys retained.
- GUI has not been interactively tested on Windows 7. Live vehicle testing pending. Screenshot capture belongs to the collector and remains physically unverified. No new live diagnostic capability implied by the offline library.
