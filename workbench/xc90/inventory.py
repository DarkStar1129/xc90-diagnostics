"""Summarize identity reads without treating no reply as physical absence."""


def inventory_row(operation):
    responses = operation.get("responses", [])
    fields = {r["did"]: r["value"] for r in responses
              if r.get("status") == "decoded" and "did" in r and "value" in r}
    replied = any(r.get("response") for r in responses)
    if len(fields) == 4:
        status = "Identified (4/4)"
    elif fields:
        status = "Partial identity (%d/4)" % len(fields)
    elif replied:
        status = "Reply received; identity unknown"
    elif "stopped" in operation.get("status", ""):
        status = "Not completed; stopped"
    elif "transport error" in operation.get("status", ""):
        status = "Transport error; presence unknown"
    else:
        status = "No reply; presence unknown"
    # Historical database warning is distinct from a current transport result.
    part = " ".join(str(fields.get("F110", "")).split())
    variant = ("historical VIDA lookup warning" if part in ("31327408 A", "31394163 AA")
               else "database recognition not assessed")
    return {"display_module": "SAS (VIDA evidence)" if str(operation["target"]).upper() in ("32", "0X32") else operation["module"], "variant_evidence": variant, "module": operation["module"], "target": operation["target"],
            "status": status, "fields": fields, "time_utc": operation.get("time_utc"),
            "source": operation.get("source", "unknown"),
            "validation": operation.get("validation", "unknown"),
            "operation_status": operation.get("status", "unknown")}
