"""Windows J2534-1 04.04 transport; standard OBD CAN (XC90 profile: 29-bit/500 kbit/s).

The user explicitly opens the adapter. No flash, security, manufacturer erase, reset,
actuation, DLL registration, or driver-install functions here. The dedicated
experimental generic emissions clear is gated by active_service. The separate
body_live module binds captured diagnostic periodic-message calls for its CEM check.
"""
import ctypes as C
import json
import os
import struct
import time
import threading
from contextlib import contextmanager
from functools import wraps
from pathlib import Path
from collections import Counter, deque

from . import volvo_uds
from .obd import validate_request, matches
from .volvo import request_frame, validate_frame, REQUEST_ID, OPERATIONS

U32 = C.c_uint32  # Windows unsigned long is 32-bit, even on 64-bit Windows.
ISO15765 = 6
FRAME_PAD = 0x40
CAN_29BIT_ID = 0x100
ERR_TIMEOUT = 9
ERR_BUFFER_EMPTY = 0x10


class Message(C.Structure):
    _fields_ = [(name, U32) for name in
                ("ProtocolID", "RxStatus", "TxFlags", "Timestamp", "DataSize", "ExtraDataIndex")]
    _fields_ += [("Data", C.c_ubyte * 4128)]


class DriverError(RuntimeError):
    pass


def pe_bits(path):
    with open(path, "rb") as f:
        if f.read(2) != b"MZ":
            raise DriverError("Selected driver is not a Windows PE DLL.")
        f.seek(0x3C)
        offset = f.read(4)
        if len(offset) != 4:
            raise DriverError("Truncated driver header.")
        f.seek(struct.unpack("<I", offset)[0])
        if f.read(4) != b"PE\0\0":
            raise DriverError("Invalid driver PE signature.")
        machine = f.read(2)
        if len(machine) != 2:
            raise DriverError("Truncated driver architecture field.")
    value = struct.unpack("<H", machine)[0]
    if value not in (0x14C, 0x8664):
        raise DriverError("Unsupported driver architecture 0x%04X." % value)
    return 32 if value == 0x14C else 64


def discover_drivers():
    """Read registry only. Never register, update, or load a DLL here."""
    if os.name != "nt":
        return []
    import winreg as W
    results, seen = [], set()
    for hive, hive_name in ((W.HKEY_LOCAL_MACHINE, "HKLM"), (W.HKEY_CURRENT_USER, "HKCU")):
        for view, view_name in ((W.KEY_WOW64_32KEY, "32"), (W.KEY_WOW64_64KEY, "64")):
            try:
                with W.OpenKey(hive, r"SOFTWARE\PassThruSupport.04.04", 0, W.KEY_READ | view) as root:
                    for i in range(W.QueryInfoKey(root)[0]):
                        key_name = W.EnumKey(root, i)
                        try:
                            with W.OpenKey(root, key_name) as key:
                                path = os.path.expandvars(W.QueryValueEx(key, "FunctionLibrary")[0]).strip('"')
                                try:
                                    name = W.QueryValueEx(key, "Name")[0]
                                except OSError:
                                    name = key_name
                                if not isinstance(path, str) or not os.path.isabs(path):
                                    continue
                                marker = os.path.normcase(path)
                                if marker in seen:
                                    continue
                                seen.add(marker)
                                try:
                                    bits, issue = pe_bits(path), ""
                                except (OSError, DriverError) as exc:
                                    bits, issue = None, str(exc)
                                results.append({"name": str(name), "path": path, "bits": bits,
                                                "registry": hive_name + "/" + view_name,
                                                "issue": issue})
                        except (OSError, TypeError, AttributeError):
                            continue
            except OSError:
                continue
    return sorted(results, key=lambda row: row["name"].lower())


def make_message(can_id, payload=b"", can_bits=11):
    if not 0 <= can_id <= 0xFFFFFFFF or len(payload) > 4124:
        raise ValueError("Invalid message size or identifier.")
    msg = Message()
    msg.ProtocolID, msg.TxFlags = ISO15765, FRAME_PAD | (CAN_29BIT_ID if can_bits == 29 else 0)
    data = can_id.to_bytes(4, "big") + payload
    msg.DataSize = len(data)
    msg.ExtraDataIndex = len(data)
    msg.Data[:len(data)] = data
    return msg


