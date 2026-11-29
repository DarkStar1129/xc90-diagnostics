import ctypes as C
import json
import threading
import unittest
from unittest.mock import patch

from test_workbench import Fake29DLL, set_u32, Clock
from xc90.j2534 import J2534, Message, DriverError, raw_message, unpack_raw
from xc90.polling import AdaptivePoller, interval
from xc90.volvo import TARGETS, request_frame, validate_frame, decode_capture
from xc90.session import Session, Simulator


class ManualClock:
    def __init__(self): self.now = 0.0
    def __call__(self): return self.now
    def advance(self, seconds): self.now += seconds


class PollingTests(unittest.TestCase):
    def test_deadline_learns_only_after_three_successes_and_is_bounded(self):
        c = ManualClock()
        p = AdaptivePoller([12], c)
        for n in range(3):
            p.record(12, True, 0.02)
            self.assertEqual(p.timeout(12), 1.0 if n < 2 else 0.3)
        p.record(12, False, 0.3)
        self.assertEqual(p.timeout(12), 1.0)
        p.record(12, True, 1.8)
        self.assertLessEqual(p.timeout(12), 1.0)

    def test_cooldown_recovery_and_no_starvation(self):
        c = ManualClock()
        p = AdaptivePoller([12, 5, 0x31], c)
        self.assertEqual(p.next_due()[0], 5)
        p.record(5, False, 1)
        self.assertEqual(p.next_due()[0], 12)
        p.record(12, True, 0.01)
        self.assertEqual(p.next_due()[0], 0x31)
        p.record(0x31, True, 0.01)
        c.advance(0.25)
        self.assertEqual(p.next_due()[0], 12)
        p.record(12, True, 0.01)
        for n in range(8):
            p.record(5, False, 1)
        self.assertEqual(p.states[5]['due'] - c.now, 15)
        c.advance(15)
        p.record(5, True, 0.1)
        self.assertEqual(p.states[5]['misses'], 0)
        self.assertEqual(p.states[5]['due'] - c.now, interval(5))

    def test_no_resend_before_due_and_monotonic_age(self):
        c = ManualClock()
        p = AdaptivePoller([12], c)
        p.record(12, True, 0.02)
        self.assertIsNone(p.next_due()[0])
        c.advance(0.3)
        self.assertEqual(p.next_due()[0], 12)
        self.assertEqual(p.report()['parameters']['0C']['last_success_age_s'], 0.3)

    def test_unavailable_parameter_does_not_generate_fake_samples(self):
        class StopAfter(Simulator):
            calls = 0
            def request(self, payload, timeout=1):
                self.calls += 1
                stop.set()
                return {}
        stop = threading.Event()
        s = Session(StopAfter())
        s.open()
        s.supported = {0x7E8: {12}}
        s.live([12], stop)
        self.assertEqual(len(s.samples), 0)
        self.assertIsNone(s.readings[(0x7E8, 12)]['value'])
        self.assertFalse(s.polling_summary['running'])

    def test_partial_multi_responder_read_is_not_full_success(self):
        class FinishAfterWait:
            stopped = False
            def is_set(self): return self.stopped
            def wait(self, seconds): self.stopped = True; return True
        s = Session(Simulator())
        s.open()
        s.supported = {0x7E8: {12}, 0x7E9: {12}}
        s.live([12], FinishAfterWait())
        self.assertEqual(s.poller.states[12]['misses'], 1)
        self.assertEqual(len(s.samples), 1)

    def test_fixed_fallback_and_pre_stopped_loop(self):
        stop = threading.Event(); stop.set()
        s = Session(Simulator()); s.open(); s.discover()
        before = len(s.trace_rows)
        s.live([12], stop, False)
        self.assertIsNone(s.poller)
        self.assertEqual(len(s.trace_rows), before)
        self.assertEqual(s.report()['polling']['mode'], 'fixed sweep')


