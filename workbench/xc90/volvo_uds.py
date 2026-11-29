"""Fixed read requests observed in this XC90's supplied VIDA recording.

This is not a general UDS command interface or a VIDA log replay engine.
Identity lengths are specific to the recorded ECU variants.
"""
from .fault_catalog import format_codes
from .tcm_parameters import RAW_DIDS, RAW_OPERATIONS, raw_result

TARGETS = {"ECM (10)": 0x10, "CEM (50)": 0x50, "TCM (18)": 0x18, "BCM (01)": 0x01,
           "DEM (1A)": 0x1A, "Target 32 (name unverified)": 0x32}
MODULES = {0x10: "ECM", 0x50: "CEM", 0x18: "TCM", 0x01: "BCM", 0x1A: "DEM", 0x32: "Target 32"}
OPERATIONS = ("Identification", "ECM fault codes", "ECM broader faults")
FAULT_READS = {
    (0x10, "ECM fault codes"): bytes.fromhex("19 02 0C"),
    (0x10, "ECM broader faults"): bytes.fromhex("19 02 2E"),
    (0x18, "TCM fault codes"): bytes.fromhex("19 02 20"),
    (0x01, "BCM fault codes"): bytes.fromhex("19 02 20"),
    (0x1A, "DEM fault codes"): bytes.fromhex("19 02 20"),
    (0x32, "Target 32 fault codes"): bytes.fromhex("19 02 20"),
}


def operations_for(target):
    if target not in MODULES:
        raise ValueError("Unsupported Volvo target.")
    return ("Identification",) + tuple(op for t, op in FAULT_READS if t == target) + (tuple(RAW_OPERATIONS) if target == 0x18 else ())


def validation_for(target, operation):
    if target in (0x01, 0x1A, 0x32) and (target, operation) in FAULT_READS:
        return "fault read verified in user-supplied 0.1.18 car test; current result is independent"
    if target == 0x18 and operation in RAW_OPERATIONS:
        return "raw reads verified in car tests; D904 temperature is derived separately for matched TCM software"
    if target in (0x01, 0x1A, 0x32) and operation == "Identification":
        return "identity reads verified in user-supplied 0.1.13 car test; current result is independent"
    if target in (0x10, 0x50, 0x18) and operation in operations_for(target):
        return "operation verified in user-supplied 0.1.6 car test; this result reflects the current read"
    return "operation not covered by the recorded hardware validation"

IDENTITY = {
    0xF110: ("Diagnostic identifier", 24),
    0xF191: ("Hardware identifier", 24),
    0xF18C: ("Serial number", 16),
    0xF188: ("Software identifier", 24),
}
DTC_REQUEST = bytes.fromhex("19 02 0C")


def validate_request(target, payload):
    if target not in TARGETS.values() or not isinstance(payload, bytes):
        raise ValueError("Unsupported Volvo target or request type.")
    if len(payload) == 3 and payload[0] == 0x22 and int.from_bytes(payload[1:], "big") in IDENTITY:
        return
    if target == 0x18 and len(payload) == 3 and payload[0] == 0x22 and int.from_bytes(payload[1:], "big") in RAW_DIDS:
        return
    if any(t == target and payload == req for (t, _), req in FAULT_READS.items()):
        return
    raise ValueError("Only fixed recorded identity, supported module fault reads and TCM raw parameter reads are allowed.")


def requests_for(target, operation):
    if target not in TARGETS.values():
        raise ValueError("Unsupported Volvo target.")
    if operation == "Identification":
        return [b"\x22" + did.to_bytes(2, "big") for did in IDENTITY]
    if target == 0x18 and operation in RAW_OPERATIONS:
        return [b"\x22" + did.to_bytes(2, "big") for did in RAW_OPERATIONS[operation]]
    if (target, operation) in FAULT_READS:
        return [FAULT_READS[(target, operation)]]
    raise ValueError("Operation is not supported for the selected module.")


def matches(request, response):
    if len(response) == 3 and response[:2] == bytes([0x7F, request[0]]):
        return True
    prefix = b"\x62" + request[1:] if request[0] == 0x22 else b"\x59\x02"
    return response.startswith(prefix)


def decode_response(target, request, response):
    validate_request(target, request)
    if not matches(request, response):
        raise ValueError("Reply does not match the complete request identifier.")
    if response[0] == 0x7F:
        raise ValueError("ECU negative response: NRC %02X; result unknown." % response[2])
    if request[0] == 0x22:
        did = int.from_bytes(request[1:], "big")
        if target == 0x18 and did in RAW_DIDS:
            return raw_result(target, request, response)
        label, size = IDENTITY[did]
        body = response[3:]
        if len(body) != size:
            raise ValueError("Identity length differs from the recorded %d-byte field." % size)
        body = body.rstrip(b"\x00")
        if not body.strip() or any(c < 32 or c > 126 for c in body):
            raise ValueError("Identity is empty or contains non-ASCII/padding data.")
        return {"did": "%04X" % did, "label": label, "value": body.decode("ascii").strip()}
    if len(response) < 3 or (len(response) - 3) % 4:
        raise ValueError("Incomplete fault-code record; result unknown.")
    codes = []
    for offset in range(3, len(response), 4):
        a, b, subtype, status = response[offset:offset + 4]
        base = "%s%d%X%02X" % ("PCBU"[a >> 6], (a >> 4) & 3, a & 15, b)
        codes.append({"code": MODULES[target] + "-" + base + "%02X" % subtype,
                      "base_code": base, "failure_type_hex": "%02X" % subtype,
                      "raw_dtc_hex": response[offset:offset + 3].hex().upper(),
                      "status_hex": "%02X" % status})
    return {"codes": codes, "requested_status_mask_hex": "%02X" % request[2],
            "status_availability_mask_hex": "%02X" % response[2],
            "scope": "%s faults returned for status mask %02X; not an all-status or all-module scan" % (MODULES[target], request[2])}


def format_result(row):
    """Readable view; exports retain exact request/reply bytes and status fields."""
    lines = ["%s — %s [%s]" % (row["module"], row["operation"], row["source"]),
             row["status"]]
    if row.get("capture_note"):
        lines.append("User note (not measured): " + row["capture_note"])
    for item in row["responses"]:
        if item["status"] == "raw reply captured":
            lines.append("DID %s | raw bytes: %s | %s" % (item["did"], item["raw_data_hex"], item["interpretation"]))
        elif item["status"] != "decoded":
            lines.append("%s: %s" % (item["request"], item.get("detail", item["status"])))
        elif "value" in item:
            lines.append("%s (%s): %s" % (item["label"], item["did"], item["value"]))
        else:
            lines.append(item["scope"])
            lines.extend(format_codes(item["codes"]))
            if not item["codes"]:
                lines.append("No codes returned for this status mask.")
    lines.append("Exact requests, replies and timing are included in Export JSON.")
    return "\n".join(lines)
