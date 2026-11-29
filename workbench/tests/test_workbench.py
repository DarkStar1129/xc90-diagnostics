import ctypes as C
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

from xc90.j2534 import (J2534, Message, U32, DriverError, make_message,
                        unpack_message, pe_bits, discover_drivers)
from xc90.obd import (PIDS, LIVE_GROUPS, decode_dtcs, decode_pid, decode_vin, decode_monitor,
                      supported_pids, validate_request, matches)
from xc90.session import Session, Simulator


class DecoderTests(unittest.TestCase):
    def test_rpm(self):
        self.assertEqual(decode_pid(12, bytes.fromhex("41 0C 1A F8"))["value"], 1726)

    def test_temperature_and_trims(self):
        self.assertEqual(decode_pid(5, bytes.fromhex("41 05 7B"))["value"], 83)
        self.assertEqual(decode_pid(6, bytes.fromhex("41 06 80"))["value"], 0)
        self.assertEqual(decode_pid(7, bytes.fromhex("41 07 00"))["value"], -100)

    def test_can_count_is_not_a_code(self):
        self.assertEqual(decode_dtcs(bytes.fromhex("43 02 03 01 01 71")), ["P0301", "P0171"])

    def test_code_families(self):
        self.assertEqual(decode_dtcs(bytes.fromhex("47 03 52 34 92 34 D2 34"), 7),
                         ["C1234", "B1234", "U1234"])

    def test_zero_codes(self):
        self.assertEqual(decode_dtcs(bytes.fromhex("43 00")), [])

    def test_truncated_code_list_is_error(self):
        for data in (b"\x43", bytes.fromhex("43 02 03 01"), bytes.fromhex("43 01 00 00"),
                     bytes.fromhex("43 00 03 01")):
            with self.assertRaises(ValueError):
                decode_dtcs(data)

    def test_truncated_pid(self):
        with self.assertRaises(ValueError):
            decode_pid(12, bytes.fromhex("41 0C 12"))

    def test_negative_reply(self):
        with self.assertRaisesRegex(ValueError, "rejected"):
            decode_pid(12, bytes.fromhex("7F 01 12"))

    def test_supported_bitmap(self):
        self.assertEqual(supported_pids(bytes.fromhex("41 00 80 00 00 01")), {1, 32})
        self.assertEqual(supported_pids(bytes.fromhex("41 40 40 00 00 00"), 0x40), {0x42})

    def test_vin(self):
        self.assertEqual(decode_vin(b"\x49\x02\x01TEST1234567890123"), "TEST1234567890123")
        for data in (b"\x49\x02\x01SHORT", b"\x49\x02\x01IIIIIIIIIIIIIIIII"):
            with self.assertRaises(ValueError):
                decode_vin(data)

    def test_monitor(self):
        result = decode_monitor(bytes.fromhex("41 01 82 07 65 00"))
        self.assertTrue(result["mil_on"])
        self.assertEqual(result["reported_dtc_count"], 2)

    def test_write_services_and_injections_rejected(self):
        for data in (b"\x04", b"\x27\x01", b"\x2E\x00", b"\x11\x01", b"\x31\x01",
                     b"\x34\x00", b"\x01\x0c\x04", b"", "010C", b"\x01\xff"):
            with self.assertRaises(ValueError):
                validate_request(data)

    def test_request_response_correlation(self):
        self.assertTrue(matches(b"\x01\x0C", b"\x41\x0C\x00\x00"))
        self.assertFalse(matches(b"\x01\x0C", b"\x41\x05\x00"))
        self.assertFalse(matches(b"\x01\x0C", b"\x7F\x09\x12"))


