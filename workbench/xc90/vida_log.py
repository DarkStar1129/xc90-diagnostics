"""Offline inspector for the user's VIDA 2014D text-log format.

Pairs semantic VehComm lines within a log session/thread. Does not replay
traffic, reconstruct raw CAN/ISO-TP frames, execute scripts, or query a database.
"""
import re
from collections import Counter

from .review import clean
from .body import READS as BODY_READS, positive_prefix
from .volvo_uds import MODULES, decode_response, validate_request


MAX_LOG_BYTES = 32 * 1024 * 1024
LINE = re.compile(r"^(\d{2}:\d{2}:\d{2},\d{3})\s+\[([^]]+)\]\[([^]]+)\]\[([^]]+)\]\s*(.*)$")
REQUEST = re.compile(r"VehComm request: Ecu '([0-9A-Fa-f]+)', Message '([0-9A-Fa-f]+)'")
RESPONSE = re.compile(r"VehComm response: '([0-9A-Fa-f]+)'")
SESSION = re.compile(r"Starting new logsession:\s*(.*)")
PARAMETER = re.compile(r"vadis_GetParameterData, EcuId:\s*(\d+), TextId:\s*(\d+), Id:\s*([0-9A-Fa-f]+)")


def load_log(path):
    with open(path, "rb") as stream:
        raw = stream.read(MAX_LOG_BYTES + 1)
    if len(raw) > MAX_LOG_BYTES:
        raise ValueError("Log exceeds the 32 MiB inspection limit. Supply a smaller log copy.")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
        encoding = "UTF-16 with BOM"
    else:
        try:
            text = raw.decode("utf-8-sig")
            encoding = "UTF-8"
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
            encoding = "Windows-1252 fallback; undecodable bytes replaced"
    if "\x00" in text:
        raise ValueError("This does not look like a supported VIDA text log.")
    result = inspect_text(text)
    result["encoding"] = encoding
    return result


def inspect_text(text):
    sessions, pending = [], {}
    recognized = 0

    def new_session(start):
        pending.clear()
        session = {"start": clean(start), "records": [], "notices": [], "parameters": [],
                   "all_request_targets": {}, "vins": [], "release": "not recorded", "identification_scripts": [],
                   "other_requests": 0, "unmatched_responses": 0, "mismatched_responses": 0}
        sessions.append(session)
        return session

    current = None
    for line_number, text_line in enumerate(text.splitlines(), 1):
        boundary = SESSION.search(text_line)
        if boundary:
            current = new_session(boundary.group(1))
            recognized += 1
            continue
        if current is not None and text_line.startswith("VIDA release:"):
            current["release"] = clean(text_line.split(":", 1)[1].strip())
        line = LINE.match(text_line)
        if not line:
            continue
        time, component, thread, level, message = line.groups()
        if current is None:
            current = new_session("header not present; date unknown")
        if component.strip() in ("DiagConnection", "CarComRepository", "DiagnosticVehCom", "SessionManager"):
            recognized += 1
        if "Running script:" in message and "ECU identification" in message:
            current["identification_scripts"].append({"line": line_number, "time": time, "text": clean(message)})
        if level in ("Warning", "Error"):
            current["notices"].append({"line": line_number, "time": time, "text": clean(message)})
        if "VIN" in message.upper() or "Vehicle identified:" in message:
            for vin in re.findall(r"\b[A-HJ-NPR-Z0-9]{17}\b", message):
                if vin not in current["vins"]:
                    current["vins"].append(vin)
        parameter = PARAMETER.search(message)
        if parameter:
            ecu, label, identifier = parameter.groups()
            current["parameters"].append({"line": line_number, "time": time, "ecu_variant": ecu,
                                          "text_id": label, "identifier": identifier.upper()})
        request = REQUEST.search(message)
        if request:
            # Any newer request on this thread supersedes the previous one,
            # including services this inspector deliberately does not interpret.
            pending.pop(thread, None)
            target, payload = request.groups()
            payload, target = payload.upper(), format(int(target, 16), "02X")
            counts = current["all_request_targets"]
            counts[target] = counts.get(target, 0) + 1
            if (target, payload) not in BODY_READS and (len(payload) != 6 or not (payload.startswith("22") or payload.startswith("1902"))):
                current["other_requests"] += 1
                continue
            row = {"line": line_number, "time": time, "thread": thread, "target": target,
                   "request": payload, "status": "no matching final reply recorded", "pending_count": 0}
            current["records"].append(row)
            pending[thread] = row
            continue
        response = RESPONSE.search(message)
        if not response:
            continue
        payload = response.group(1).upper()
        row = pending.get(thread)
        if row is None:
            current["unmatched_responses"] += 1
            continue
        request = row["request"]
        positive = positive_prefix(request) if (row["target"], request) in BODY_READS else ("62" + request[2:] if request.startswith("22") else "5902")
        negative = ("7E" if (row["target"], request) in BODY_READS else "7F") + request[:2]
        if len(payload) % 2:
            current["mismatched_responses"] += 1
            continue
        if payload == negative + "78":
            row["pending_count"] += 1
            continue
        if payload.startswith(negative) and len(payload) == 6:
            row["status"] = "negative reply recorded: NRC " + payload[-2:]
        elif payload.startswith(positive):
            row["status"] = "matching positive header recorded"
        else:
            current["mismatched_responses"] += 1
            continue
        row["response"], row["response_line"], row["response_time"] = payload, line_number, time
        pending.pop(thread, None)
        if row["status"] == "matching positive header recorded":
            target_number = int(row["target"], 16)
            try:
                validate_request(target_number, bytes.fromhex(request))
            except ValueError:
                row["decode_note"] = "No verified Workbench definition; raw evidence only."
                continue
            try:
                decoded = decode_response(target_number, bytes.fromhex(request), bytes.fromhex(payload))
                if "raw_data_hex" in decoded:
                    row["raw_parameter"] = decoded
                    row["decode_note"] = "Recorded byte shape matched; sensor units/scaling remain unverified."
                else:
                    row["decoded"] = decoded
            except ValueError as exc:
                row["decode_note"] = "Header matched, but decoding failed: " + str(exc)
    if not recognized:
        raise ValueError("No supported VIDA session/diagnostic records found. Choose the vehicle log or VIDA.log.")
    return {"sessions": sessions, "encoding": "in-memory text"}


