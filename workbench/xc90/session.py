"""Transport-independent session with per-responder results and explicit gaps."""
import csv
import json
import math
import platform
import struct
import time
from collections import deque
from datetime import datetime, timezone

from . import VERSION, volvo_uds
from .polling import AdaptivePoller
from .recording import DeadlineStop, selected_pids, settings
from .volvo import request_frame, decode_capture
from .obd import (PIDS, validate_request, supported_pids, decode_pid,
                  decode_dtcs, decode_monitor, decode_vin)


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Simulator:
    service_capabilities=frozenset()
    source = "simulation"

    def __init__(self, trace=None):
        self.trace = trace or (lambda *args: None)
        self.opened = False
        self.started = time.monotonic()

    def open(self):
        self.opened = True
        return {"firmware": "SIMULATED", "driver": "No DLL loaded", "api": "simulation",
                "voltage": 13.9, "protocol": "Simulated standard OBD", "baud": 500000}

    def voltage(self):
        return 13.9 if self.opened else None

    def close(self):
        self.opened = False
        return []

    def request(self, payload, timeout=1.0):
        validate_request(payload)
        if not self.opened:
            raise RuntimeError("Simulator is not open.")
        self.trace("TX", "7DF", payload.hex(" "))
        if payload == b"\x03":
            data = bytes.fromhex("43 02 03 01 01 71")
        elif payload == b"\x07":
            data = bytes.fromhex("47 00")
        elif payload == b"\x09\x02":
            data = b"\x49\x02\x01TEST1234567890123"
        elif payload == b"\x01\x01":
            data = bytes.fromhex("41 01 82 07 65 00")
        elif payload[1] in (0, 0x20, 0x40):
            base, bitmap = payload[1], 0
            for pid in set(PIDS) | {1, 0x20, 0x40}:
                if base < pid <= base + 32:
                    bitmap |= 1 << (32 - (pid - base))
            data = bytes([0x41, base]) + bitmap.to_bytes(4, "big")
        else:
            rpm = int((800 + 30 * math.sin(time.monotonic() - self.started)) * 4)
            values = {4: bytes([24]), 5: bytes([128]), 6: bytes([134]), 7: bytes([140]),
                      8: bytes([130]), 9: bytes([133]), 0x0B: bytes([34]),
                      0x0C: rpm.to_bytes(2, "big"), 0x0D: bytes([0]), 0x0F: bytes([65]),
                      0x10: (410).to_bytes(2, "big"), 0x11: bytes([12]),
                      0x42: (13900).to_bytes(2, "big")}
            values.update({0x0A: bytes([100]), 0x0E: bytes([148]),
                           0x1F: (240).to_bytes(2, "big"), 0x21: b"\x00\x00",
                           0x2E: bytes([51]), 0x2F: bytes([153]), 0x30: bytes([12]),
                           0x31: (600).to_bytes(2, "big"), 0x33: bytes([100]),
                           0x3C: (4400).to_bytes(2, "big"), 0x43: b"\x00\x80",
                           0x44: b"\x80\x00", 0x45: bytes([5]), 0x46: bytes([60]),
                           0x47: bytes([32]), 0x49: bytes([20]), 0x4A: bytes([22]),
                           0x4C: bytes([16])})
            data = bytes([0x41, payload[1]]) + values[payload[1]]
        self.trace("RX", "7E8", data.hex(" "))
        return {0x7E8: data}

    def uds_request(self, target, payload, timeout=5.0, stop=None):
        volvo_uds.validate_request(target, payload)
        if not self.opened:
            raise RuntimeError("Simulator is not open.")
        if stop is not None and stop.is_set():
            return {}
        request_id, response_id = 0x18DA00F1 | (target << 8), 0x18DAF100 | target
        self.trace("TX_SIM", "%X" % request_id, payload.hex(" "))
        if payload[0] == 0x22:
            did = int.from_bytes(payload[1:], "big")
            if target == 0x18 and did in volvo_uds.RAW_DIDS:
                response = b"\x62" + payload[1:] + bytes([0x55]) * volvo_uds.RAW_DIDS[did]
            else:
                length = volvo_uds.IDENTITY[did][1]
                value = ("SIM-%02X-%04X" % (target, did)).encode("ascii")
                response = b"\x62" + payload[1:] + value.ljust(length, b"\x00")
        else:
            response = bytes([0x59, 0x02, 0xFF if target == 0x18 else 0xFE,
                              0x01, 0x23, 0x45, payload[2]])
        self.trace("RX_SIM", "%X" % response_id, response.hex(" "))
        return {response_id: response}

    def volvo_capture(self, target, operation, stop=None):
        frame = request_frame(target, operation)
        if not self.opened:
            raise RuntimeError("Simulator is not open.")
        self.trace("VOLVO_TX_SIM", "000FFFFE", frame.hex(" "))
        if operation == "Fault-code list":
            # Fictional nonempty response, not one of the user's historical codes.
            data = bytes([0xCF, target, 0xEE, 0x1B, 0x12, 0x34, 0, 0])
        else:
            data = bytes([0xCD, target, 0xF9, 0xFB, 0x53, 0x49, 0, 0])
        return {"frames": [{"can_id": "00400003", "data": data.hex(" ")}],
                "truncated": False, "stopped": bool(stop and stop.is_set()),
                "protocol": "SIMULATED raw Volvo CAN", "obd_restored": True}


