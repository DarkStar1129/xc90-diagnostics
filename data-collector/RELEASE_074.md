# Collector 0.7.4 — optional group sidebar, first development candidate

Baseline: exact 0.7.3.1 release accepted on Windows offline regression (234 tests, exit 0); draft PR #19. Independent review deferred, not waived.

Try sidebar is session-only and default off. The existing task form, variables, selector, launch button, confirmations and subprocess pipeline are reused. All eight groups and All tasks (legacy) retain original order and semantics. A persistent Run task proxy invokes the original button; group changes and layout switches are blocked during a pending task. Existing inputs remain intact on layout switch. No auto-run. The 146-case equivalence oracle and original command-construction source hashes remain enforced. Scrollable group navigation and Ctrl+1..9 shortcuts. No new operations, SQL logic, capture logic, permissions or dependencies. FieldSpec/TaskInfo and complete workspace styling deferred.

Offline tests: `py -3.14-64 -m unittest discover`. Keep vehicle disconnected. Verify all categories, legacy list, preservation of form input on toggle, Light/Dark/Legacy and enlarged text. Do not execute actual capture or SQL tasks merely to test the sidebar. Roll back with 0.7.3.1 ZIP.
