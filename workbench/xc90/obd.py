"""Small, explicit SAE OBD-II decoder. Input is reassembled ISO15765 payload."""
import re


# pid: (label, unit, required bytes, decoder). No Volvo-specific identifiers.
PIDS = {
    0x04: ("Calculated engine load", "%", 1, lambda b: b[0] * 100 / 255),
    0x05: ("Coolant temperature", "C", 1, lambda b: b[0] - 40),
    0x06: ("Short-term fuel trim, bank 1", "%", 1, lambda b: (b[0] - 128) * 100 / 128),
    0x07: ("Long-term fuel trim, bank 1", "%", 1, lambda b: (b[0] - 128) * 100 / 128),
    0x08: ("Short-term fuel trim, bank 2", "%", 1, lambda b: (b[0] - 128) * 100 / 128),
    0x09: ("Long-term fuel trim, bank 2", "%", 1, lambda b: (b[0] - 128) * 100 / 128),
    0x0A: ("Fuel pressure (gauge)", "kPa", 1, lambda b: b[0] * 3),
    0x0B: ("Intake manifold absolute pressure", "kPa", 1, lambda b: b[0]),
    0x0C: ("Engine speed", "rpm", 2, lambda b: (b[0] * 256 + b[1]) / 4),
    0x0D: ("Vehicle speed", "km/h", 1, lambda b: b[0]),
    0x0E: ("Ignition timing advance", "deg", 1, lambda b: b[0] / 2 - 64),
    0x0F: ("Intake air temperature", "C", 1, lambda b: b[0] - 40),
    0x10: ("Mass air flow", "g/s", 2, lambda b: (b[0] * 256 + b[1]) / 100),
    0x11: ("Throttle position", "%", 1, lambda b: b[0] * 100 / 255),
    0x1F: ("Run time since engine start", "s", 2, lambda b: int.from_bytes(b[:2], "big")),
    0x21: ("Distance with MIL on", "km", 2, lambda b: int.from_bytes(b[:2], "big")),
    0x2E: ("Commanded evaporative purge", "%", 1, lambda b: b[0] * 100 / 255),
    0x2F: ("Fuel tank level", "%", 1, lambda b: b[0] * 100 / 255),
    0x30: ("Warm-ups since codes cleared", "count", 1, lambda b: b[0]),
    0x31: ("Distance since codes cleared", "km", 2, lambda b: int.from_bytes(b[:2], "big")),
    0x33: ("Barometric pressure", "kPa", 1, lambda b: b[0]),
    0x3C: ("Catalyst temperature, bank 1 sensor 1", "C", 2,
           lambda b: int.from_bytes(b[:2], "big") / 10 - 40),
    0x42: ("Control-module voltage", "V", 2, lambda b: (b[0] * 256 + b[1]) / 1000),
    0x43: ("Absolute engine load", "%", 2, lambda b: int.from_bytes(b[:2], "big") * 100 / 255),
    0x44: ("Commanded air-fuel equivalence ratio", "ratio", 2,
           lambda b: int.from_bytes(b[:2], "big") / 32768),
    0x45: ("Relative throttle position", "%", 1, lambda b: b[0] * 100 / 255),
    0x46: ("Ambient air temperature", "C", 1, lambda b: b[0] - 40),
    0x47: ("Absolute throttle position B", "%", 1, lambda b: b[0] * 100 / 255),
    0x49: ("Accelerator pedal position D", "%", 1, lambda b: b[0] * 100 / 255),
    0x4A: ("Accelerator pedal position E", "%", 1, lambda b: b[0] * 100 / 255),
    0x4C: ("Commanded throttle actuator", "%", 1, lambda b: b[0] * 100 / 255),
}

# Live groups keep individual signals responsive; snapshots always read all
# implemented PIDs advertised by the connected ECU.
LIVE_GROUPS = {
    "Engine overview": (0x0C, 0x05, 0x04, 0x0E, 0x42),
    "Fuel and trims": (0x0C, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x44),
    "Air and throttle": (0x0C, 0x0B, 0x10, 0x11, 0x45, 0x49, 0x4C),
    "Temperatures": (0x05, 0x0F, 0x46, 0x3C),
    "All supported": tuple(sorted(PIDS)),
}

ALLOWED = frozenset([bytes([1, p]) for p in PIDS] +
                    [b"\x01\x00", b"\x01\x20", b"\x01\x40", b"\x01\x01",
                     b"\x03", b"\x07", b"\x09\x02"])


def validate_request(payload):
    if not isinstance(payload, bytes) or payload not in ALLOWED:
        raise ValueError("Request is outside this version's read-only OBD allowlist.")


def matches(request, response):
    if not response:
        return False
    if response[0] == 0x7F:
        return len(response) >= 3 and response[1] == request[0]
    return (response[0] == request[0] + 0x40 and
            (len(request) == 1 or (len(response) >= 2 and response[1] == request[1])))


def checked(response, prefix, minimum):
    if response and response[0] == 0x7F:
        code = response[2] if len(response) > 2 else 0
        raise ValueError("ECU rejected request (negative response 0x%02X)." % code)
    if not response.startswith(prefix) or len(response) < minimum:
        raise ValueError("Truncated or unexpected diagnostic response: " + response.hex(" "))


def supported_pids(response, base=0):
    checked(response, bytes([0x41, base]), 6)
    bitmap = int.from_bytes(response[2:6], "big")
    return {base + i for i in range(1, 33) if bitmap & (1 << (32 - i))}


def decode_pid(pid, response):
    label, unit, count, decoder = PIDS[pid]
    checked(response, bytes([0x41, pid]), 2 + count)
    return {"pid": "%02X" % pid, "name": label, "value": round(decoder(response[2:]), 3),
            "unit": unit}


def decode_monitor(response):
    checked(response, b"\x41\x01", 6)
    return {"mil_on": bool(response[2] & 0x80), "reported_dtc_count": response[2] & 0x7F,
            "readiness_bytes": response[3:6].hex(" ")}


def decode_dtcs(response, mode=3):
    # CAN adds a DTC count immediately after the service byte. Do not use
    # the K-line/J1850 layout here. J2534 has already removed ISO-TP framing.
    if mode not in (3, 7):
        raise ValueError("Only stored and pending codes are implemented.")
    checked(response, bytes([mode + 0x40]), 2)
    count = response[1]
    if len(response) < 2 + count * 2:
        raise ValueError("Truncated DTC list; cannot report a clean scan.")
    if any(response[2 + count * 2:]):
        raise ValueError("DTC count disagrees with nonzero trailing data.")
    result = []
    for offset in range(2, 2 + count * 2, 2):
        a, b = response[offset:offset + 2]
        if a == b == 0:
            raise ValueError("ECU reported an empty DTC inside its counted list.")
        result.append("%s%X%X%02X" % ("PCBU"[a >> 6], (a >> 4) & 3, a & 15, b))
    return result


def decode_vin(response):
    checked(response, b"\x49\x02\x01", 20)
    vin = response[3:20].decode("ascii", errors="strict")
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
        raise ValueError("VIN response does not contain 17 valid VIN characters.")
    return vin
