"""Experimental Volvo read-only requests and conservative single-frame decoding.

Reference framing was observed on P1 vehicles, not this XC90. Module labels
are candidates, never an assertion of discovery. Multi-frame data is retained
as evidence only: no guessed length or termination rules.
"""
TARGETS = {"CEM candidate (50)": 0x50, "ECM candidate (11)": 0x11,
           "ECM candidate (7A)": 0x7A}
OPERATIONS = {"Fault-code list": (0xAE, 0x1B), "Identity block": (0xB9, 0xFB)}
REQUEST_ID = 0x000FFFFE


def request_frame(target, operation):
    if target not in TARGETS.values() or operation not in OPERATIONS:
        raise ValueError("Only the bundled candidate targets and two read operations are allowed.")
    service, identifier = OPERATIONS[operation]
    return bytes([0xCB, target, service, identifier, 0, 0, 0, 0])


def validate_frame(target, operation, frame):
    if frame != request_frame(target, operation):
        raise ValueError("Volvo request is outside the fixed read-only allowlist.")


def decode_capture(target, operation, frames, truncated=False):
    service, identifier = OPERATIONS[operation]
    result = {"target": "%02X" % target, "operation": operation,
              "validation": "experimental; not verified on this XC90",
              "status": "no matching response; unknown", "codes": None,
              "identity_hex": None, "frames": frames, "capture_truncated": truncated}
    matches, multi, rejected = [], False, False
    for row in frames:
        data = bytes.fromhex(row["data"])
        if len(data) < 4 or data[1] != target:
            continue
        if data[2] == 0x7F and data[3] == service:
            rejected = True
        if data[2:4] != bytes([service + 0x40, identifier]):
            continue
        if not 0xCB <= data[0] <= 0xCF:
            multi = True
            continue
        end = 1 + data[0] - 0xC8
        if end > len(data):
            multi = True
            continue
        matches.append((row["can_id"], data[4:end]))
    # Never turn a partial, mixed-source or ambiguous capture into a clean scan.
    if truncated or multi:
        result["status"] = "incomplete / multi-frame response; raw capture only"
    elif (rejected and matches) or len(set(matches)) > 1:
        result["status"] = "conflicting responses; raw capture only"
    elif matches:
        body = matches[0][1]
        result["response_can_id"] = matches[0][0]
        if operation == "Identity block":
            result["identity_hex"] = body.hex(" ")
            result["status"] = "single-frame identity payload; fields not interpreted"
        elif len(body) >= 2 and len(body) % 2 == 0 and body[-2:] == b"\x00\x00":
            words = [body[i:i+2] for i in range(0, len(body), 2)]
            if b"\x00\x00" in words[:-1]:
                result["status"] = "malformed code list; unknown"
            else:
                result["codes"] = [w.hex().upper() for w in words[:-1]]
                result["status"] = "complete single-frame code list (experimental)"
        else:
            result["status"] = "unterminated or malformed code list; unknown"
    elif rejected:
        result["status"] = "negative response; operation not completed"
    return result