def rejection_reason(msg, can_bits=11):
    # Ignore adapter echoes, first-frame notices, and transmit indications.
    # Also reject padding errors and extended addressing, which we don't decode.
    if msg.ProtocolID != ISO15765:
        return "different protocol ID"
    for flag, reason in ((8, "transmit indication"), (1, "transmit echo"),
                         (2, "start-of-message indication"), (0x10, "padding error"),
                         (0x80, "extended addressing")):
        if msg.RxStatus & flag:
            return reason
    if bool(msg.RxStatus & CAN_29BIT_ID) != (can_bits == 29):
        return "CAN identifier width mismatch"
    size = int(msg.DataSize)
    if not 5 <= size <= 4128:
        return "invalid or header-only data size"
    end = int(msg.ExtraDataIndex)
    if end not in (0, size):
        if not 5 <= end <= size:
            return "invalid extra-data index"
        size = end
    data = bytes(msg.Data[:size])
    address = int.from_bytes(data[:4], "big")
    valid_address = (address & 0x1FFFFF00 == 0x18DAF100 and address <= 0x1FFFFFFF) if can_bits == 29 else 0x7E8 <= address <= 0x7EF
    if not valid_address:
        return "outside standard OBD response address range"
    return ""


def unpack_message(msg, can_bits=11):
    if rejection_reason(msg, can_bits):
        return None
    size = int(msg.DataSize)
    if 0 < msg.ExtraDataIndex < size:
        size = int(msg.ExtraDataIndex)
    data = bytes(msg.Data[:size])
    return int.from_bytes(data[:4], "big"), data[4:]


def raw_message(can_id, payload=b""):
    if not 0 <= can_id <= 0x1FFFFFFF or len(payload) > 8:
        raise ValueError("Invalid classic CAN frame.")
    msg = Message()
    msg.ProtocolID, msg.TxFlags = 5, CAN_29BIT_ID
    data = can_id.to_bytes(4, "big") + payload
    msg.DataSize = len(data)
    msg.ExtraDataIndex = len(data)
    msg.Data[:len(data)] = data
    return msg


def unpack_raw(msg):
    if msg.ProtocolID != 5 or msg.RxStatus & (1 | 2 | 8 | 0x10 | 0x80):
        return None
    if not msg.RxStatus & CAN_29BIT_ID or not 5 <= msg.DataSize <= 12:
        return None
    if msg.ExtraDataIndex not in (0, msg.DataSize):
        return None
    data = bytes(msg.Data[:msg.DataSize])
    address = int.from_bytes(data[:4], "big")
    # Observed diagnostic reply families; not a claim that all XC90 modules use them.
    if address >> 16 not in (0x40, 0x60, 0x120):
        return None
    return address, data[4:]