def render_log_review(data, name="VIDA log"):
    lines = ["XC90 WORKBENCH - OFFLINE VIDA LOG INSPECTION", "File: " + clean(name),
             "Encoding: " + data.get("encoding", "unknown"),
             "Historical log evidence only. No vehicle requests, script execution, or database access.",
             "Pairing uses log-session boundaries, thread IDs and matching response headers.",
             "Raw CAN addresses/ISO-TP are NOT independently verified; missing replies are unknown.",
             "Requests from this file are never added to the live request allowlist.",
             "Session order and times are preserved as recorded; no clock correction is inferred."]
    for index, session in enumerate(data["sessions"], 1):
        lines += ["", "SESSION %d: %s" % (index, session["start"])]
        lines.extend(render_tcm_summary(session))
        records = session["records"]
        targets = sorted(set(r["target"] for r in records))
        lines.append("Read requests inspected (UDS and fixed body reads): %d; other requests skipped: %d" %
                     (len(records), session["other_requests"]))
        lines.append("Responses without an inspected request: %d; nonmatching replies: %d" %
                     (session["unmatched_responses"], session["mismatched_responses"]))
        for target in targets:
            subset = [r for r in records if r["target"] == target]
            positive = sum(r["status"] == "matching positive header recorded" for r in subset)
            decoded = sum("decoded" in r for r in subset)
            negative = sum(r["status"].startswith("negative") for r in subset)
            lines.append("Target %s (%s): %d requests | %d positive headers | %d verified-definition decodes | %d negative | %d without final match" %
                         (target, MODULES.get(int(target, 16), "module label not mapped"), len(subset), positive,
                          decoded, negative, len(subset) - positive - negative))
        if "18" not in targets:
            lines.append("TCM target 18: no inspected read request in this session; this does not establish module absence.")
        lines += ["", "Warnings/errors (%d total; first 40 shown):" % len(session["notices"])]
        for notice in session["notices"][:40]:
            lines.append("  line %d %s | %s" % (notice["line"], notice["time"], notice["text"]))
        focus = [n for n in session["notices"] if "TCM" in n["text"] or "profile" in n["text"].lower()]
        if focus:
            lines.append("TCM/profile notices (first 40; may repeat above):")
            for notice in focus[:40]:
                lines.append("  line %d %s | %s" % (notice["line"], notice["time"], notice["text"]))
        lines += ["", "Parameter selections (%d; first 100 shown):" % len(session["parameters"])]
        lines.append("These are database variant/text/identifier references, not verified units or conversion formulas.")
        for row in session["parameters"][:100]:
            lines.append("  line %d %s | ECU variant %s | text ID %s | identifier %s" %
                         (row["line"], row["time"], row["ecu_variant"], row["text_id"], row["identifier"]))
        counts = Counter((r["target"], r["request"], r["status"]) for r in records)
        lines += ["", "Request inventory (%d groups; first 200 shown):" % len(counts)]
        for (target, request, status), count in sorted(counts.items())[:200]:
            lines.append("  target %s | %s | %dx | %s" % (target, request, count, status))
        tcm = [r for r in records if r["target"] == "18"]
        lines += ["", "TCM request/reply evidence (%d; first 100 shown):" % len(tcm)]
        for row in tcm[:100]:
            lines.append("  line %d %s [thread %s] | request %s | %s" %
                         (row["line"], row["time"], row["thread"], row["request"], row["status"]))
            if "response" in row:
                lines.append("    line %d %s | response %s" % (row["response_line"], row["response_time"], row["response"]))
            if row["pending_count"]:
                lines.append("    Pending replies recorded: %d" % row["pending_count"])
            decoded = row.get("decoded", {})
            if "value" in decoded:
                lines.append("    %s: %s" % (decoded["label"], decoded["value"]))
            elif "codes" in decoded:
                lines.append("    Filter %s: %d returned code(s)" % (decoded["requested_status_mask_hex"], len(decoded["codes"])))
                for code in decoded["codes"]:
                    lines.append("      %s | raw status %s" % (code["code"], code["status_hex"]))
            if "decode_note" in row:
                lines.append("    " + row["decode_note"])
    lines += ["", "LIMITS",
              "Only this VIDA text format is supported. Legacy D2 traffic and other services are not decoded.",
              "The inspector cannot establish ATF temperature from an unlabeled identifier.",
              "Supply the matching VIDA parameter screenshot and original logs for mapping verification.",
              "Output is capped per section; keep the original file for omitted evidence and raw frames.",
              "Logs may contain vehicle identifiers, serials and local file paths."]
    return "\n".join(lines) + "\n"


