"""Compare recorded evidence offline; no vehicle operations or transport imports."""
import math
import re

from .review import clean, engine_statistics, number, validate_report


FAULT_REQUESTS = {"ECM fault codes": "19020C", "ECM broader faults": "19022E",
                  "TCM fault codes": "190220"}
IDENTITY_DIDS = ("F110", "F191", "F18C", "F188")


def hex_text(value, size):
    if not isinstance(value, str):
        return None
    value = "".join(value.split()).upper()
    return value if re.fullmatch("[0-9A-F]{%d}" % size, value) else None


def vins(report):
    return {value.strip().upper() for value in report.get("vins", {}).values()
            if isinstance(value, str) and value.strip()}


def check_pair(first, second):
    validate_report(first)
    validate_report(second)
    source = first.get("source")
    if source not in ("hardware", "simulation") or second.get("source") != source:
        raise ValueError("Compare two hardware reports or two simulator reports; mixed/unknown sources are not comparable.")
    a, b = vins(first), vins(second)
    if len(a) > 1 or len(b) > 1:
        raise ValueError("A report contains multiple VINs; vehicle identity must be resolved before comparison.")
    if a and b and a != b:
        raise ValueError("The reports contain different VINs. Choose recordings from the same vehicle.")
    return [] if a and b else ["VIN missing in one or both reports; matching vehicle identity is not verified."]


def latest_operations(report):
    # Recording order, not wall-clock order. A later failed attempt supersedes
    # an earlier successful operation: never silently substitute stale success.
    result = {}
    for row in report.get("volvo_diagnostics", []):
        key = tuple(clean(row.get(k, "unknown")) for k in ("module", "target", "operation"))
        result[key] = row
    return result


def identity_fields(operation):
    result = {}
    for row in (operation or {}).get("responses", []):
        request = hex_text(row.get("request"), 6)
        did = request[2:] if request and request.startswith("22") else hex_text(row.get("did"), 4)
        if did not in IDENTITY_DIDS:
            continue
        value = row.get("value")
        result[did] = (value.strip() if row.get("status") == "decoded" and isinstance(value, str)
                       and value.strip() else None)
    return result


def fault_read(operation, expected):
    """Only complete decoded records for the exact filter can support a delta."""
    if operation is None:
        return {"known": False, "reason": "not recorded"}
    responses = operation.get("responses", [])
    if len(responses) != 1:
        return {"known": False, "reason": "missing or ambiguous response"}
    row = responses[0]
    if row.get("status") != "decoded":
        return {"known": False, "reason": clean(row.get("detail", row.get("status", "unknown")))}
    if (hex_text(row.get("request"), 6) != expected or
            hex_text(row.get("requested_status_mask_hex"), 2) != expected[-2:]):
        return {"known": False, "reason": "request/filter does not match"}
    available = hex_text(row.get("status_availability_mask_hex"), 2)
    if available is None or "codes" not in row:
        return {"known": False, "reason": "fault list or availability mask missing"}
    codes = {}
    for code in row["codes"]:
        raw = hex_text(code.get("raw_dtc_hex"), 6)
        status = hex_text(code.get("status_hex"), 2)
        name = code.get("code")
        if raw is None or status is None or not isinstance(name, str) or not name or raw in codes:
            return {"known": False, "reason": "incomplete or duplicate fault record"}
        codes[raw] = {"name": clean(name), "status": status}
    return {"known": True, "codes": codes, "availability": available}


def fault_changes(a, b):
    if not a["known"] or not b["known"]:
        return None
    if a["availability"] != b["availability"]:
        return None
    ca, cb = a["codes"], b["codes"]
    return {"new": sorted(set(cb) - set(ca)), "not_returned": sorted(set(ca) - set(cb)),
            "status_changed": sorted(k for k in set(ca) & set(cb) if ca[k]["status"] != cb[k]["status"]),
            "unchanged": sorted(k for k in set(ca) & set(cb) if ca[k]["status"] == cb[k]["status"])}