class VolvoDecodeTests(unittest.TestCase):
    def decode(self, *hex_frames, target=0x50, operation='Fault-code list', truncated=False):
        return decode_capture(target, operation,
            [{'can_id':'00400003', 'data': x} for x in hex_frames], truncated)

    def test_only_two_reads_and_fixed_targets(self):
        self.assertEqual(request_frame(0x50, 'Fault-code list'), bytes.fromhex('CB 50 AE 1B 00 00 00 00'))
        for target in (0, 0xFF, 0x51):
            with self.assertRaises(ValueError): request_frame(target, 'Fault-code list')
        with self.assertRaises(ValueError): request_frame(0x50, 'clear')
        for service in (0xAF, 0xA3, 0xB8, 0xB0, 0xB2, 0xBB):
            with self.assertRaises(ValueError):
                validate_frame(0x50, 'Fault-code list', bytes([0xCB, 0x50, service, 0x1B, 0,0,0,0]))

    def test_explicit_empty_reply_only(self):
        r = self.decode('CD 50 EE 1B 00 00 00 00')
        self.assertEqual(r['codes'], [])
        self.assertIn('complete single-frame', r['status'])
        for frames in ([], ['CB 50 EE 1B 00 00 00 00'], ['CD 11 EE 1B 00 00 00 00']):
            self.assertIsNone(self.decode(*frames)['codes'])

    def test_one_code_is_volvo_hex_not_generic_obd(self):
        self.assertEqual(self.decode('CF 50 EE 1B 12 34 00 00')['codes'], ['1234'])

    def test_truncated_multiframe_and_conflicting_are_unknown(self):
        for frames in (['CD 50 EE 1B 00'], ['CF 50 EE 1B 12 34 56 78'],
                       ['9F 50 EE 1B 12 34 00 00'],
                       ['CD 50 EE 1B 00 00 00 00', 'CF 50 EE 1B 12 34 00 00']):
            self.assertIsNone(self.decode(*frames)['codes'])
        self.assertIsNone(self.decode('CD 50 EE 1B 00 00 00 00', truncated=True)['codes'])

    def test_negative_and_positive_conflict_is_unknown(self):
        r = self.decode('CD 50 EE 1B 00 00 00 00', 'CD 50 7F AE 12 00 00 00')
        self.assertIsNone(r['codes'])
        self.assertIn('conflicting', r['status'])

    def test_identity_not_claimed_as_verified_vin(self):
        r = self.decode('9F 50 F9 FB 56 49 4E 00', operation='Identity block')
        self.assertIsNone(r['identity_hex'])
        self.assertIn('raw capture only', r['status'])

    def test_negative_not_clean(self):
        r = self.decode('CD 50 7F AE 12 00 00 00')
        self.assertIn('negative', r['status'])
        self.assertIsNone(r['codes'])

    def test_raw_frames_reject_echo_wrong_protocol_and_bad_size(self):
        m = raw_message(0x400003, bytes.fromhex('CD 50 EE 1B 00 00 00 00'))
        m.RxStatus = 0x100
        self.assertIsNotNone(unpack_raw(m))
        for flag in (0x101, 0x108, 0x102, 0):
            m.RxStatus = flag
            self.assertIsNone(unpack_raw(m))
        m.RxStatus = 0x100; m.ProtocolID = 6
        self.assertIsNone(unpack_raw(m))
        m.ProtocolID = 5; m.DataSize = 13
        self.assertIsNone(unpack_raw(m))


class RawDLL(Fake29DLL):
    def __init__(self, fail_raw=False, unplug=False, fail_restore=False):
        super().__init__()
        self.protocol = 6
        self.fail_raw, self.raw_unplug, self.fail_restore = fail_raw, unplug, fail_restore
        self.connections = []
    def Connect(self, device, protocol, flags, baud, pointer):
        self.connections.append(protocol)
        self.calls.append('connect')
        assert (device, flags, baud) == (17, 0x100, 500000)
        if protocol == 5 and self.fail_raw: return 7
        if protocol == 6 and self.fail_restore and len(self.connections)>1: return 7
        self.protocol = protocol
        set_u32(pointer, 23)
        return 0
    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        if self.protocol == 6:
            return super().StartMsgFilter(channel, kind, mask, pattern, flow, pointer)
        assert kind == 1 and flow is None
        msg = C.cast(pattern, C.POINTER(Message)).contents
        assert msg.ProtocolID == 5 and msg.TxFlags == 0x100
        assert msg.DataSize == 4
        self.filter_count += 1
        set_u32(pointer, self.filter_count)
        return 0
    def WriteMsgs(self, channel, pointer, count, timeout):
        if self.protocol == 6: return super().WriteMsgs(channel, pointer, count, timeout)
        msg = C.cast(pointer, C.POINTER(Message)).contents
        assert msg.ProtocolID == 5 and msg.TxFlags == 0x100 and msg.DataSize == 12
        data = bytes(msg.Data[:msg.DataSize]); self.sent.append(data)
        assert data[:4] == bytes.fromhex('00 0F FF FE')
        target, service, sub = data[5:8]
        assert service in (0xAE, 0xB9)
        response = raw_message(0x400003, bytes([0xCD,target,service+0x40,sub,0,0,0,0]))
        response.RxStatus = 0x100
        echo = raw_message(0x400003, bytes([0xCD,target,service+0x40,sub,0,0,0,0]))
        echo.RxStatus = 0x101
        self.queued = [echo, response]
        set_u32(count, 1)
        return 0
    def ReadMsgs(self, channel, buffer, count, timeout):
        if self.protocol == 5 and self.raw_unplug:
            set_u32(count, 0); return 8
        return super().ReadMsgs(channel, buffer, count, timeout)


