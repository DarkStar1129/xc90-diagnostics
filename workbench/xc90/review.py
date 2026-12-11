"""Offline report review. No transport imports or vehicle operations."""
import json
import math
from pathlib import Path
from collections import defaultdict


MAX_REPORT_BYTES = 32 * 1024 * 1024


def objects(value, label):
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(label + " must be a list of objects.")
    return value


def mapping(value, label):
    if not isinstance(value, dict):
        raise ValueError(label + " must be an object.")
    return value


def number(value):
    try:
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value))
    except OverflowError:
        return False


def save_text(path, content, protected_paths=()):
    """Preserve source JSON even if the chosen destination is an alias."""
    destination = Path(path)
    for source in protected_paths:
        source = Path(source)
        if destination.resolve() == source.resolve() or (
                destination.exists() and source.exists() and destination.samefile(source)):
            raise ValueError("Choose a different output file to preserve the original JSON recording(s).")
    destination.write_text(content, encoding="utf-8")


def clean(value):
    # Do not let imported control characters alter the text layout.
    return " ".join(str(value).split())


def load_report(path):
    with open(path, "rb") as stream:
        raw = stream.read(MAX_REPORT_BYTES + 1)
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError("Report exceeds the 32 MiB review limit.")
    try:
        report = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ValueError("Cannot read this file as a Workbench JSON report.") from exc
    validate_report(report)
    return report


def validate_report(report):
    mapping(report, "Report")
    if report.get("application") != "XC90 Workbench":
        raise ValueError("Choose an XC90 Workbench JSON export, not a CSV or VIDA log.")
    for key in ("samples", "volvo_diagnostics", "diagnostic_checks", "issues", "recordings", "sample_gaps",
                "module_scans", "adapter_voltage_samples", "tcm_recordings"):
        objects(report.get(key, []), key)
    for run in report.get("tcm_recordings", []):
        for capture in objects(run.get("captures", []), "TCM captures"):
            objects(capture.get("responses", []), "TCM capture responses")
    for scan in report.get("module_scans", []):
        for module in objects(scan.get("modules", []), "scan modules"):
            mapping(module.get("fields", {}), "module identity fields")
    for record in report.get("recordings", []):
        mapping(record.get("conditions", {}), "recording conditions")
    for key in ("polling", "transport_diagnostics", "codes", "vins"):
        mapping(report.get(key, {}), key)
    objects(report.get("transport_diagnostics", {}).get("requests", []), "requests")
    for row in report.get("volvo_diagnostics", []):
        for response in objects(row.get("responses", []), "responses"):
            objects(response.get("codes", []), "Volvo fault codes")
    if report.get("tcm_identity") is not None:
        identity = mapping(report["tcm_identity"], "TCM identity")
        objects(identity.get("responses", []), "TCM identity responses")
    for row in report.get("codes", {}).values():
        mapping(row, "OBD code result")
        if not isinstance(row.get("codes", []), list):
            raise ValueError("OBD codes must be a list.")


def engine_statistics(report):
    """Sample-weighted statistics, grouped by responder/PID/unit; no resampling."""
    groups = defaultdict(list)
    skipped = 0
    for row in objects(report.get("samples", []), "samples"):
        if (not number(row.get("value")) or not isinstance(row.get("address"), str)
                or not isinstance(row.get("pid"), str) or not isinstance(row.get("unit"), str)):
            skipped += 1
            continue
        groups[(row["address"], row["pid"], row["unit"])].append(row)
    result = []
    for (address, pid, unit), rows in sorted(groups.items()):
        values = [r["value"] for r in rows]
        result.append({"address": address, "pid": pid, "unit": unit,
                       "name": clean(rows[-1].get("name", pid)), "count": len(rows),
                       "minimum": min(values), "maximum": max(values),
                       "mean": math.fsum(v / len(values) for v in values),
                       "last": values[-1], "last_time": clean(rows[-1].get("time_utc", "unknown"))})
    return result, skipped


