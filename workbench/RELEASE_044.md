# 0.1.44 — Service operations and maintenance integration

Extract separately. Close the older application and back up research.sqlite3.
Launch_Workbench.bat > Integrated workspace > Service functions / maintenance reset log.

- Simulation / procedure research: explicit confirmation opens a synthetic example of a generic DTC clear or SRI reset. These are in-memory examples, not a protocol emulator or live reset. No vehicle commands.
- Find VIDA procedure references searches the imported SQL catalogs and shows profile membership. It does not establish exact procedure applicability. Extract and review the actual documents locally before an external operation.
- Maintenance / reset record: select an existing job; for SRI, the job must already be completed and dated. Enter actual before and after observations, external method and notes, and confirm that the operation happened outside Workbench. Record unknown observations honestly. Optional generic before/after JSON attachment requires two nonoverlapping hardware-labeled exports with a unique matching recorded VIN and comparable successful generic responses. It cannot validate Volvo-specific or SRI reset success.
- For SRI, optionally enter a user-selected next due date (YYYY-MM-DD) and/or odometer in miles. The next planned job and operation record are committed atomically. Dates/mileage must follow the completed job, and a duplicate next-service job is refused. The completed job stays unchanged. No factory interval assumed. Existing maintenance due-date evaluation applies.
- Operation history is stored in an additive local SQLite table and can be exported to a new private JSON. Maintenance details display linked operation records. Original reports should be kept; generic comparison retains their hashes and summaries, not originals. The VIN fingerprint is private, not anonymization.

Limits: No live generic DTC clear, Volvo module clear, SRI reset, interval configuration or key enrollment. The read-only allowlists and driver remain unchanged. Simulation examples do not establish vehicle behavior. Actual SRI verification needs the applicable factory procedure and before/after DIM evidence. No data in a local maintenance record changes an ECU. Existing private database is not bundled. Windows 7 / physical hardware testing pending. No new vehicle scan required to install.
