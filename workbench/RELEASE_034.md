# 0.1.34 — Intelligent Fault Investigation

Open Session Review → Fault investigation after importing a VIDA research ZIP.
Select an import, then search by module/code/description and select a fault.
From Vehicle network explorer, use Investigate selected module in SQL history.
The two sources are separate; the module filter does not link a network snapshot
with a SQL readout. Choose the correct archive independently.

- Exact archive/readout/fault keys link stored status, flags and freeze frames.
- Matching codes from the same import and workshop form a historical comparison,
  not a count of fault occurrences. Missing or blank status stays unknown.
- Original frame values retained. If linked and legacy frame exports disagree,
  values are held for review. Implausibly large distance is flagged, not fixed.
- Repair notes are local to each archive and record; save before switching rows.
- Export a new HTML report and print through the browser (including Print to PDF
  where available). No external resources; HTML content is escaped. Review private
  history before sharing. Existing files are not overwritten.
- Collector 0.4.5 optional datasets are accepted, and config/layout/counter-schema
  metadata is searchable. Numerical fault counters are not yet decoded.

Existing research.sqlite3 remains compatible; back it up with Workbench closed.
Previous imports remain usable. The original private SQL archive is not bundled.
No live diagnostic operations or transport changes. The new viewer is offline.
No claim of new body-module identity or live parameter support.
