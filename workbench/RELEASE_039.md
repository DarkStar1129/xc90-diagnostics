# Workbench 0.1.39 — Integrated diagnostic workspace

Launch `Launch_Workbench.bat` and stay disconnected. The header now includes **Integrated workspace** and **Light / Dark**. The workspace groups existing offline tools and adds a repair dashboard listing maintenance jobs with linked evidence, recordings and parts counts. Existing Session Review controls remain available. Theme preference is saved in the research SQLite database; some specialized chart/canvas colors and OS dialogs retain their original palettes.

The network explorer adds exact module-associated measurement filtering and editable service-catalog/private-library search hints. A topic hint is not a factory applicability check. Unassigned definitions remain accessible through the unfiltered measurement library. The selected network snapshot, SQL history and document imports remain separate sources.

The offline CAN inventory accepts saved classic CAN `candump -L` text records (max 32 MiB, 500,000 records, 8,192 interface/ID groups). It shows per-interface/ID counts, first/last timestamps, payload byte counts, rejected rows and clock reversals, without displaying or exporting raw payloads. CAN FD, RTR, error records and other formats are not decoded. It never opens a CAN interface, sends frames or creates live requests. It is a summary importer, not a persistent raw recording store. The exported JSON reference profile is descriptive only; it is not loadable as a live transport profile. No change to the existing J2534, body, OBD, session or replay implementation.

## Acceptance
Back up research.sqlite3 with Workbench closed. Open the new hub, toggle themes, open the repair dashboard, select a module in the network explorer and open measurements and service searches. Import the latest Collector SQL ZIP if available. For CAN inventory use a saved candump text file. All new functions can be tested without a vehicle.

## Deferred
Full UI redesign, live driver isolation, low-speed transport emulation, executable multi-vehicle profiles, and new vehicle polling require additional work or validation. No new live commands. Windows 7 physical testing remains pending.