class Session:
    def __init__(self, transport, adapter_name="", event=None, clock=None):
        self.transport = transport
        self.event = event or (lambda kind, item: None)
        self.source = transport.source
        self.adapter_name = adapter_name
        self.started = stamp()
        self.clock = clock or time.monotonic
        self.monotonic_started = self.clock()
        self.recordings = deque(maxlen=100)
        self.recording_count = 0
        self.active_recording = None
        self.sample_gaps = deque(maxlen=20000)
        self.gap_count = self.observation_sequence = 0
        self.info = {}
        self.poller = None
        self.polling_summary = {"mode": "not started"}
        self.body_checks = deque(maxlen=20)
        self.volvo_results = deque(maxlen=30)
        self.volvo_operation_count = 0
        self.tcm_recordings = deque(maxlen=5)
        self.tcm_recording_count = 0
        self.active_tcm_recording = None
        self.diagnostic_checks = deque(maxlen=10)
        self.module_scans = deque(maxlen=10)
        self.voltage_samples = deque(maxlen=2000)
        self.voltage_sample_count = 0
        self.freshness = {}
        self.supported = {}
        self.codes = {}
        self.monitors = {}
        self.vins = {}
        self.readings = {}
        self.samples = deque(maxlen=20000)
        self.trace_rows = deque(maxlen=20000)
        self.issues = deque(maxlen=1000)
        self.trace_count = self.sample_count = 0
        self.transport.trace = self.trace

    def trace(self, direction, address, payload):
        row = {"time_utc": stamp(), "direction": direction, "address": address, "payload": payload}
        self.trace_rows.append(row)
        self.trace_count += 1
        self.event("trace", row)

    def issue(self, operation, text):
        row = {"time_utc": stamp(), "operation": operation, "detail": text}
        self.issues.append(row)
        self.event("issue", row)

    def open(self):
        self.info = self.transport.open()
        return self.info

    def close(self):
        return self.transport.close()

    def get(self, payload, label, timeout=1.0):
        result = self.transport.request(payload, timeout=timeout)
        if not result:
            self.issue(label, "No matching response. This does not mean no faults.")
        return result

    def discover(self):
        self.supported = {}
        for base in (0, 0x20, 0x40):
            if base and not any(base in values for values in self.supported.values()):
                break
            responses = self.get(bytes([1, base]), "Supported PIDs %02X" % base)
            for address, data in responses.items():
                try:
                    decoded = supported_pids(data, base)
                    self.supported.setdefault(address, set()).update(decoded)
                except ValueError as exc:
                    self.issue("Supported PIDs / %03X" % address, str(exc))
        return {"%03X" % address: ["%02X" % pid for pid in sorted(values)]
                for address, values in self.supported.items()}

    def read_vin(self):
        self.vins = {}
        for address, data in self.get(b"\x09\x02", "VIN", timeout=3).items():
            try:
                self.vins["%03X" % address] = decode_vin(data)
            except (ValueError, UnicodeError) as exc:
                self.issue("VIN / %03X" % address, str(exc))
        return dict(self.vins)

    def scan_codes(self):
        # Replace previous scan; stale 'no codes' results are never reused.
        self.codes, self.monitors = {}, {}
        for mode, label in ((3, "stored"), (7, "pending")):
            for address, data in self.get(bytes([mode]), label + " codes", timeout=2).items():
                key = "%03X/%s" % (address, label)
                try:
                    self.codes[key] = {"address": "%03X" % address, "kind": label,
                                       "codes": decode_dtcs(data, mode), "status": "response received",
                                       "time_utc": stamp()}
                except ValueError as exc:
                    self.codes[key] = {"address": "%03X" % address, "kind": label,
                                       "codes": [], "status": "invalid response", "time_utc": stamp()}
                    self.issue(label + " / %03X" % address, str(exc))
        for address, data in self.get(b"\x01\x01", "MIL / monitor status").items():
            try:
                self.monitors["%03X" % address] = decode_monitor(data)
            except ValueError as exc:
                self.issue("Monitor / %03X" % address, str(exc))
        return {"codes": dict(self.codes), "monitors": dict(self.monitors)}

    def snapshot(self, pids=None, stop=None, timeout=1.0, recovery_probe=False):
        selected = sorted(PIDS) if pids is None else list(pids)
        if recovery_probe and selected != [0x0C, 0x42]:
            raise ValueError("Recovery probe is limited to RPM and voltage.")
        collected = []
        for pid in selected:
            if stop is not None and stop.is_set():
                break
            responders = {addr for addr, values in self.supported.items() if pid in values}
            if not responders and not recovery_probe:
                continue
            rows = self.get(bytes([1, pid]), PIDS[pid][0], timeout=timeout)
            valid = set()
            for address, data in rows.items():
                try:
                    row = dict(decode_pid(pid, data), address="%03X" % address,
                               time_utc=stamp(), source=self.source)
                    row.update(self.observation_metadata())
                    valid.add(address)
                    self.freshness[(address, pid)] = time.monotonic()
                    self.readings[(address, pid)] = row
                    self.samples.append(row)
                    self.sample_count += 1
                    collected.append(row)
                    self.event("reading", row)
                except ValueError as exc:
                    self.issue(PIDS[pid][0] + " / %03X" % address, str(exc))
            for address in responders - valid:
                # A previously valid number must not masquerade as a fresh reading.
                row = {"pid": "%02X" % pid, "name": PIDS[pid][0], "value": None,
                       "unit": PIDS[pid][1], "address": "%03X" % address,
                       "time_utc": stamp(), "source": self.source, "status": "no valid response"}
                row.update(self.observation_metadata())
                self.sample_gaps.append(row)
                self.gap_count += 1
                self.readings[(address, pid)] = row
                self.event("reading", row)
        return collected

    def observation_metadata(self):
        self.observation_sequence += 1
        return {"elapsed_s": round(self.clock() - self.monotonic_started, 6),
                "recording_id": self.active_recording["id"] if self.active_recording else None,
                "sequence": self.observation_sequence}

    def live(self, pids, stop, adaptive=True, duration=None, notes=None):
        selected = selected_pids(pids, self.supported)
        duration, notes = settings(duration, notes)
        started = self.clock()
        limit = DeadlineStop(stop, None if duration is None else started + duration, self.clock)
        self.recording_count += 1
        record = {"id": self.recording_count, "source": self.source, "started_utc": stamp(),
                  "started_elapsed_s": round(started - self.monotonic_started, 6),
                  "requested_duration_s": duration, "selected_pids": ["%02X" % p for p in selected],
                  "mode": "adaptive" if adaptive else "fixed sweep", "conditions": notes,
                  "status": "recording", "sample_count": 0, "gap_count": 0}
        self.recordings.append(record)
        self.active_recording = record
        samples_before, gaps_before = self.sample_count, self.gap_count
        self.poller = AdaptivePoller(selected, self.clock) if adaptive else None
        self.polling_summary = {"mode": "adaptive" if adaptive else "fixed sweep", "running": True}
        try:
            while not limit.is_set():
                if not adaptive:
                    self.snapshot(selected, limit)
                    if limit.wait(0.5):
                        break
                    continue
                pid, wait = self.poller.next_due()
                if pid is None:
                    limit.wait(max(0.01, wait))
                    continue
                request_started = self.clock()
                rows = self.snapshot([pid], limit, timeout=self.poller.timeout(pid))
                if limit.is_set() and not rows:
                    break
                expected = {addr for addr, supported in self.supported.items() if pid in supported}
                actual = {int(row["address"], 16) for row in rows}
                self.poller.record(pid, bool(expected) and expected.issubset(actual), self.clock() - request_started)
                # Bound bus traffic and make Stop responsive even with immediate replies.
                limit.wait(0.02)
            record["status"] = "stopped by user" if stop.is_set() else "duration reached"
        except Exception as exc:
            record.update(status="error; partial recording", error=str(exc))
            raise
        finally:
            if self.poller:
                self.poller.finish()
                self.polling_summary = self.poller.report()
            self.polling_summary["running"] = False
            record.update(finished_utc=stamp(), actual_duration_s=round(self.clock() - started, 6),
                          sample_count=self.sample_count - samples_before,
                          gap_count=self.gap_count - gaps_before, polling=dict(self.polling_summary))
            self.active_recording = None
        return record

    def read_volvo_uds(self, target, operation, stop=None, capture_note=""):
        if not isinstance(capture_note, str) or len(capture_note) > 240:
            raise ValueError("Capture note must be text, at most 240 characters.")
        requests = volvo_uds.requests_for(target, operation)
        row = {"module": volvo_uds.MODULES[target],
               "target": "%02X" % target, "operation": operation,
               "protocol": "ISO15765 / 29-bit / 500000",
               "time_utc": stamp(), "source": self.source,
               "status": "request started", "responses": [],
               "validation": volvo_uds.validation_for(target, operation), "capture_note": capture_note}
        self.volvo_operation_count += 1
        row["operation_sequence"] = self.volvo_operation_count
        self.volvo_results.append(row)
        if target == 0x18 and operation == "Identification":
            # Keep the latest identity attempt outside the bounded operation ring.
            # A failed new attempt supersedes the old one as well.
            self.tcm_identity = row
        try:
            for request in requests:
                if stop is not None and stop.is_set():
                    row["status"] = "stopped; partial results"
                    return row
                item = {"request": request.hex(" "), "time_utc": stamp(),
                        "status": "request started", "response": None}
                row["responses"].append(item)
                started = time.monotonic()
                replies = self.transport.uds_request(target, request, timeout=5.0, stop=stop)
                item["elapsed_ms"] = round((time.monotonic() - started) * 1000, 1)
                response = replies.get(0x18DAF100 | target)
                if stop is not None and stop.is_set():
                    item.update(status="stopped; unknown")
                    row["status"] = "stopped; partial results"
                    return row
                if response is None:
                    item.update(status="no response; unknown")
                    self.issue("Volvo " + row["module"], "No matching reply for " + item["request"])
                    continue
                item["response"] = response.hex(" ")
                item["response_id"] = "%X" % (0x18DAF100 | target)
                try:
                    decoded = volvo_uds.decode_response(target, request, response)
                    item.update(decoded, status="raw reply captured" if "raw_data_hex" in decoded else "decoded")
                except ValueError as exc:
                    item.update(status="invalid or negative reply; unknown", detail=str(exc))
                    self.issue("Volvo " + row["module"], str(exc))
            row["status"] = ("read complete" if all(x["status"] in ("decoded", "raw reply captured") for x in row["responses"])
                             else "incomplete; one or more results unknown")
            return row
        except Exception as exc:
            if row["responses"] and row["responses"][-1]["status"] == "request started":
                row["responses"][-1].update(status="transport error; unknown", detail=str(exc))
            row.update(status="transport error; unknown", error=str(exc))
            raise

    def record_tcm(self, operation, duration, pause, note, stop):
        from .tcm_recording import settings as tcm_settings
        operation, duration, pause, note = tcm_settings(operation, duration, pause, note)
        started = self.clock()
        limit = DeadlineStop(stop, started + duration, self.clock)
        self.tcm_recording_count += 1
        record = {"id": self.tcm_recording_count, "source": self.source,
                  "started_utc": stamp(), "operation": operation, "capture_note": note,
                  "requested_duration_s": duration, "pause_after_sweep_s": pause,
                  "status": "recording", "captures": [], "attempt_count": 0,
                  "valid_raw_count": 0, "unknown_count": 0}
        self.tcm_recordings.append(record)
        self.active_tcm_recording = record
        try:
            while not limit.is_set():
                before = self.volvo_operation_count
                sweep_started = self.clock()
                try:
                    self.read_volvo_uds(0x18, operation, limit, note)
                finally:
                    if self.volvo_operation_count > before:
                        capture = self.volvo_results[-1]
                        capture["tcm_recording_id"] = record["id"]
                        capture["recording_elapsed_s"] = round(sweep_started - started, 6)
                        record["captures"].append(capture)
                        record["attempt_count"] += len(capture["responses"])
                        record["valid_raw_count"] += sum(r["status"] == "raw reply captured" for r in capture["responses"])
                        record["unknown_count"] = record["attempt_count"] - record["valid_raw_count"]
                        self.event("tcm_capture", capture)
                if limit.wait(pause):
                    break
            record["status"] = "stopped by user" if stop.is_set() else "duration reached"
        except Exception as exc:
            record.update(status="error; partial recording", error=str(exc))
            raise
        finally:
            record.update(finished_utc=stamp(), actual_duration_s=round(self.clock()-started, 6))
            self.active_tcm_recording = None
        return record

    def sample_adapter_voltage(self):
        """Call only on the serial driver worker. No vehicle diagnostic request."""
        row = {"time_utc": stamp(), "source": self.source, "value": None,
               "measurement": "adapter supply", "unit": "V", "status": "unavailable"}
        try:
            value = self.transport.voltage()
            if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 < value <= 60:
                row.update(value=value, status="sampled")
        except Exception as exc:
            row["detail"] = str(exc)
        self.voltage_samples.append(row)
        self.voltage_sample_count += 1
        return row

    def scan_modules(self, stop=None):
        from .inventory import inventory_row
        result = {"time_utc": stamp(), "source": self.source, "status": "running", "modules": []}
        self.module_scans.append(result)
        try:
            for target in volvo_uds.MODULES:
                if stop is not None and stop.is_set():
                    result["modules"].append({"target": "%02X" % target, "module": volvo_uds.MODULES[target],
                                              "status": "not checked; stopped", "fields": {}})
                    continue
                self.event("progress", "Identifying " + volvo_uds.MODULES[target])
                try:
                    read = self.read_volvo_uds(target, "Identification", stop)
                except Exception:
                    # read_volvo_uds retains its partial operation before raising.
                    item = inventory_row(self.volvo_results[-1])
                    result["modules"].append(item)
                    self.event("module", item)
                    raise
                item = inventory_row(read)
                result["modules"].append(item)
                self.event("module", item)
            result["status"] = "stopped; partial scan" if stop is not None and stop.is_set() else "scan finished; check individual results"
            return result
        except Exception as exc:
            result.update(status="transport error; partial scan", error=str(exc))
            checked = {item["target"] for item in result["modules"]}
            for target, module in volvo_uds.MODULES.items():
                if "%02X" % target not in checked:
                    item = {"target": "%02X" % target, "module": module,
                            "status": "not checked; scan aborted", "fields": {}}
                    result["modules"].append(item)
                    self.event("module", item)
            raise

    def diagnostic_check(self, stop=None):
        """One serialized, bounded check. A failed baseline prevents further reads."""
        result = {"time_utc": stamp(), "source": self.source,
                  "status": "running", "steps": [], "obd_after_verified": False}
        self.diagnostic_checks.append(result)
        plan = [(0x10, "Identification"), (0x50, "Identification"),
                (0x18, "Identification"), (0x18, "TCM fault codes"),
                (0x10, "ECM fault codes"), (0x10, "ECM broader faults")]

        def stopped():
            if stop is not None and stop.is_set():
                result["status"] = "stopped; check incomplete"
                return True
            return False

        def engine_check(label):
            step = {"kind": "engine", "label": label, "time_utc": stamp(),
                    "status": "running", "readings": []}
            result["steps"].append(step)
            # This XC90 advertised both PIDs in every supplied hardware report.
            expected = {(a, pid) for a, supported in self.supported.items()
                        for pid in (0x0C, 0x42) if pid in supported}
            self.event("progress", label)
            rows = self.snapshot([0x0C, 0x42], stop=stop)
            step["readings"] = rows
            actual = {(int(x["address"], 16), int(x["pid"], 16)) for x in rows}
            passed = (bool(expected) and {p for _, p in expected} == {0x0C, 0x42}
                      and expected.issubset(actual))
            step["status"] = "passed" if passed else "incomplete; OBD replies not verified"
            return passed

        try:
            if stopped():
                return result
            baseline = engine_check("Engine baseline: RPM and module voltage")
            if stopped():
                return result
            if not baseline:
                result["status"] = "baseline failed; module checks not attempted"
                return result
            tcm_identified = False
            for target, operation in plan:
                if stopped():
                    return result
                if target == 0x18 and operation == "TCM fault codes" and not tcm_identified:
                    result["steps"].append({"kind": "skipped", "module": "TCM",
                        "operation": operation, "status": "skipped; no decoded TCM identity"})
                    continue
                self.event("progress", volvo_uds.MODULES[target] + ": " + operation)
                step = {"kind": "volvo", "module": volvo_uds.MODULES[target],
                        "operation": operation, "status": "running"}
                result["steps"].append(step)
                row = self.read_volvo_uds(target, operation, stop)
                step.update(status=row["status"], result=row)
                if target == 0x18 and operation == "Identification":
                    tcm_identified = any(x["status"] == "decoded" for x in row["responses"])
            if stopped():
                return result
            result["obd_after_verified"] = engine_check("Engine after module reads: RPM and module voltage")
            if stopped():
                return result
            all_modules = all(x["kind"] == "volvo" and x["status"] == "read complete"
                              for x in result["steps"][1:-1])
            result["status"] = ("complete; all checks passed" if all_modules and result["obd_after_verified"]
                                else "complete with unknown or failed checks; see steps")
            return result
        except Exception as exc:
            if result["steps"] and result["steps"][-1]["status"] == "running":
                result["steps"][-1].update(status="transport error; unknown", error=str(exc))
            result.update(status="transport error; check incomplete", error=str(exc))
            raise
        finally:
            result["finished_utc"] = stamp()

    def check_cem(self, stop=None, request="A66C4101", note="", target="40", conditions=None):
        from .body_live import capture
        from .capture_conditions import normalize
        conditions = normalize(conditions)
        if not ((target=='40' and request in ('A66C4101','A61A0401')) or (target in ('40','29','47','46','6D') and request=='AE1B')):
            raise ValueError('Unsupported CEM request.')
        row = dict(time_utc=stamp(), source=self.source, status='not started',
                   obd_after_verified=False, request=request, target=target, capture_note=str(note)[:240],
                   validation=('6C41 read/recovery passed supplied 0.1.21 car test' if request=='A66C4101' else '1A04 passed supplied 0.1.22 car test' if request=='A61A0401' else 'AE1B capture/recovery passed supplied 0.1.23 car tests; narrow reply decoder replay-tested'),
                   meaning=('Body fault read; status/counters undecoded' if request=='AE1B' else 'Raw CEM block only; no individual key flags decoded'))
        row["reported_conditions"] = conditions
        self.body_checks.append(row)
        try:
            if self.source != 'hardware':
                row['status'] = 'unavailable in simulation'
                return row
            if 'MongoosePro JLR J2534 Library v1.1.16.0' not in self.info.get('driver',''):
                raise ValueError('First CEM test is restricted to the captured MongoosePro JLR v1.1.16.0 driver.')
            capture(self.transport, row, stop, request=request, target=target)
            if request == 'AE1B':
                from .body_faults import decode
                row['fault_result'] = decode(row)
            if stop is None or not stop.is_set():
                readings = self.snapshot([0x0C,0x42], stop=stop, recovery_probe=True)
                row['engine_after'] = readings
                row['obd_after_verified'] = {r['pid'] for r in readings} >= {'0C','42'}
            return row
        except Exception as exc:
            row['error'] = str(exc)
            if row['status'] == 'not started':
                row['status'] = 'not attempted'
            raise
        finally:
            row['finished_utc'] = stamp()

    def read_volvo(self, target, operation, stop=None):
        request_frame(target, operation)  # validate before opening any channel
        row = {"target": "%02X" % target, "operation": operation,
               "time_utc": stamp(), "source": self.source, "status": "request started",
               "validation": "experimental; not verified on this XC90"}
        self.volvo_results.append(row)
        try:
            capture = self.transport.volvo_capture(target, operation, stop=stop)
            row.update(decode_capture(target, operation, capture["frames"], capture["truncated"]))
            if capture.get("stopped"):
                row.update(status="stopped; partial capture only", codes=None, identity_hex=None)
            row["transport"] = {k: v for k, v in capture.items() if k != "frames"}
            return row
        except Exception as exc:
            row.update(status="transport error; unknown", error=str(exc))
            raise

    def report(self):
        return {"application": "XC90 Workbench", "version": VERSION, "source": self.source,
                "started_utc": self.started, "exported_utc": stamp(),
                "profile": "2007 Volvo XC90 3.2 AWD (user-selected; not verified by profile)",
                "coverage": self.info.get("protocol", "Standard OBD") + "; configured responders only; NOT a Volvo full-module scan",
                "adapter_name": self.adapter_name, "adapter": self.info,
                "transport_diagnostics": self.transport.diagnostics() if hasattr(self.transport, "diagnostics") else {},
                "runtime": {"python": platform.python_version(), "os": platform.platform(),
                            "process_bits": struct.calcsize("P") * 8},
                "vins": self.vins,
                "supported_pids": {"%03X" % a: ["%02X" % p for p in sorted(s)]
                                   for a, s in self.supported.items()},
                "codes": self.codes, "monitors": self.monitors,
                "latest_readings": [dict(row, age_s=round(time.monotonic() - self.freshness[key], 3)
                    if row.get("value") is not None and key in self.freshness else None)
                    for key, row in self.readings.items()], "samples": list(self.samples),
                "polling": dict(self.poller.report(), running=self.polling_summary.get("running", False)) if self.poller else self.polling_summary,
                "body_checks": list(self.body_checks),
                "volvo_diagnostics": list(self.volvo_results),
                "tcm_identity": getattr(self, "tcm_identity", None),
                "diagnostic_checks": list(self.diagnostic_checks),
                "module_scans": list(self.module_scans),
                "tcm_recordings": list(self.tcm_recordings),
                "dropped_older_tcm_recordings": max(0, self.tcm_recording_count - len(self.tcm_recordings)),
                "adapter_voltage_samples": list(self.voltage_samples),
                "dropped_older_voltage_samples": max(0, self.voltage_sample_count - len(self.voltage_samples)),
                "recordings": list(self.recordings), "sample_gaps": list(self.sample_gaps),
                "dropped_older_recordings": max(0, self.recording_count - len(self.recordings)),
                "dropped_older_gaps": max(0, self.gap_count - len(self.sample_gaps)),
                "issues": list(self.issues), "trace": list(self.trace_rows),
                "dropped_older_trace_rows": max(0, self.trace_count - len(self.trace_rows)),
                "dropped_older_samples": max(0, self.sample_count - len(self.samples)),
                "key_programming": "Not implemented; no immobilizer or remote pairing commands"}

    def export_json(self, path):
        with open(path, "w", encoding="utf-8") as stream:
            json.dump(self.report(), stream, indent=2)

    def export_csv(self, path):
        columns = ("time_utc", "source", "address", "pid", "name", "value", "unit", "elapsed_s", "recording_id", "sequence")
        with open(path, "w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(self.samples)