def render_review(report):
    validate_report(report)
    source = report.get("source", "unknown")
    label = {"simulation": "SIMULATED DATA - fictional; no vehicle connection",
             "hardware": "HARDWARE RECORDING - historical results, not current vehicle state"}.get(
                 source, "SOURCE UNKNOWN - vehicle origin not established")
    lines = ["XC90 WORKBENCH - SESSION REVIEW", label,
             "Recorded version: " + clean(report.get("version", "unknown")),
             "Started UTC: " + clean(report.get("started_utc", "unknown")),
             "Exported UTC: " + clean(report.get("exported_utc", "unknown")),
             "VIN: " + ("; ".join(clean(v) for v in report.get("vins", {}).values()) or "not recorded"),
             "", "COMMUNICATION RESULTS", "Success below means replies were received, not a fault-free vehicle."]
    transport = report.get("transport_diagnostics", {})
    requests = transport.get("requests", [])
    if requests:
        complete = sum(r.get("phase") == "complete" and
                       r.get("completion_reason") == "all configured responders replied" for r in requests)
        lines.append("Retained requests: %d; all configured replies: %d; other outcomes: %d" %
                     (len(requests), complete, len(requests) - complete))
        times = [r["elapsed_ms"] for r in requests if number(r.get("elapsed_ms")) and r["elapsed_ms"] >= 0]
        if times:
            lines.append("Request duration: mean %.1f ms; maximum %.1f ms (%d timed requests)." %
                         (math.fsum(t / len(times) for t in times), max(times), len(times)))
        for row in requests:
            if row.get("completion_reason") != "all configured responders replied" or row.get("phase") != "complete":
                lines.append("  %s -> %s: %s / %s" % tuple(clean(row.get(k, "unknown")) for k in
                             ("request", "request_id", "phase", "completion_reason")))
    else:
        lines.append("Request diagnostics not recorded; communication completeness unknown.")
    if requests:
        from .acceptance_summary import summarize
        acceptance = summarize(report)
        lines.append("Responder evidence: " + "; ".join("%s=%d" % (k, v) for k, v in acceptance["classification"].items()))
        lines.append("Completed requests with timeout status: %d (status alone is not a failed transaction)." % acceptance["complete_with_timeout_status"])
        lines.append("Median retained request duration: %s ms; full retained window: %s." % (acceptance["median_elapsed_ms"], "yes" if acceptance["complete_record_window"] else "not established"))
    checks = report.get("diagnostic_checks", [])
    lines.append("Guided checks recorded: %d" % len(checks))
    for check in checks:
        after = check.get("obd_after_verified")
        lines.append("  %s: %s; engine replies afterward: %s" %
                     (clean(check.get("time_utc", "unknown")), clean(check.get("status", "unknown")),
                      "verified" if after is True else "not verified"))
    issues = report.get("issues", [])
    lines.append("Reported issues: %d" % len(issues))
    for issue in issues:
        lines.append("  %s: %s" % (clean(issue.get("operation", "unknown")), clean(issue.get("detail", "unknown"))))

    if report.get("module_scans"):
        lines.extend(["", "RECORDED MODULE SCANS", "Identity replies do not establish a fault-free module."])
        for scan in report["module_scans"]:
            lines.append("%s | %s | %s" % tuple(clean(scan.get(k, "unknown")) for k in ("time_utc", "source", "status")))
            for module in scan.get("modules", []):
                lines.append("  %s [%s]: %s" % tuple(clean(module.get(k, "unknown")) for k in ("module", "target", "status")))
                lines.append("    " + "; ".join(clean(k) + "=" + clean(v) for k, v in module.get("fields", {}).items()))
    voltages = report.get("adapter_voltage_samples", [])
    if voltages:
        lines.extend(["", "ADAPTER SUPPLY VOLTAGE (separate from ECU PID 42)",
                      "Retained samples: %d; older dropped: %s" % (len(voltages), clean(report.get("dropped_older_voltage_samples", 0)))])
        last = voltages[-1]
        value = last.get("value")
        lines.append("Last attempt: %s | %s | %s | %s" % (clean(last.get("time_utc", "unknown")),
                     clean(last.get("source", "unknown")), "%.2f V" % value if number(value) else "unavailable",
                     clean(last.get("status", "unknown"))))

    if report.get("tcm_recordings"):
        lines.extend(["", "TIMED TCM RAW RECORDINGS", "Raw bytes only; not verified engineering measurements."])
        for run in report["tcm_recordings"]:
            lines.append("Run %s | %s | %s | duration %s s | attempts %s | valid raw %s | unknown %s" % tuple(clean(run.get(k, "unknown")) for k in
                         ("id", "source", "status", "actual_duration_s", "attempt_count", "valid_raw_count", "unknown_count")))
            lines.append("  User note: " + clean(run.get("capture_note", "")))
        lines.append("Older TCM runs dropped: " + clean(report.get("dropped_older_tcm_recordings", 0)))
        lines.append("Use TCM parameter summary for retained per-run payload summaries.")

    lines.extend(["", "RECORDING RUNS AND USER-ENTERED CONDITIONS"])
    if not report.get("recordings"):
        lines.append("No recording-run metadata; this may be an older report or a snapshot-only session.")
    for record in report.get("recordings", []):
        notes = record.get("conditions", {})
        lines.append("Run %s | %s | %s | mode %s" % (record.get("id", "?"), clean(notes.get("label", "")),
                     clean(record.get("status", "unknown")), clean(record.get("mode", "unknown"))))
        lines.append("  Requested: %s s; actual: %s s; samples: %s; missing replies: %s" %
                     (record.get("requested_duration_s") if record.get("requested_duration_s") is not None else "until stopped",
                      record.get("actual_duration_s", "unknown"), record.get("sample_count", "unknown"), record.get("gap_count", "unknown")))
        lines.append("  User-entered initial conditions (not measured): ignition %s; engine %s" %
                     (clean(notes.get("ignition", "Unknown")), clean(notes.get("engine", "Unknown"))))
        lines.append("  Notes: " + clean(notes.get("notes", "")))
        lines.append("  Selected PIDs: " + clean(record.get("selected_pids", [])))

    lines.extend(["", "VOLVO IDENTIFICATION, FILTERED FAULTS AND RAW CAPTURES",
                  "Each operation is shown separately in recorded order. No deduplication across filters.",
                  "Empty results apply only to that read/filter; missing or failed reads remain unknown."])
    from .tcm_temperature import latest as latest_temperature, EVIDENCE
    temp = latest_temperature(report)
    lines += ["", "TCM OIL TEMPERATURE (derived from retained raw capture)", EVIDENCE]
    if temp['celsius'] is not None:
        lines.append("%d C / %.1f F | %s | raw %s | %s" %
                     (temp['celsius'], temp['fahrenheit'], temp['status'], temp['raw_data_hex'], temp['time_utc']))
    else:
        lines.append("Unknown: " + clean(temp['status']))
    operations = report.get("volvo_diagnostics", [])
    if not operations:
        lines.append("No Volvo operations recorded.")
    for op in operations:
        lines.append("%s | %s | %s | %s" % tuple(clean(op.get(k, "unknown")) for k in
                     ("time_utc", "module", "operation", "status")))
        if op.get("capture_note"):
            lines.append("  User note (not measured): " + clean(op["capture_note"]))
        if not op.get("responses"):
            lines.append("  No recorded responses; result unknown.")
        for response in op.get("responses", []):
            if response.get("status") == "raw reply captured":
                lines.append("  DID %s | raw bytes: %s | unverified units/scaling" % (clean(response.get("did", "?")), clean(response.get("raw_data_hex", "?"))))
            elif response.get("status") != "decoded":
                lines.append("  %s: UNKNOWN (%s)" % (clean(response.get("request", "request")),
                             clean(response.get("detail", response.get("status", "no status")))))
            elif "value" in response:
                lines.append("  %s: %s" % (clean(response.get("label", response.get("did", "Identity"))),
                             clean(response["value"])))
            elif "codes" in response:
                lines.append("  Requested status mask: %s; available mask: %s" %
                             (clean(response.get("requested_status_mask_hex", "unknown")),
                              clean(response.get("status_availability_mask_hex", "unknown"))))
                if not response["codes"]:
                    lines.append("  No codes returned for this filter.")
                for code in response["codes"]:
                    lines.append("  %s | raw status: %s | raw DTC: %s" % tuple(clean(code.get(k, "unknown"))
                                 for k in ("code", "status_hex", "raw_dtc_hex")))
            else:
                lines.append("  Decoded result has no recognized identity or fault list; review original JSON.")

    lines.extend(["", "STANDARD OBD FAULT READS", "Emissions coverage only; separate from Volvo filtered reads."])
    if not report.get("codes"):
        lines.append("No standard OBD fault results recorded.")
    for row in report.get("codes", {}).values():
        result = "UNKNOWN: " + clean(row.get("status", "not recorded"))
        if row.get("status") == "response received":
            result = ", ".join(clean(c) for c in row.get("codes", [])) or "No codes returned for this read."
        lines.append("  %s / %s: %s" % (clean(row.get("address", "unknown")), clean(row.get("kind", "unknown")), result))

    polling = report.get("polling", {})
    mode = polling.get("mode", "not recorded")
    lines.extend(["", "ENGINE RECORDING", "Polling mode: " + clean(mode)])
    if mode == "not started":
        lines.append("Live polling was not started; snapshot/check samples do not measure live polling performance.")
    if mode == "adaptive":
        attempts, elapsed = polling.get("attempts"), polling.get("elapsed_s")
        if number(attempts) and number(elapsed) and elapsed > 0 and attempts >= 0:
            lines.append("Adaptive requests: %d over %.3f s = %.2f aggregate requests/s (not per parameter)." %
                         (attempts, elapsed, attempts / elapsed))
    stats, skipped = engine_statistics(report)
    lines.append("Retained sample rows: %d; excluded invalid/non-numeric rows: %d" % (len(report.get("samples", [])), skipped))
    lines.append("Min / max / mean / last are recorded samples only. Mean is sample-weighted, not time-weighted.")
    lines.append("Last follows recording order, not the laptop clock. Temperatures can differ between sessions.")
    if not stats:
        lines.append("No usable numeric engine samples recorded.")
    for row in stats:
        lines.append("%s PID %s | %s [%s] | n=%d" % (row["address"], row["pid"], row["name"], clean(row["unit"]), row["count"]))
        lines.append("  min %.3f | max %.3f | mean %.3f | last %.3f at %s" %
                     (row["minimum"], row["maximum"], row["mean"], row["last"], row["last_time"]))
    lines.extend(["", "RETENTION AND LIMITS",
                  "Older samples dropped: " + clean(report.get("dropped_older_samples", "not recorded")),
                  "Older trace rows dropped: " + clean(report.get("dropped_older_trace_rows", "not recorded")),
                  "Older request summaries dropped: " + clean(transport.get("dropped_older_requests", "not recorded")),
                  "Statistics cover retained data only; older operations may also have been evicted.",
                  "Timestamps come from the laptop; no timezone or clock correction is inferred.",
                  "This offline review sends no vehicle requests. Preserve the original JSON for raw evidence.",
                  "Reports may contain VINs and module serial numbers."])
    return "\n".join(lines) + "\n"
