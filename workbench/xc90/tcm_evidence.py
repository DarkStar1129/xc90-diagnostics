"""Offline evidence summary. Never imports a driver or sends vehicle requests."""
from .review import clean, load_report, validate_report
from .vida_log import load_log, render_tcm_summary


def load_evidence(paths, report_path=None):
    if not 1 <= len(paths) <= 8:
        raise ValueError("Choose between one and eight VIDA logs.")
    logs = [(str(path), load_log(path)) for path in paths]
    report = load_report(report_path) if report_path else None
    return render_evidence(logs, report, str(report_path or ""))


def workbench_tcm(report):
    validate_report(report)
    identities, faults = [], []
    for operation in report.get("volvo_diagnostics", []):
        if (operation.get("module") != "TCM" or operation.get("status") != "read complete"
                or operation.get("source", report.get("source")) != "hardware"):
            continue
        rows = operation.get("responses", [])
        if not isinstance(rows, list):
            raise ValueError("TCM responses must be a list.")
        if any(not isinstance(r, dict) for r in rows):
            raise ValueError("TCM response entries must be objects.")
        decoded = [r for r in rows if r.get("status") == "decoded"]
        fields = {r.get("did"): r.get("value") for r in decoded
                  if r.get("did") in ("F110", "F191", "F18C", "F188")
                  and isinstance(r.get("value"), str) and r["value"].strip()}
        if len(fields) == 4:
            identities.append((operation.get("time_utc", "unknown"), fields))
        for r in decoded:
            if isinstance(r.get("codes"), list) and "requested_status_mask_hex" in r:
                faults.append((operation.get("time_utc", "unknown"),
                               r["requested_status_mask_hex"], len(r["codes"])))
    return identities, faults


def render_evidence(logs, report=None, report_name=""):
    lines = ["XC90 WORKBENCH - TCM EVIDENCE COMPARISON",
             "Historical saved files only. No driver access or vehicle requests.",
             "LATEST means last session in file order, not greatest timestamp.",
             "Files are kept separate; clocks and sessions are not automatically synchronized."]
    vida_vins = set()
    for name, data in logs:
        lines += ["", "VIDA FILE: " + clean(name)]
        sessions = data.get("sessions", [])
        if not sessions:
            lines.append("No supported sessions available.")
            continue
        for i, session in enumerate(sessions, 1):
            label = "LATEST" if i == len(sessions) else "OLDER"
            lines.append("%s SESSION %d: %s" % (label, i, clean(session["start"])))
            lines.extend(render_tcm_summary(session))
        last = sessions[-1]
        vins = last.get("vins", [])
        vida_vins.update(vins)
        lines.append("Latest-session VIN text: " + (", ".join(vins) or "not available"))
    if report is not None:
        validate_report(report)
        source = report.get("source", "unknown")
        lines += ["", "WORKBENCH FILE: " + clean(report_name),
                  "Source: " + clean(source), "Version: " + clean(report.get("version", "unknown")),
                  "Started UTC: " + clean(report.get("started_utc", "unknown"))]
        wb_vins = set(str(v) for v in report.get("vins", {}).values())
        lines.append("VIN: " + (", ".join(sorted(wb_vins)) or "not recorded"))
        if source != "hardware":
            lines.append("SIMULATED OR UNKNOWN SOURCE: excluded from vehicle communication evidence.")
        else:
            identities, faults = workbench_tcm(report)
            lines.append("Complete TCM identity reads: %d" % len(identities))
            if identities:
                signatures = {tuple(sorted(fields.items())) for _, fields in identities}
                lines.append("Identity sets: %s" % ("all retained reads match" if len(signatures) == 1
                                                    else "DIFFERENT identities recorded; investigate before correlating"))
                for timestamp, fields in identities[:20]:
                    lines.append("  %s | %s" % (clean(timestamp), "; ".join(
                        "%s=%s" % (did, clean(value)) for did, value in sorted(fields.items()))))
            lines.append("Completed filtered TCM fault replies: %d" % len(faults))
            for timestamp, mask, count in faults[:20]:
                lines.append("  %s | filter %s | %d returned code(s)" % (clean(timestamp), clean(mask), count))
            lines.append("Details capped at 20 per section. Empty fault results apply only to the requested filter.")
            if vida_vins and wb_vins:
                if vida_vins == wb_vins and len(wb_vins) == 1:
                    lines.append("VIN text matches. These are separate sessions, not simultaneous measurements.")
                else:
                    lines.append("VIN MISMATCH OR MULTIPLE VEHICLES: do not treat these files as one vehicle test.")
            else:
                lines.append("VIN correlation incomplete: confirm both files belong to the same vehicle.")
            if identities or faults:
                lines.append("Workbench records TCM replies in its own session. VIDA's status cannot establish physical absence.")
    lines += ["", "NEXT EVIDENCE",
              "For VIDA: capture the complete Vehicle Profile page before Diagnostics, then the network view and logs.",
              "For new TCM measurements: retain a labeled value and its matching raw request/reply.",
              "No new diagnostic identifiers or conversion formulas are inferred from this summary.",
              "Log warnings suggest investigation paths; they do not prove the root cause."]
    return "\n".join(lines) + "\n"