def latency_groups(report):
    groups = {}
    for row in report.get("transport_diagnostics", {}).get("requests", []):
        request = row.get("request")
        address = row.get("request_id")
        responders = row.get("expected_responders")
        if (not isinstance(request, str) or not isinstance(address, str) or
                not isinstance(responders, list) or not responders or
                any(not isinstance(r, str) for r in responders)):
            continue
        key = (clean(address).upper(), "".join(request.split()).upper(), tuple(sorted(set(responders))))
        group = groups.setdefault(key, {"attempts": 0, "complete": 0, "times": []})
        group["attempts"] += 1
        if row.get("phase") == "complete" and row.get("completion_reason") == "all configured responders replied":
            group["complete"] += 1
            elapsed = row.get("elapsed_ms")
            if number(elapsed) and elapsed >= 0:
                group["times"].append(elapsed)
    return groups


def engine_context(report):
    rpm = [r["value"] for r in report.get("samples", []) if isinstance(r.get("pid"), str) and r["pid"].upper() == "0C"
           and r.get("unit") == "rpm" and number(r.get("value"))]
    if not rpm:
        return "RPM not recorded"
    return "recorded RPM range %.1f to %.1f" % (min(rpm), max(rpm))


def stats_map(report):
    rows, skipped = engine_statistics(report)
    return {(r["address"], r["pid"], r["unit"]): r for r in rows}, skipped