class VolvoDriverTests(unittest.TestCase):
    def session(self, **kwargs):
        dll=RawDLL(**kwargs)
        s=Session(J2534('fake.dll',dll=dll,clock=Clock()))
        s.open(); s.discover()
        return s,dll

    def test_switch_capture_restore_then_engine_read(self):
        s,dll=self.session()
        r=s.read_volvo(0x50,'Fault-code list')
        self.assertEqual(dll.connections,[6,5,6])
        self.assertTrue(r['transport']['obd_restored'])
        self.assertEqual(r['codes'],[])
        self.assertEqual(len(r['frames']),1)  # transmit echo ignored
        self.assertEqual(len(s.snapshot([12])),1)
        self.assertEqual(len(s.report()['volvo_diagnostics']),1)
        s.close()

    def test_raw_connect_failure_restores_obd_and_preserves_error(self):
        s,dll=self.session(fail_raw=True)
        with self.assertRaises(DriverError): s.read_volvo(0x50,'Fault-code list')
        self.assertEqual(dll.connections,[6,5,6])
        self.assertEqual(s.volvo_results[-1]['status'],'transport error; unknown')
        self.assertEqual(len(s.snapshot([12])),1)
        s.close()

    def test_unplug_and_restore_failure_are_errors_not_clean_results(self):
        for kwargs in ({'unplug':True},{'fail_restore':True}):
            s,dll=self.session(**kwargs)
            with self.assertRaises(DriverError): s.read_volvo(0x50,'Fault-code list')
            self.assertIn('error',s.volvo_results[-1]['status'])
            s.close()

    def test_pre_stopped_read_does_not_switch_or_transmit(self):
        s,dll=self.session()
        stop=threading.Event();stop.set(); n=len(dll.sent)
        result=s.read_volvo(0x50,'Fault-code list',stop)
        self.assertEqual(len(dll.sent),n)
        self.assertEqual(dll.connections,[6])
        self.assertIsNone(result['codes'])
        s.close()

    def test_invalid_request_rejected_before_channel_close(self):
        s,dll=self.session()
        before=list(dll.calls)
        with self.assertRaises(ValueError): s.read_volvo(0x50,'clear')
        self.assertEqual(dll.calls,before)
        s.close()

    def test_silent_raw_read_is_bounded_unknown_and_restores(self):
        s, dll = self.session()
        original = dll.PassThruWriteMsgs.call
        def silent(*args):
            result = original(*args)
            if dll.protocol == 5:
                dll.queued = []
            return result
        dll.PassThruWriteMsgs.call = silent
        result = s.read_volvo(0x50, 'Fault-code list')
        self.assertIsNone(result['codes'])
        self.assertEqual(result['frames'], [])
        self.assertTrue(result['transport']['obd_restored'])
        s.close()

    def test_stop_after_raw_transmit_saves_partial_and_restores(self):
        s, dll = self.session()
        stop = threading.Event()
        original = dll.PassThruWriteMsgs.call
        def stop_after_write(*args):
            result = original(*args)
            if dll.protocol == 5:
                stop.set()
            return result
        dll.PassThruWriteMsgs.call = stop_after_write
        result = s.read_volvo(0x50, 'Fault-code list', stop)
        self.assertIn('stopped', result['status'])
        self.assertIsNone(result['codes'])
        self.assertTrue(result['transport']['obd_restored'])
        self.assertEqual(dll.connections, [6, 5, 6])
        s.close()

    def test_capture_flood_is_bounded_and_not_a_clean_scan(self):
        s, dll = self.session()
        original = dll.PassThruReadMsgs.call
        def flood(channel, buffer, count, timeout):
            if dll.protocol != 5:
                return original(channel, buffer, count, timeout)
            msg = raw_message(0x400003, bytes.fromhex('CD 50 EE 1B 00 00 00 00'))
            msg.RxStatus = 0x100
            for i in range(16): buffer[i] = msg
            set_u32(count, 16)
            return 0
        dll.PassThruReadMsgs.call = flood
        result = s.read_volvo(0x50, 'Fault-code list')
        self.assertIsNone(result['codes'])
        self.assertTrue(result['capture_truncated'])
        self.assertEqual(len(result['frames']), 256)
        s.close()

    def test_simulation_and_real_samples_remain_distinct_in_export(self):
        s=Session(Simulator());s.open();s.discover();s.snapshot([12])
        r=s.read_volvo(0x50,'Fault-code list')
        self.assertEqual(r['source'],'simulation')
        self.assertEqual(r['codes'],['1234'])
        self.assertEqual(len(s.samples),1)
        json.dumps(s.report())
        s.close()


if __name__=='__main__': unittest.main()
