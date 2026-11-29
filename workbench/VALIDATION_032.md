# Validation 0.1.32
- 366 tests passed (363 inherited, 3 added).
- Actual successful November 28 SQL archive imported into temporary SQLite: 695 catalog rows (161 distinct matched definitions, 425 metadata-only definitions, 109 unresolved observed keys; 586 definition rows total). 114 TCM catalog rows. 32 exact-name/unit comparison series across Nov 28 off/idle.
- Linux Tk/Xvfb smoke test created the new workspace with real SQL import; no physical Windows 7 UI test.
- Python 3.8 grammar check; ZIP and SHA-256 manifest check at packaging.
- Existing live transport modules unchanged; private SQL archive not bundled.