def tcm_summary(session):
    """Keep classifications scoped to one recorded session, not the whole file."""
    rows = [r for r in session["records"] if r["target"] == "18"]
    total = session.get("all_request_targets", {}).get("18", len(rows))
    positive = sum(r["status"] == "matching positive header recorded" for r in rows)
    negative = sum(r["status"].startswith("negative") for r in rows)
    disabled = [n for n in session["notices"] if "access disabled for ecu 'tcm'" in n["text"].lower()]
    profile = [n for n in session["notices"] if
               "sessionmanager has not been initialized correctly" in n["text"].lower()]
    if positive:
        state = "Positive TCM reply headers recorded"
    elif negative:
        state = "Negative TCM replies recorded; the target replied"
    elif rows:
        state = "TCM reads attempted; no matching final replies recorded"
    elif total:
        state = "TCM requests recorded only for services this inspector does not decode"
    elif disabled:
        state = "TCM access disabled in VIDA; no direct TCM requests logged"
    else:
        state = "No direct TCM requests logged; communication status unknown"
    failures = [n for n in session["notices"] if "complete readout failed" in n["text"].lower()]
    conversions = [n for n in session["notices"] if "could not convert property:" in n["text"].lower()]
    specifications = [n for n in session["notices"] if "getvehcommspecification threw an exception" in n["text"].lower()]
    replies_before_failure = any(r.get("response_line", float("inf")) < n["line"]
                                for r in rows if r.get("response") for n in failures)
    return dict(state=state, total=total, inspected=len(rows), positive=positive,
                failures=failures, conversions=conversions, specifications=specifications,
                replies_before_failure=replies_before_failure,
                negative=negative, unresolved=len(rows)-positive-negative,
                disabled=disabled, profile=profile)


def render_tcm_summary(session):
    s = tcm_summary(session)
    lines = ["VIDA release from log: " + clean(session.get("release", "not recorded")),
             "TCM EVIDENCE: " + s["state"],
             "  Direct requests (all services): %d; inspected reads: %d; positive: %d; negative: %d; unresolved: %d" %
             (s["total"], s["inspected"], s["positive"], s["negative"], s["unresolved"]),
             "  Disabled-access notices: %d; incorrect-session-profile warnings: %d" %
             (len(s["disabled"]), len(s["profile"]))]
    for group in (s["disabled"], s["profile"]):
        for n in group[:3]:
            lines.append("  line %d %s | %s" % (n["line"], n["time"], n["text"]))
    lines.append("  Overall readout failures: %d; property-conversion errors: %d; communication-specification exceptions: %d" %
                 (len(s["failures"]), len(s["conversions"]), len(s["specifications"])))
    if s["replies_before_failure"]:
        lines.append("  TCM replied before an overall VIDA readout failure in this session.")
    if s["failures"]:
        lines.append("  Readout failure is separate from TCM reachability; review the software exception below.")
    for group in (s["conversions"], s["failures"], s["specifications"]):
        for n in group[:4]:
            lines.append("  line %d %s | %s" % (n["line"], n["time"], n["text"]))
    if s["failures"] or s["conversions"]:
        for n in session.get("identification_scripts", [])[:4]:
            lines.append("  Identification script, line %d %s | %s" % (n["line"], n["time"], n["text"]))
        lines.append("  Script references are evidence only. The inspector does not modify VIDA or its database.")
    if s["disabled"] and s["positive"]:
        lines.append("  Both replies and disabled-access notices occur in this session; inspect their times.")
    if s["profile"]:
        lines.append("  Profile/session initialization deserves investigation; this warning does not prove the cause.")
    lines.append("  No logged request does not establish module absence. Reply headers do not prove a fault-free module.")
    return lines