def render_comparison(first, second, label_a="Baseline A", label_b="Follow-up B"):
    warnings = check_pair(first, second)
    source = "SIMULATED DATA - fictional" if first["source"] == "simulation" else "HARDWARE RECORDINGS - historical evidence"
    lines = ["XC90 WORKBENCH - RECORDING COMPARISON", source,
             "A: " + clean(label_a), "B: " + clean(label_b),
             "A is your selected baseline; B is your selected follow-up. Dates are not reordered.",
             "Changes mean observed differences, not confirmed repairs or failed parts.", ""]
    for label, report in (("A", first), ("B", second)):
        lines.append("%s | version %s | exported UTC %s | VIN %s" %
                     (label, clean(report.get("version", "unknown")), clean(report.get("exported_utc", "unknown")),
                      ", ".join(sorted(vins(report))) or "not recorded"))
        lines.append("  %s; polling: %s; retained samples: %d" %
                     (engine_context(report), clean(report.get("polling", {}).get("mode", "not recorded")),
                      len(report.get("samples", []))))
    lines += ["NOTICE: " + warning for warning in warnings]
    lines += ["Conditions may differ (engine state, warm-up, loads and test length). No automatic pass/fail thresholds.",
              "", "MODULE IDENTITIES - LATEST RECORDED ATTEMPT PER MODULE"]
    oa, ob = latest_operations(first), latest_operations(second)
    identity_keys = sorted(k for k in set(oa) | set(ob) if k[2] == "Identification")
    if not identity_keys:
        lines.append("No module identification operations recorded.")
    for key in identity_keys:
        va, vb = identity_fields(oa.get(key)), identity_fields(ob.get(key))
        lines.append("%s target %s" % key[:2])
        for did in IDENTITY_DIDS:
            a, b = va.get(did), vb.get(did)
            state = "UNKNOWN / NOT COMPARABLE" if a is None or b is None else ("UNCHANGED" if a == b else "CHANGED")
            lines.append("  %s: A %s | B %s | %s" % (did, a or "unknown/not recorded", b or "unknown/not recorded", state))

    lines += ["", "VOLVO FAULTS - LATEST ATTEMPT, MATCHED FILTERS ONLY",
              "A later failed read stays unknown even if an earlier read in that file succeeded.",
              "Not returned in B does NOT mean cleared, repaired, or absent under other filters."]
    fault_keys = sorted(k for k in set(oa) | set(ob) if k[2] in FAULT_REQUESTS)
    if not fault_keys:
        lines.append("No supported Volvo fault operations recorded; fault comparison unknown.")
    for key in fault_keys:
        expected = FAULT_REQUESTS[key[2]]
        a, b = fault_read(oa.get(key), expected), fault_read(ob.get(key), expected)
        lines.append("%s target %s | %s | request %s (mask %s)" % (*key, expected, expected[-2:]))
        for label, data in (("A", a), ("B", b)):
            if not data["known"]:
                lines.append("  %s: UNKNOWN (%s)" % (label, data["reason"]))
            else:
                lines.append("  %s: %d returned code(s), availability mask %s" %
                             (label, len(data["codes"]), data["availability"]))
                for raw, code in sorted(data["codes"].items()):
                    lines.append("    %s | raw %s | status %s" % (code["name"], raw, code["status"]))
        changes = fault_changes(a, b)
        if changes is None:
            lines.append("  NOT COMPARABLE: missing/failed data or different availability masks.")
            continue
        for raw in changes["new"]:
            lines.append("  Newly returned in B: " + b["codes"][raw]["name"])
        for raw in changes["not_returned"]:
            lines.append("  Not returned in B for this filter: " + a["codes"][raw]["name"])
        for raw in changes["status_changed"]:
            lines.append("  Raw status changed: %s | %s -> %s" %
                         (b["codes"][raw]["name"], a["codes"][raw]["status"], b["codes"][raw]["status"]))
        lines.append("  Same returned code/status: %d" % len(changes["unchanged"]))
        if not a["codes"] and not b["codes"]:
            lines.append("  Both reads returned an empty list for this filter.")

    lines += ["", "ENGINE SAMPLES - B MINUS A, MATCHED RESPONDER / PID / UNIT",
              "Statistics cover retained samples only. Mean is sample-weighted, not time-weighted."]
    sa, skipped_a = stats_map(first)
    sb, skipped_b = stats_map(second)
    lines.append("Invalid/non-numeric sample rows excluded: A %d; B %d" % (skipped_a, skipped_b))
    if not sa and not sb:
        lines.append("No usable engine samples recorded.")
    for key in sorted(set(sa) | set(sb)):
        a, b = sa.get(key), sb.get(key)
        name = (a or b)["name"]
        lines.append("%s PID %s | %s [%s]" % (clean(key[0]), clean(key[1]), name, clean(key[2])))
        if a is None or b is None:
            lines.append("  NOT COMPARABLE: only recorded in " + ("B" if a is None else "A"))
            continue
        lines.append("  Samples A %d | B %d" % (a["count"], b["count"]))
        for field in ("minimum", "maximum", "mean", "last"):
            lines.append("  %s: A %.3f | B %.3f | difference %+.3f" % (field, a[field], b[field], b[field] - a[field]))

    lines += ["", "REQUEST TIMING - SAME ADDRESS, PAYLOAD AND CONFIGURED RESPONDERS",
              "Retained attempts only. Duration statistics use requests with all configured replies.",
              "Different test conditions or request counts can affect timing; this is not a speed benchmark."]
    la, lb = latency_groups(first), latency_groups(second)
    if not la and not lb:
        lines.append("No comparable request diagnostics recorded.")
    for key in sorted(set(la) | set(lb)):
        a, b = la.get(key), lb.get(key)
        lines.append("%s | %s | responders %s" % (key[0], key[1], ", ".join(key[2])))
        if a is None or b is None:
            lines.append("  Only recorded in " + ("B" if a is None else "A"))
            continue
        lines.append("  Complete replies / attempts: A %d/%d | B %d/%d" %
                     (a["complete"], a["attempts"], b["complete"], b["attempts"]))
        if not a["times"] or not b["times"]:
            lines.append("  Timing unknown: no timed complete replies in one or both recordings.")
            continue
        av, bv = (math.fsum(d["times"]) / len(d["times"]) for d in (a, b))
        lines.append("  Mean duration: A %.1f ms (n=%d) | B %.1f ms (n=%d) | difference %+.1f ms" %
                     (av, len(a["times"]), bv, len(b["times"]), bv - av))
    lines += ["", "LIMITS",
              "Standard OBD fault results remain in each Session review; this delta compares Volvo filtered faults.",
              "Only the latest retained module operation is compared, not every state change within a session.",
              "Module identity responses establish communication, not module health.",
              "No fault-status meaning or temperature conversion is inferred. Keep both original JSON files."]
    for label, report in (("A", first), ("B", second)):
        lines.append("%s dropped older samples / traces / request summaries: %s / %s / %s" %
                     (label, clean(report.get("dropped_older_samples", "not recorded")),
                      clean(report.get("dropped_older_trace_rows", "not recorded")),
                      clean(report.get("transport_diagnostics", {}).get("dropped_older_requests", "not recorded"))))
    return "\n".join(lines) + "\n"
