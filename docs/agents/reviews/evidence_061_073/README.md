# Reproduction scripts for REVIEW_061_073 (Claude, 2026-12-12)

Scratch harnesses used for the independent review of PR #17 (`07f86452`). Synthetic inputs only: none of them
touches a vehicle, adapter, VIDA, SQL Server or private data. They are not in either release inventory and the
application suites do not run them. Run them against a disposable checkout.

| File | What it does | How to run (from the checkout root) |
|---|---|---|
| `test_registry_scratch.py` | 16 deterministic and 2 real-thread `OfflineJobRegistry` tests (40 seeded stress rounds) | `cd workbench && PYTHONPATH=.:../docs/agents/reviews/evidence_061_073 python3 -m unittest test_registry_scratch` |
| `test_app_scratch.py` | Real `Application` under Xvfb: 0.1.60 `update_controls` against 0.1.61 on 160 reachable states; Connect interlock; pump halt after a raising delivery callback; close deadline | `cd workbench && RV=.. HOME=$(mktemp -d) PYTHONPATH=.:../docs/agents/reviews/evidence_061_073 xvfb-run -a python3 -m unittest test_app_scratch` (needs Tk and `git show 4d23f3e`) |
| `matrix.py` | Collector launch-equivalence matrix (146 cases, 32 tasks) | `python3 -I matrix.py old <0.7.2 data-collector> <fixtures> old.json`, then `new <0.7.3 data-collector> <fixtures> new.json`, and compare the two files |
| `neg.py` | 14 `verify_build.py` negative cases on copies of a build | `RV=. BUILD_DIR=<build dir> python3 docs/agents/reviews/evidence_061_073/neg.py` |
| `gui_wb.py` | Theme × scale probe: module-tag contrast, offline dialog geometry, timeline labels, binding cleanup | `cd workbench && xvfb-run -a -s "-screen 0 1366x768x24" python3 ../docs/agents/reviews/evidence_061_073/gui_wb.py <shotdir> 1366x768` |

The `matrix.py` fixtures directory needs `evidence one.zip`, `evidence two.json` and an empty `a folder/`.