def serialized(method):
    """Reject concurrent entry instead of queueing a stale diagnostic operation."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self.exclusive():
            if self._service_quarantined and method.__name__ != 'close':
                raise DriverError('Service outcome uncertain; close adapter and obtain independent review')
            return method(self, *args, **kwargs)
    return wrapped


class J2534:
    source = "hardware"
    service_capabilities = frozenset({"generic_emissions_clear"})

    def __init__(self, path, baud=500000, trace=None, dll=None, clock=None, can_bits=29, service_registry=None):
        if baud not in (250000, 500000):
            raise ValueError("Only the two standard OBD CAN rates are supported.")
        if can_bits not in (11, 29):
            raise ValueError("CAN identifier width must be 11 or 29.")
        self.can_bits = can_bits
        self.can_flags = CAN_29BIT_ID if can_bits == 29 else 0
        self.request_id = 0x18DB33F1 if can_bits == 29 else 0x7DF
        # ECU 0x10 is shown by the user's successful Car Scanner connection.
        self.filter_pairs = [(0x18DAF110, 0x18DA10F1)] if can_bits == 29 else [(r, r - 8) for r in range(0x7E8, 0x7F0)]
        self.path, self.baud = str(path), baud
        self.trace = trace or (lambda *args: None)
        self.device = self.channel = None
        self.filters = []
        self.clock = clock or time.monotonic
        self.request_records = deque(maxlen=200)
        self.request_count = 0
        self.connection_epoch = 0
        self._io_lock = threading.RLock()
        self._service_quarantined = False
        self._candidate_armed = None
        self._generic_armed = None
        self._any_service_write_attempted = False
        if service_registry is not None and dll is None:
            raise ValueError("Registry override is synthetic-only")
        self._test_service_registry = service_registry
        self._injected_driver = dll is not None

        # Initialize records before driver calls so failures can be reported.
        self._initialize_driver(path, dll)

    @contextmanager
    def exclusive(self):
        # Per transport instance; no guarantee against another process or direct DLL access.
        if not self._io_lock.acquire(blocking=False):
            raise DriverError('Diagnostic transport busy; operation refused')
        try:
            yield
        finally:
            self._io_lock.release()

    def _initialize_driver(self, path, dll):
        if dll is None:
            if os.name != "nt":
                raise DriverError("Live Mongoose access requires Windows; use the simulator here.")
            fullpath = Path(path).resolve(strict=True)
            bits = pe_bits(fullpath)
            if bits != C.sizeof(C.c_void_p) * 8:
                raise DriverError("Driver is %d-bit but Python is %d-bit. Use matching Python; "
                                  "for a 32-bit Mongoose driver install Python 3.8.10 (32-bit)." %
                                  (bits, C.sizeof(C.c_void_p) * 8))
            try:
                # Search the DLL's own directory and System32, not the current directory.
                self._dll = C.WinDLL(str(fullpath), winmode=0x0900)
            except OSError as exc:
                raise DriverError("Could not load the installed driver: %s. Keep the existing "
                                  "VIDA driver; check Python architecture and Windows prerequisites." % exc)
        else:
            self._dll = dll  # dependency injection for the fake-driver tests
        p32, pm = C.POINTER(U32), C.POINTER(Message)
        signatures = {
            "PassThruOpen": [C.c_void_p, p32],
            "PassThruClose": [U32],
            "PassThruConnect": [U32, U32, U32, U32, p32],
            "PassThruDisconnect": [U32],
            "PassThruReadVersion": [U32, C.c_char_p, C.c_char_p, C.c_char_p],
            "PassThruGetLastError": [C.c_char_p],
            "PassThruIoctl": [U32, U32, C.c_void_p, C.c_void_p],
            "PassThruStartMsgFilter": [U32, U32, pm, pm, pm, p32],
            "PassThruStopMsgFilter": [U32, U32],
            "PassThruWriteMsgs": [U32, pm, p32, U32],
            "PassThruReadMsgs": [U32, pm, p32, U32],
        }
        for name, args in signatures.items():
            try:
                fn = getattr(self._dll, name)
            except AttributeError:
                raise DriverError("Installed DLL lacks %s; J2534 API 04.04 is required." % name)
            fn.argtypes, fn.restype = args, C.c_int32

    def check(self, result, operation):
        if result == 0:
            return
        detail = C.create_string_buffer(256)
        self._dll.PassThruGetLastError(detail)
        raise DriverError("%s failed (0x%02X): %s" %
                          (operation, result, detail.value.decode("ascii", errors="replace")))

    @serialized
    def open(self):
        if self.device is not None:
            raise DriverError("Adapter is already open.")
        try:
            ident = U32()
            self.check(self._dll.PassThruOpen(None, C.byref(ident)), "Open adapter")
            self.device = ident.value
            fw, dll, api = [C.create_string_buffer(80) for _ in range(3)]
            self.check(self._dll.PassThruReadVersion(self.device, fw, dll, api), "Read driver version")
            versions = {"firmware": fw.value.decode(errors="replace"),
                        "driver": dll.value.decode(errors="replace"),
                        "api": api.value.decode(errors="replace")}
            self.check(self._dll.PassThruConnect(self.device, ISO15765, self.can_flags, self.baud,
                                               C.byref(ident)), "Open ISO15765 channel")
            self.channel = ident.value
            for response_id, flow_id in self.filter_pairs:
                mask = make_message(0xFFFFFFFF, can_bits=self.can_bits)
                pattern = make_message(response_id, can_bits=self.can_bits)
                mask.TxFlags = pattern.TxFlags = self.can_flags
                flow = make_message(flow_id, can_bits=self.can_bits)
                fid = U32()
                self.check(self._dll.PassThruStartMsgFilter(self.channel, 3, C.byref(mask),
                           C.byref(pattern), C.byref(flow), C.byref(fid)), "Set flow-control filter")
                self.filters.append(fid.value)
            self.connection_epoch += 1
            return dict(versions, baud=self.baud, voltage=self.voltage(),
                        protocol="ISO15765 / %d-bit standard OBD" % self.can_bits,
                        can_id_bits=self.can_bits, request_id="%X" % self.request_id,
                        response_filters=[{"response": "%X" % r, "flow_control": "%X" % f}
                                          for r, f in self.filter_pairs], driver_path=self.path)
        except Exception:
            self.close()
            raise

    @serialized
    def voltage(self):
        if self.device is None:
            return None
        value = U32()
        result = self._dll.PassThruIoctl(self.device, 3, None, C.byref(value))
        return value.value / 1000 if result == 0 and value.value else None

    def diagnostics(self):
        return {"requests": list(self.request_records),
                "dropped_older_requests": max(0, self.request_count - len(self.request_records)),
                "meaning": "Adapter API acceptance does not prove ECU receipt. Raw messages are captured before decoding."}

    @serialized
    def request(self, payload, timeout=1.0):
        validate_request(payload)
        return self._exchange(payload, timeout, self.request_id,
                              {address for address, _ in self.filter_pairs}, matches)

    @serialized
    def _clear_emissions_once(self, stop=None):
        """Internal fixed service path only. Call through active_service's two-phase guard."""
        if type(self) is not J2534 or "generic_emissions_clear" not in type(self).service_capabilities:
            raise DriverError("Transport lacks explicit service capability")
        if (self.channel is None or self.can_bits != 29 or self.baud != 500000 or
                self.request_id != 0x18DB33F1 or self.filter_pairs != [(0x18DAF110, 0x18DA10F1)]):
            raise DriverError("Unsupported clear profile")
        if self._any_service_write_attempted or getattr(self, "_service_clear_attempted", False) or self._service_quarantined:
            raise DriverError("Clear already attempted on this connection")
        if stop is not None and stop.is_set():
            return {}
        from .active_service import Prepared
        from .service_interlock import require_reservation
        p = self._generic_armed
        if type(p) is not Prepared or p.transport is not self or not p.used:
            raise DriverError('Generic clear requires an armed preparation')
        require_reservation(p.registry, p.ticket, p.before['vin_sha256'], 'generic')
        self._any_service_write_attempted = True
        self._service_clear_attempted = True
        return self._exchange(b"\x04", 5.0, self.request_id, {0x18DAF110},
                              matches, stop=stop, restrict_responder=True)

    @serialized
    def _clear_ecm_candidate_once(self, prepared=None, stop=None, on_accept=None):
        """Gated fixed candidate; additionally restricted to injected test drivers in this build."""
        from .ecm_service_candidate import guard, Prepared
        guard(self)
        if type(prepared) is not Prepared or prepared is not self._candidate_armed or not prepared.used or not callable(on_accept):
            raise ValueError('ECM operation requires an armed preparation')
        if stop is not None and stop.is_set():
            return {}
        from .service_interlock import require_reservation
        require_reservation(prepared.registry, prepared.ticket, prepared.before['vin_sha256'], 'ecm')
        self._any_service_write_attempted = True
        self._ecm_clear_attempted = True
        def matcher(request, response):
            return response == b"\x54" or (len(response) == 3 and response[:2] == b"\x7f\x14")
        return self._exchange(b"\x14\xff\xff\xff", 5.0, 0x18DA10F1, {0x18DAF110},
                              matcher, stop=stop, restrict_responder=True, pending_limit=8, on_accept=on_accept)

    @serialized
    def uds_request(self, target, payload, timeout=5.0, stop=None):
        volvo_uds.validate_request(target, payload)
        if self.channel is None:
            raise DriverError("Adapter is not open.")
        if self.can_bits != 29 or self.baud != 500000:
            raise DriverError("Recorded Volvo reads require the 29-bit / 500k profile.")
        if not 0.1 <= timeout <= 5:
            raise ValueError("Response timeout is out of range.")
        if stop is not None and stop.is_set():
            return {}
        response_id, request_id = 0x18DAF100 | target, 0x18DA00F1 | (target << 8)
        temporary = None
        if (response_id, request_id) not in self.filter_pairs:
            mask = make_message(0xFFFFFFFF, can_bits=29)
            pattern = make_message(response_id, can_bits=29)
            mask.TxFlags = pattern.TxFlags = CAN_29BIT_ID
            flow = make_message(request_id, can_bits=29)
            fid = U32()
            self.check(self._dll.PassThruStartMsgFilter(self.channel, 3, C.byref(mask),
                       C.byref(pattern), C.byref(flow), C.byref(fid)), "Set Volvo flow-control filter")
            temporary = fid.value
            self.filters.append(temporary)
        try:
            return self._exchange(payload, timeout, request_id, {response_id},
                                  volvo_uds.matches, stop=stop, restrict_responder=True)
        finally:
            if temporary is not None:
                # Keep failed filter handles tracked for close() to retry cleanup.
                self.check(self._dll.PassThruStopMsgFilter(self.channel, temporary),
                           "Remove Volvo flow-control filter")
                self.filters.remove(temporary)

    @serialized
    def _exchange(self, payload, timeout, request_id, expected, matcher,
                  stop=None, restrict_responder=False, pending_limit=None, on_accept=None):
        if self.channel is None:
            raise DriverError("Adapter is not open.")
        if not 0.1 <= timeout <= 5:
            raise ValueError("Response timeout is out of range.")
        record = {"request": payload.hex(" "), "request_id": "%X" % request_id,
                  "expected_responders": ["%X" % a for a in sorted(expected)],
                  "phase": "clear receive queue",
                  "write_result": None, "write_count": 0, "read_calls": 0,
                  "read_status_counts": {}, "raw_message_count": 0,
                  "discard_reasons": {}, "matching_responders": []}
        self.request_records.append(record)
        self.request_count += 1
        self.check(self._dll.PassThruIoctl(self.channel, 8, None, None), "Clear receive queue")
        if stop is not None and stop.is_set():
            record["phase"] = "stopped before transmission"
            return {}
        outgoing, count = make_message(request_id, payload, self.can_bits), U32(1)
        self.trace("TX_REQUEST", "%X" % request_id, payload.hex(" "))
        # Check again after trace callbacks and immediately before native write.
        if stop is not None and stop.is_set():
            record["phase"] = "stopped before transmission"
            return {}
        record["phase"] = "write request"
        result = self._dll.PassThruWriteMsgs(self.channel, C.byref(outgoing), C.byref(count), 1000)
        record["write_result"], record["write_count"] = result, count.value
        if result == 0 and count.value == 1 and on_accept is not None:
            # Native acceptance is not ECU receipt. Persist before tracing or reading.
            on_accept()
        self.trace("TX_RESULT", "J2534", "status=0x%02X count=%d" % (result, count.value))
        self.check(result, "Send diagnostic request")
        if count.value != 1:
            raise DriverError("Adapter did not accept the complete request.")
        record["phase"] = "read responses"
        statuses, reasons = Counter(), Counter()
        started = self.clock()
        received, end = {}, started + timeout
        record["completion_reason"] = "response deadline"
        record["first_reply_ms"] = None
        while self.clock() < end:
            if stop is not None and stop.is_set():
                record["completion_reason"] = "stopped"
                break
            messages = (Message * 16)()
            count = U32(16)
            result = self._dll.PassThruReadMsgs(self.channel, messages, C.byref(count), 100)
            record["read_calls"] += 1
            statuses["0x%02X" % result] += 1
            record["read_status_counts"] = dict(statuses)
            if result not in (0, ERR_TIMEOUT, ERR_BUFFER_EMPTY):
                self.trace("READ_ERROR", "J2534", "status=0x%02X count=%d" % (result, count.value))
                self.check(result, "Receive diagnostic response")
            if result == ERR_BUFFER_EMPTY:
                time.sleep(0.005)
                continue
            if count.value > 16:
                raise DriverError("Driver returned an invalid message count.")
            if pending_limit is not None and (self.clock() >= end or (stop is not None and stop.is_set())):
                record["completion_reason"] = "stopped" if stop is not None and stop.is_set() else "response deadline"
                received.clear()
                break
            for msg in messages[:count.value]:
                record["raw_message_count"] += 1
                reason = rejection_reason(msg, self.can_bits)
                size = min(max(int(msg.DataSize), 0), 4128)
                self.trace("RX_RAW", "J2534", json.dumps({
                    "protocol_id": int(msg.ProtocolID), "rx_status": "0x%08X" % msg.RxStatus,
                    "tx_flags": "0x%08X" % msg.TxFlags, "timestamp_us": int(msg.Timestamp),
                    "data_size": int(msg.DataSize), "extra_data_index": int(msg.ExtraDataIndex),
                    "data_first_64_bytes": bytes(msg.Data[:min(size, 64)]).hex(" "),
                    "data_truncated_in_trace": size > 64,
                    "decoder_rejection": reason}, sort_keys=True))
                parsed = unpack_message(msg, self.can_bits)
                if parsed is None:
                    reasons[reason] += 1
                    record["discard_reasons"] = dict(reasons)
                    continue
                address, data = parsed
                self.trace("RX", "%03X" % address, data.hex(" "))
                if restrict_responder and address not in expected:
                    reasons["different responder"] += 1
                    record["discard_reasons"] = dict(reasons)
                    continue
                if matcher(payload, data):
                    # A pending response must not overwrite an already final response.
                    if data[:3] == bytes([0x7F, payload[0], 0x78]):
                        reasons["response pending"] += 1
                        record["discard_reasons"] = dict(reasons)
                        if pending_limit is not None and reasons["response pending"] >= pending_limit:
                            record["completion_reason"] = "pending limit reached"
                            record["phase"] = "complete"
                            record["elapsed_ms"] = round((self.clock() - started) * 1000, 1)
                            return {}
                        continue
                    if pending_limit is not None and address in received and received[address] != data:
                        record["completion_reason"] = "conflicting terminal responses"
                        record["phase"] = "complete"
                        record["elapsed_ms"] = round((self.clock() - started) * 1000, 1)
                        return {}
                    received[address] = data
                    if record["first_reply_ms"] is None:
                        record["first_reply_ms"] = round((self.clock() - started) * 1000, 1)
                else:
                    reasons["different service or PID"] += 1
                    record["discard_reasons"] = dict(reasons)
            # Complete only after all configured responders give a final reply.
            # Pending, unrelated and transmit-only messages never complete a request.
            if expected and expected.issubset(received):
                record["completion_reason"] = "all configured responders replied"
                break
        record["phase"] = "complete"
        record["elapsed_ms"] = round((self.clock() - started) * 1000, 1)
        record["matching_responders"] = ["%03X" % address for address in sorted(received)]
        self.trace("READ_SUMMARY", "J2534", json.dumps(record, sort_keys=True))
        return received

    @serialized
    def volvo_capture(self, target, operation, stop=None, timeout=2.0):
        payload = request_frame(target, operation)
        validate_frame(target, operation, payload)
        if not 0.1 <= timeout <= 3.0:
            raise ValueError("Volvo capture timeout is out of range.")
        if self.device is None or self.channel is None:
            raise DriverError("Connect the standard OBD session first.")
        if self.can_bits != 29 or self.baud != 500000:
            raise DriverError("Experimental Volvo reads require the 29-bit / 500k profile.")
        capture = {"frames": [], "truncated": False, "stopped": False,
                   "obd_restored": False, "protocol": "raw CAN / 29-bit / 500000",
                   "request": payload.hex(" "), "received_frames": 0,
                   "validation": "candidate framing; not verified on this XC90"}
        if stop is not None and stop.is_set():
            capture.update(stopped=True, obd_restored=True)
            return capture
        # Use one physical channel at a time. Do not assume the clone permits
        # simultaneous ISO15765 and raw CAN channels or any low-speed pin switch.
        problems = self.close()
        if problems:
            raise DriverError("Could not close OBD cleanly: " + "; ".join(problems))
        self.trace("INFO", "Volvo", "Switching to experimental raw-CAN read; OBD will reopen afterward.")
        try:
            ident = U32()
            self.check(self._dll.PassThruOpen(None, C.byref(ident)), "Open adapter for Volvo read")
            self.device = ident.value
            self.check(self._dll.PassThruConnect(self.device, 5, CAN_29BIT_ID, 500000,
                                               C.byref(ident)), "Open raw CAN channel")
            self.channel = ident.value
            # Receive observed diagnostic families only; no flow-control writes.
            for family in (0x00400000, 0x00600000, 0x01200000):
                mask, pattern = raw_message(0x1FFF0000), raw_message(family)
                fid = U32()
                self.check(self._dll.PassThruStartMsgFilter(self.channel, 1, C.byref(mask),
                    C.byref(pattern), None, C.byref(fid)), "Set raw CAN pass filter")
                self.filters.append(fid.value)
            self.check(self._dll.PassThruIoctl(self.channel, 8, None, None), "Clear raw receive queue")
            if stop is not None and stop.is_set():
                capture["stopped"] = True
                return capture
            outgoing, count = raw_message(REQUEST_ID, payload), U32(1)
            self.trace("VOLVO_TX", "%08X" % REQUEST_ID, payload.hex(" "))
            self.check(self._dll.PassThruWriteMsgs(self.channel, C.byref(outgoing),
                       C.byref(count), 1000), "Send Volvo read request")
            if count.value != 1:
                raise DriverError("Adapter did not accept the complete Volvo request.")
            service, identifier = OPERATIONS[operation]
            streams = set()
            started = self.clock()
            deadline = started + timeout
            while self.clock() < deadline:
                if stop is not None and stop.is_set():
                    capture["stopped"] = True
                    break
                messages, count = (Message * 16)(), U32(16)
                result = self._dll.PassThruReadMsgs(self.channel, messages, C.byref(count), 50)
                if result not in (0, ERR_TIMEOUT, ERR_BUFFER_EMPTY):
                    self.check(result, "Receive Volvo response")
                if count.value > 16:
                    raise DriverError("Driver returned an invalid raw message count.")
                if result == ERR_BUFFER_EMPTY:
                    time.sleep(0.005)
                    continue
                capture["received_frames"] += count.value
                for msg in messages[:count.value]:
                    parsed = unpack_raw(msg)
                    if parsed is None:
                        continue
                    address, data = parsed
                    header = (len(data) >= 4 and data[1] == target and
                              (data[2:4] == bytes([service + 0x40, identifier]) or
                               data[2:4] == bytes([0x7F, service])))
                    if header:
                        streams.add(address)
                    if not header and not (address in streams and data[0] >> 4 in (0, 1)):
                        continue
                    row = {"can_id": "%08X" % address, "data": data.hex(" "),
                           "timestamp_us": int(msg.Timestamp)}
                    capture["frames"].append(row)
                    self.trace("VOLVO_RX", row["can_id"], row["data"])
                    if len(capture["frames"]) >= 256:
                        capture["truncated"] = True
                        break
                if capture["truncated"] or capture["received_frames"] >= 4096:
                    capture["truncated"] = True
                    break
            capture["elapsed_ms"] = round((self.clock() - started) * 1000, 1)
            return capture
        finally:
            problems = self.close()
            if problems:
                raise DriverError("Raw channel cleanup failed: " + "; ".join(problems))
            self.open()
            capture["obd_restored"] = True
            self.trace("INFO", "Volvo", "Standard OBD adapter channel restored; vehicle reply not reverified yet.")

    @serialized
    def close(self):
        problems = []
        if self.channel is not None:
            for fid in self.filters:
                result = self._dll.PassThruStopMsgFilter(self.channel, fid)
                if result:
                    problems.append("Stop filter: 0x%02X" % result)
            result = self._dll.PassThruDisconnect(self.channel)
            if result:
                problems.append("Disconnect: 0x%02X" % result)
            self.channel = None
            self.filters = []
        if self.device is not None:
            result = self._dll.PassThruClose(self.device)
            if result:
                problems.append("Close device: 0x%02X" % result)
            self.device = None
        for problem in problems:
            self.trace("WARNING", "adapter", problem)
        return problems