class StructureTests(unittest.TestCase):
    def test_windows_structure_layout(self):
        self.assertEqual(C.sizeof(U32), 4)
        self.assertEqual(C.sizeof(Message), 4152)
        self.assertEqual(Message.Data.offset, 24)

    def test_can_message(self):
        msg = make_message(0x7DF, b"\x01\x0C")
        self.assertEqual(bytes(msg.Data[:msg.DataSize]), bytes.fromhex("00 00 07 DF 01 0C"))
        self.assertEqual(msg.TxFlags, 0x40)

    def test_receive_filtering(self):
        msg = make_message(0x7E8, b"\x41\x0C\x10\x00")
        self.assertEqual(unpack_message(msg), (0x7E8, b"\x41\x0C\x10\x00"))
        for flag in (1, 2, 8, 0x10, 0x80, 0x100):
            msg.RxStatus = flag
            self.assertIsNone(unpack_message(msg))
        msg.RxStatus = 0
        msg.DataSize = 5000
        self.assertIsNone(unpack_message(msg))
        self.assertIsNone(unpack_message(make_message(0x123, b"\x41\x0C")))

    def test_pe_architecture(self):
        for machine, expected in ((0x14C, 32), (0x8664, 64)):
            raw = bytearray(256)
            raw[:2] = b"MZ"
            raw[0x3C:0x40] = struct.pack("<I", 128)
            raw[128:134] = b"PE\0\0" + struct.pack("<H", machine)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "driver.dll"
                path.write_bytes(raw)
                self.assertEqual(pe_bits(path), expected)

    def test_bad_pe(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.dll"
            path.write_bytes(b"MZ")
            with self.assertRaises(DriverError):
                pe_bits(path)


class Fn:
    def __init__(self, call):
        self.call = call

    def __call__(self, *args):
        return self.call(*args)


def set_u32(pointer, value):
    C.cast(pointer, C.POINTER(U32))[0] = value


class FakeDLL:
    """Exercises actual ctypes marshaling against a Python stand-in, not an OEM DLL."""
    def __init__(self, fail_filter=None, fail_connect=False, unplug=False):
        self.calls, self.sent, self.queued = [], [], []
        self.fail_filter, self.fail_connect, self.unplug = fail_filter, fail_connect, unplug
        self.filter_count = 0
        for name in ("Open", "Close", "Connect", "Disconnect", "ReadVersion", "GetLastError", "Ioctl",
                     "StartMsgFilter", "StopMsgFilter", "WriteMsgs", "ReadMsgs"):
            setattr(self, "PassThru" + name, Fn(getattr(self, name)))

    def Open(self, name, pointer):
        self.calls.append("open")
        set_u32(pointer, 17)
        return 0

    def Close(self, device):
        self.calls.append("close")
        return 0

    def Connect(self, device, protocol, flags, baud, pointer):
        self.calls.append("connect")
        assert (device, protocol, flags, baud) == (17, 6, 0, 500000)
        set_u32(pointer, 23)
        return 7 if self.fail_connect else 0

    def Disconnect(self, channel):
        self.calls.append("disconnect")
        return 0

    def ReadVersion(self, device, fw, dll, api):
        fw.value, dll.value, api.value = b"fake-fw", b"fake-dll", b"04.04"
        return 0

    def GetLastError(self, buffer):
        buffer.value = b"synthetic test error"
        return 0

    def Ioctl(self, ident, operation, incoming, outgoing):
        if operation == 3:
            assert ident == 17
            set_u32(outgoing, 12600)
        elif operation == 8:
            assert ident == 23
            self.queued.clear()
        else:
            raise AssertionError("Unexpected IOCTL")
        return 0

    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        self.filter_count += 1
        if self.filter_count == self.fail_filter:
            return 7
        assert kind == 3
        def content(p):
            msg = C.cast(p, C.POINTER(Message)).contents
            return bytes(msg.Data[:msg.DataSize])
        assert content(mask) == b"\xff" * 4
        assert int.from_bytes(content(pattern), "big") == 0x7E7 + self.filter_count
        assert int.from_bytes(content(flow), "big") == 0x7DF + self.filter_count
        set_u32(pointer, self.filter_count)
        return 0

    def StopMsgFilter(self, channel, fid):
        self.calls.append("stop-filter")
        return 0

    def WriteMsgs(self, channel, pointer, count, timeout):
        msg = C.cast(pointer, C.POINTER(Message)).contents
        data = bytes(msg.Data[:msg.DataSize])
        self.sent.append(data)
        echo = make_message(0x7E8, b"\x41\x0C\x01\x00")
        echo.RxStatus = 1
        self.queued = [echo, make_message(0x7E8, b"\x41\x05\x70"),
                       make_message(0x7E8, b"\x41\x0C\x0C\x80"),
                       make_message(0x7E9, b"\x41\x0C\x0C\x80")]
        set_u32(count, 1)
        return 0

    def ReadMsgs(self, channel, buffer, count, timeout):
        if self.unplug:
            set_u32(count, 0)
            return 8
        size = len(self.queued)
        for i, msg in enumerate(self.queued):
            buffer[i] = msg
        self.queued.clear()
        set_u32(count, size)
        return 9 if size else 16  # timeout WITH data must still be processed


class Clock:
    def __init__(self):
        self.value = 0

    def __call__(self):
        self.value += 0.05
        return self.value


class DriverTests(unittest.TestCase):
    def driver(self, **kwargs):
        fake = FakeDLL(**kwargs)
        driver = J2534("fake.dll", dll=fake, clock=Clock(), can_bits=11)
        return driver, fake

    def test_raw_capture_explains_discarded_replies(self):
        driver, fake = self.driver()
        trace = []
        driver.trace = lambda *row: trace.append(row)
        driver.open()
        driver.request(b"\x01\x0C", timeout=0.2)
        record = driver.diagnostics()["requests"][0]
        self.assertEqual(record["write_result"], 0)
        self.assertEqual(record["write_count"], 1)
        self.assertEqual(record["raw_message_count"], 4)
        self.assertEqual(record["matching_responders"], ["7E8", "7E9"])
        self.assertEqual(record["discard_reasons"],
                         {"transmit echo": 1, "different service or PID": 1})
        raw = [json.loads(row[2]) for row in trace if row[0] == "RX_RAW"]
        self.assertEqual(len(raw), 4)
        self.assertEqual(raw[0]["decoder_rejection"], "transmit echo")
        self.assertEqual(raw[0]["rx_status"], "0x00000001")
        self.assertEqual(trace[-1][0], "READ_SUMMARY")
        driver.close()

    def test_silence_distinguished_from_decoder_rejection(self):
        class SilentDLL(FakeDLL):
            def WriteMsgs(self, *args):
                result = super().WriteMsgs(*args)
                self.queued.clear()
                return result
        driver = J2534("fake.dll", dll=SilentDLL(), clock=Clock(), can_bits=11)
        session = Session(driver)
        session.open()
        self.assertEqual(session.discover(), {})
        record = session.report()["transport_diagnostics"]["requests"][0]
        self.assertEqual(record["phase"], "complete")
        self.assertEqual(record["raw_message_count"], 0)
        self.assertEqual(record["discard_reasons"], {})
        self.assertEqual(record["matching_responders"], [])
        self.assertGreater(record["read_status_counts"]["0x10"], 0)
        session.close()

    def test_write_failure_is_preserved_without_claiming_sent(self):
        driver, fake = self.driver()
        driver.open()
        def failed_write(channel, pointer, count, timeout):
            set_u32(count, 0)
            return 7
        fake.PassThruWriteMsgs.call = failed_write
        with self.assertRaisesRegex(DriverError, "Send"):
            driver.request(b"\x01\x0C")
        record = driver.diagnostics()["requests"][0]
        self.assertEqual(record["phase"], "write request")
        self.assertEqual(record["write_result"], 7)
        self.assertEqual(record["write_count"], 0)
        self.assertEqual(record["read_calls"], 0)
        driver.close()

    def test_native_read_error_remains_in_report(self):
        driver, fake = self.driver(unplug=True)
        driver.open()
        with self.assertRaises(DriverError):
            driver.request(b"\x01\x0C")
        record = driver.diagnostics()["requests"][0]
        self.assertEqual(record["phase"], "read responses")
        self.assertEqual(record["read_status_counts"], {"0x08": 1})
        self.assertEqual(record["matching_responders"], [])
        driver.close()

    def test_open_read_timeout_partial_and_teardown(self):
        driver, fake = self.driver()
        info = driver.open()
        self.assertEqual(info["voltage"], 12.6)
        self.assertEqual(fake.filter_count, 8)
        response = driver.request(b"\x01\x0C")
        self.assertEqual(set(response), {0x7E8, 0x7E9})
        self.assertEqual(response[0x7E8], b"\x41\x0C\x0C\x80")
        self.assertEqual(fake.sent, [bytes.fromhex("00 00 07 DF 01 0C")])
        driver.close()
        driver.close()
        self.assertEqual(fake.calls.count("close"), 1)
        self.assertEqual(fake.calls.count("stop-filter"), 8)

    def test_partial_open_cleanup(self):
        driver, fake = self.driver(fail_filter=3)
        with self.assertRaises(DriverError):
            driver.open()
        self.assertEqual(fake.calls.count("stop-filter"), 2)
        self.assertEqual(fake.calls[-2:], ["disconnect", "close"])

    def test_failed_channel_closes_device(self):
        driver, fake = self.driver(fail_connect=True)
        with self.assertRaises(DriverError):
            driver.open()
        self.assertEqual(fake.calls[-1], "close")
        self.assertNotIn("disconnect", fake.calls)

    def test_unplug_propagates_error(self):
        driver, fake = self.driver(unplug=True)
        driver.open()
        with self.assertRaisesRegex(DriverError, "Receive"):
            driver.request(b"\x01\x0C")
        driver.close()

    def test_rejects_mutation_before_send(self):
        driver, fake = self.driver()
        driver.open()
        with self.assertRaises(ValueError):
            driver.request(b"\x04")
        self.assertEqual(fake.sent, [])
        driver.close()


class Fake29DLL(FakeDLL):
    def Connect(self, device, protocol, flags, baud, pointer):
        assert (device, protocol, flags, baud) == (17, 6, 0x100, 500000)
        self.calls.append("connect")
        set_u32(pointer, 23)
        return 0

    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        self.filter_count += 1
        assert (channel, kind) == (23, 3)
        for ptr, expected_id, flags in ((mask, 0xFFFFFFFF, 0x100),
                                       (pattern, 0x18DAF110, 0x100),
                                       (flow, 0x18DA10F1, 0x140)):
            msg = C.cast(ptr, C.POINTER(Message)).contents
            assert msg.ProtocolID == 6 and msg.DataSize == 4
            assert msg.TxFlags == flags
            assert int.from_bytes(bytes(msg.Data[:4]), "big") == expected_id
        set_u32(pointer, self.filter_count)
        return 0

    def WriteMsgs(self, channel, pointer, count, timeout):
        msg = C.cast(pointer, C.POINTER(Message)).contents
        data = bytes(msg.Data[:msg.DataSize])
        assert data[:4] == bytes.fromhex("18 DB 33 F1")
        assert msg.TxFlags == 0x140
        self.sent.append(data)
        simulator = Simulator()
        simulator.open()
        payload = simulator.request(data[4:])[0x7E8]
        done = make_message(0x18DB33F1, can_bits=29)
        done.RxStatus = 0x109
        response = make_message(0x18DAF110, payload, can_bits=29)
        response.RxStatus = 0x100
        self.queued = [done, response]
        set_u32(count, 1)
        return 0


class CAN29Tests(unittest.TestCase):
    def test_default_profile_flags_filters_and_supported_pids(self):
        fake = Fake29DLL()
        session = Session(J2534("fake.dll", dll=fake, clock=Clock()))
        info = session.open()
        self.assertEqual(info["can_id_bits"], 29)
        self.assertEqual(info["request_id"], "18DB33F1")
        self.assertEqual(info["response_filters"],
                         [{"response": "18DAF110", "flow_control": "18DA10F1"}])
        self.assertIn("0C", session.discover()["18DAF110"])
        self.assertEqual(fake.filter_count, 1)
        record = session.report()["transport_diagnostics"]["requests"][0]
        self.assertEqual(record["matching_responders"], ["18DAF110"])
        self.assertEqual(record["discard_reasons"], {"transmit indication": 1})
        session.close()
        self.assertEqual(fake.calls[-3:], ["stop-filter", "disconnect", "close"])

    def test_29bit_vin_live_codes_and_export_keep_full_address(self):
        session = Session(J2534("fake.dll", dll=Fake29DLL(), clock=Clock()))
        session.open()
        session.discover()
        self.assertEqual(session.read_vin()["18DAF110"], "TEST1234567890123")
        self.assertEqual(len(session.snapshot()), len(PIDS))
        self.assertEqual(session.scan_codes()["codes"]["18DAF110/stored"]["codes"],
                         ["P0301", "P0171"])
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "report.json"
            csv = Path(folder) / "samples.csv"
            session.export_json(report)
            session.export_csv(csv)
            self.assertIn("18DAF110", report.read_text())
            self.assertIn("18DAF110", csv.read_text(encoding="utf-8-sig"))
        session.close()

    def test_wrong_width_target_or_extended_address_rejected(self):
        msg = make_message(0x18DAF110, b"\x41\x05\x3C", can_bits=29)
        msg.RxStatus = 0x100
        self.assertEqual(unpack_message(msg, 29), (0x18DAF110, b"\x41\x05\x3C"))
        self.assertIsNone(unpack_message(msg, 11))
        msg.RxStatus = 0
        self.assertIsNone(unpack_message(msg, 29))
        msg.RxStatus = 0x180
        self.assertIsNone(unpack_message(msg, 29))
        for ident in (0x18DA1010, 0x18DB33F1, 0x98DAF110):
            msg = make_message(ident, b"\x41\x05\x3C", can_bits=29)
            msg.RxStatus = 0x100
            self.assertIsNone(unpack_message(msg, 29))

    def test_mutation_still_blocked_on_29bit_channel(self):
        fake = Fake29DLL()
        driver = J2534("fake.dll", dll=fake, clock=Clock())
        driver.open()
        for payload in (b"\x04", b"\x27\x01", b"\x2E\x00"):
            with self.assertRaises(ValueError):
                driver.request(payload)
        self.assertEqual(fake.sent, [])
        driver.close()


class FasterPollingTests(unittest.TestCase):
    def test_final_reply_completes_without_empty_queue_polling(self):
        driver = J2534("fake.dll", dll=Fake29DLL(), clock=Clock())
        driver.open()
        result = driver.request(b"\x01\x05")
        record = driver.diagnostics()["requests"][-1]
        self.assertIn(0x18DAF110, result)
        self.assertEqual(record["read_calls"], 1)
        self.assertEqual(record["completion_reason"], "all configured responders replied")
        self.assertIsNotNone(record["first_reply_ms"])
        driver.close()

    def test_pending_unrelated_and_tx_done_do_not_finish_request(self):
        class Delayed(Fake29DLL):
            def ReadMsgs(self, channel, buffer, count, timeout):
                if not hasattr(self, "deferred"):
                    self.deferred = list(self.queued)
                    pending = make_message(0x18DAF110, b"\x7F\x01\x78", 29)
                    pending.RxStatus = 0x100
                    wrong = make_message(0x18DAF110, b"\x41\x0D\x00", 29)
                    wrong.RxStatus = 0x100
                    self.queued = [self.deferred[0], pending, wrong]
                    result = super().ReadMsgs(channel, buffer, count, timeout)
                    self.queued = self.deferred[1:]
                    return result
                return super().ReadMsgs(channel, buffer, count, timeout)
        driver = J2534("fake.dll", dll=Delayed(), clock=Clock())
        driver.open()
        self.assertEqual(driver.request(b"\x01\x05")[0x18DAF110], b"\x41\x05\x80")
        record = driver.diagnostics()["requests"][-1]
        self.assertEqual(record["read_calls"], 2)
        self.assertEqual(record["discard_reasons"]["response pending"], 1)
        driver.close()

    def test_tx_only_preserves_full_deadline_and_unknown_result(self):
        class NoReply(Fake29DLL):
            def WriteMsgs(self, *args):
                result = super().WriteMsgs(*args)
                self.queued = self.queued[:1]
                return result
        driver = J2534("fake.dll", dll=NoReply(), clock=Clock())
        driver.open()
        self.assertEqual(driver.request(b"\x01\x05"), {})
        record = driver.diagnostics()["requests"][-1]
        self.assertGreater(record["read_calls"], 1)
        self.assertGreaterEqual(record["elapsed_ms"], 1000)
        self.assertEqual(record["completion_reason"], "response deadline")
        self.assertIsNone(record["first_reply_ms"])
        driver.close()

    def test_final_negative_reply_completes_but_decode_fails(self):
        class Negative(Fake29DLL):
            def WriteMsgs(self, *args):
                result = super().WriteMsgs(*args)
                msg = make_message(0x18DAF110, b"\x7F\x01\x12", 29)
                msg.RxStatus = 0x100
                self.queued = [msg]
                return result
        driver = J2534("fake.dll", dll=Negative(), clock=Clock())
        driver.open()
        reply = driver.request(b"\x01\x05")[0x18DAF110]
        self.assertEqual(driver.diagnostics()["requests"][-1]["read_calls"], 1)
        with self.assertRaisesRegex(ValueError, "rejected"):
            decode_pid(5, reply)
        driver.close()

    def test_multiple_configured_responders_wait_for_later_reply(self):
        class Split(FakeDLL):
            def ReadMsgs(self, channel, buffer, count, timeout):
                if not hasattr(self, "later"):
                    self.later = self.queued[-1:]
                    self.queued = self.queued[2:3]
                    result = super().ReadMsgs(channel, buffer, count, timeout)
                    self.queued = self.later
                    return result
                return super().ReadMsgs(channel, buffer, count, timeout)
        driver = J2534("fake.dll", dll=Split(), clock=Clock(), can_bits=11)
        driver.open()
        driver.filter_pairs = [(0x7E8, 0x7E0), (0x7E9, 0x7E1)]
        self.assertEqual(set(driver.request(b"\x01\x0C")), {0x7E8, 0x7E9})
        self.assertEqual(driver.diagnostics()["requests"][-1]["read_calls"], 2)
        driver.close()


class ExpandedParameterTests(unittest.TestCase):
    def test_new_parameters_known_values(self):
        examples = {
            0x0A: ("64", 300), 0x0E: ("78", -4), 0x1F: ("01 2C", 300),
            0x21: ("00 7B", 123), 0x2E: ("33", 20), 0x2F: ("99", 60),
            0x30: ("0C", 12), 0x31: ("02 58", 600), 0x33: ("62", 98),
            0x3C: ("11 30", 400), 0x43: ("01 FE", 200),
            0x44: ("80 00", 1), 0x45: ("00", 0), 0x46: ("1E", -10),
            0x47: ("FF", 100), 0x49: ("33", 20), 0x4A: ("66", 40),
            0x4C: ("99", 60)}
        for pid, (raw, expected) in examples.items():
            with self.subTest(pid=pid):
                validate_request(bytes([1, pid]))
                response = bytes([0x41, pid]) + bytes.fromhex(raw)
                self.assertEqual(decode_pid(pid, response)["value"], expected)
                with self.assertRaises(ValueError):
                    decode_pid(pid, response[:-1])

    def test_boundary_values_are_not_clamped(self):
        self.assertEqual(decode_pid(0x0E, b"\x41\x0E\x00")["value"], -64)
        self.assertEqual(decode_pid(0x3C, b"\x41\x3C\x00\x00")["value"], -40)
        self.assertEqual(decode_pid(0x43, b"\x41\x43\xFF\xFF")["value"], 25700)
        self.assertEqual(decode_pid(0x44, b"\x41\x44\x00\x00")["value"], 0)

    def test_snapshot_only_requests_advertised_parameters(self):
        sim = Simulator()
        session = Session(sim)
        session.open()
        session.supported = {0x7E8: {0x05, 0x0E}}
        rows = session.snapshot()
        self.assertEqual([row["pid"] for row in rows], ["05", "0E"])
        tx = [row["payload"] for row in session.trace_rows if row["direction"] == "TX"]
        self.assertEqual(tx, ["01 05", "01 0e"])

    def test_live_groups_are_implemented_read_requests(self):
        self.assertEqual(set(LIVE_GROUPS["All supported"]), set(PIDS))
        for group in LIVE_GROUPS.values():
            self.assertEqual(len(group), len(set(group)))
            for pid in group:
                self.assertIn(pid, PIDS)
                validate_request(bytes([1, pid]))


class SessionTests(unittest.TestCase):
    def test_invalid_discovery_is_not_a_verified_connection(self):
        class InvalidDiscovery(Simulator):
            def request(self, payload, **kwargs):
                return {0x7E8: b"\x41\x00\x00"}
        session = Session(InvalidDiscovery())
        session.open()
        self.assertEqual(session.discover(), {})
        self.assertTrue(session.issues)

    def test_complete_simulated_session_and_exports(self):
        session = Session(Simulator(), "SIMULATOR")
        session.open()
        self.assertIn("42", session.discover()["7E8"])
        self.assertEqual(session.read_vin()["7E8"], "TEST1234567890123")
        self.assertEqual(session.scan_codes()["codes"]["7E8/stored"]["codes"], ["P0301", "P0171"])
        self.assertEqual(len(session.snapshot()), len(PIDS))
        with tempfile.TemporaryDirectory() as folder:
            report, csv = Path(folder) / "report.json", Path(folder) / "readings.csv"
            session.export_json(report)
            session.export_csv(csv)
            data = json.loads(report.read_text())
            self.assertEqual(data["source"], "simulation")
            self.assertEqual(len(data["samples"]), len(PIDS))
            self.assertIn("simulation", csv.read_text(encoding="utf-8-sig"))
        session.close()

    def test_missing_response_cannot_be_clean_scan(self):
        class Silent(Simulator):
            def request(self, *args, **kwargs):
                return {}
        session = Session(Silent())
        session.open()
        self.assertEqual(session.discover(), {})
        self.assertEqual(session.scan_codes()["codes"], {})
        self.assertTrue(session.issues)
        self.assertIn("does not mean no faults", session.issues[-1]["detail"])

    def test_invalid_code_response_preserved_as_unknown(self):
        class Truncated(Simulator):
            def request(self, payload, **kwargs):
                if payload == b"\x03":
                    return {0x7E8: b"\x43\x02\x03\x01"}
                return super().request(payload, **kwargs)
        session = Session(Truncated())
        session.open()
        row = session.scan_codes()["codes"]["7E8/stored"]
        self.assertEqual(row["status"], "invalid response")
        self.assertTrue(session.issues)

    def test_stale_reading_marked_unavailable(self):
        transport = Simulator()
        session = Session(transport)
        session.open()
        session.discover()
        session.snapshot([12])
        self.assertIsNotNone(session.readings[(0x7E8, 12)]["value"])
        transport.request = lambda *a, **k: {}
        session.snapshot([12])
        self.assertIsNone(session.readings[(0x7E8, 12)]["value"])

    def test_stop_does_not_send_more_requests(self):
        import threading
        session = Session(Simulator())
        session.open()
        session.discover()
        stop = threading.Event()
        stop.set()
        before = len(session.trace_rows)
        self.assertEqual(session.snapshot(stop=stop), [])
        self.assertEqual(len(session.trace_rows), before)

    def test_multiple_ecus_kept_separate(self):
        class TwoECUs(Simulator):
            def request(self, payload, **kwargs):
                data = super().request(payload, **kwargs)[0x7E8]
                return {0x7E8: data, 0x7E9: data}
        session = Session(TwoECUs())
        session.open()
        session.discover()
        session.snapshot([12])
        self.assertEqual(len(session.readings), 2)
        self.assertEqual(len(session.scan_codes()["codes"]), 4)


if __name__ == "__main__":
    unittest.main()
