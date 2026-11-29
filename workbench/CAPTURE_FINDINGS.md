# October 16, 2026 capture findings

These describe historical supplied files, not the current vehicle state.

- Workbench 0.1.9: 110/110 retained requests completed, three guided checks
  passed, and no reported communication issues. Four complete TCM identity
  reads agree, and four status-mask 20 fault reads returned no codes.
- The 43 JSON sample rows and 43 CSV data rows are snapshot/check samples.
  Live polling was not started; recorded RPM values are zero.
- Latest VIDA vehicle session starts 17:18:12; latest main log session starts
  17:18:03. Neither has a logged direct TCM request to target 18.
- Main log records incorrect SessionManager initialization at 17:18:12.
  Vehicle log records disabled TCM access twice at 17:18:37; main log also
  records disabled TCM access at 17:22:09.
- The older October 12 first vehicle session contains 56 inspected TCM reads,
  50 matching positive headers and six negative replies. Those older successes
  must not be attributed to October 16.
- Workbench and the latest main VIDA session contain matching VIN text.
  They are separate captures and are not synchronized measurements.
- V-Tool screenshot displays TCM engine speed 0 rpm, selector P and transmission
  oil temperature 136.4 F (58 C). It is not a matched raw request/reply capture.
- Transmission XPS exports provide descriptions and electrical specifications,
  not sufficient protocol identifiers and conversion formulas for new live PIDs.

Working hypothesis: investigate VIDA profile/session handling first. The warnings
are evidence of a software/session problem but do not establish why TCM access
was disabled. The responding TCM and successful Mongoose Workbench reads do not
justify replacing the TCM or changing the working driver based on these files.
The user confirmed the earlier 2014D installation was modified. Its 2015A
on-screen label does not independently identify the installed application release.
A selected script with MY2013 in its title is not a confirmed root cause.

Next VIDA capture: fresh session, full Vehicle Profile page before Diagnostics,
network view, main VIDA.log and vehicle-specific log. Keep the same driver.
No resets, coding, adaptation, or database modifications are required for this check.

Raw user logs, images, VIN and module serial numbers are not bundled in this release.

## Later October 16 uploads: Workbench 0.1.11 and VIDA 2012D

- Workbench at 19:24-19:26 local time: 72/72 retained requests completed;
  one guided check passed, two matching TCM identities and two empty filter-20
  fault replies. No issues, 35 sample rows, no live recording runs.
- Original 2012D installation media was installed after uninstalling 2014D,
  removing leftovers and rebooting on the physical Windows 7 laptop. The user
  reports a subsequent license patch with a manually changed expiry date.
  This history does not establish what caused the diagnostic script failure.
- Three vehicle-log sessions (20:18:01, 20:20:43, 20:22:43) contain 36 TCM reads:
  20 matching positive headers and 16 negative replies. Four complete identity
  sets match Workbench. Four extra positive F120 responses are retained as raw
  evidence; no new decoder or vehicle request was added from them.
- Each of four overall readout attempts fails after TCM identification with an
  EcuType String->Int conversion error, value CPM, and enters reference mode.
  The identification script is VCC-246740 version 1.13, ECU identification P2 20V8.
- A main-log communication-specification lookup for Unknown / EcuType 0 also
  fails. This is a separate exception; it is not an adapter test failure code.
- The installer reports successful completion. The logs show a software failure
  after module replies, not proof of a broken TCM or a disconnected adapter.
