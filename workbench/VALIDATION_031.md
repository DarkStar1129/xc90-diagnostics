# Validation 0.1.31
- 363 tests passed (357 inherited, including intentional seed expectations updated, plus six new).
- Actual successful Nov 28 SQL ZIP: 586 parameter definitions; all datasets parsed and persisted in temporary SQLite; 174 same-snapshot identity/address matched observations; 726 provisional decoded field/sample results, 21 held; 300 snapshot observations lacked same-target identity. Counts are observations, not unique IDs or approvals.
- Four VIDA snapshot digests, 211 distinct observed keys; Nov 28 sources are headerless and partial. New CEM/UEM raw samples omitted from bundled data.
- Three replay timelines derived from user Workbench reports; actual decoded measurement samples, fixed-speed replay, no CAN emulator.
- Original transport and allowlist-related modules byte-identical to 0.1.30.
- Python 3.8 grammar parsed; not executed under Windows 7 or Python 3.8 runtime here. Tk GUI not physically tested.
