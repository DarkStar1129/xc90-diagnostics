"""Recorded identity shapes, bounded inventory, and serialized voltage monitoring."""
import ctypes as C
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_workbench import Fake29DLL, Clock, set_u32
from test_volvo_uds import identity, reply
from xc90 import volvo_uds as uds
from xc90.j2534 import J2534, Message, DriverError
from xc90.session import Session, Simulator
from xc90.inventory import inventory_row
from xc90.voltage import VoltageState
from tk_test_support import application
from xc90.review import render_review, validate_report


class InventoryTests(unittest.TestCase):
    def session(self):
        s = Session(Simulator()); s.open(); self.addCleanup(s.close)
        return s

    def test_targets_allow_four_identities_and_one_recorded_fault_read(self):
        for target in (1, 0x1A, 0x32):
            self.assertEqual(uds.operations_for(target), ('Identification', uds.MODULES[target]+' fault codes'))
            requests = uds.requests_for(target, 'Identification')
            self.assertEqual({r.hex() for r in requests}, {'22f110', '22f191', '22f18c', '22f188'})
            for payload in requests:
                uds.validate_request(target, payload)
            uds.validate_request(target,bytes.fromhex('190220'))
            for payload in ('1902FF', '22f120', '2701', '2ef191', '14000000', '1003'):
                with self.assertRaises(ValueError): uds.validate_request(target, bytes.fromhex(payload))
            self.assertIn('0.1.13 car test', uds.validation_for(target, 'Identification'))

    def test_recorded_hardware_fields(self):
        for target, value in ((1, b'30793447 AA'), (0x1A, b'30783198 AA'), (0x32, b'30798171   ')):
            decoded = uds.decode_response(target, bytes.fromhex('22f191'), identity(text=value))
            self.assertEqual(decoded['value'], value.decode().strip())

    def test_scan_six_targets_24_requests_and_exports(self):
        s = self.session()
        original = s.transport.uds_request
        s.transport.uds_request = Mock(wraps=original)
        result = s.scan_modules()
        self.assertEqual(s.transport.uds_request.call_count, 24)
        self.assertEqual([r['target'] for r in result['modules']], ['10', '50', '18', '01', '1A', '32'])
        self.assertTrue(all(r['status'] == 'Identified (4/4)' for r in result['modules']))
        self.assertTrue(all(r['source'] == 'simulation' for r in result['modules']))
        exported = json.loads(json.dumps(s.report()))
        self.assertEqual(exported['module_scans'][0], result)
        self.assertEqual(len(exported['volvo_diagnostics']), 6)
        self.assertIn('RECORDED MODULE SCANS', render_review(exported))

    def test_missing_one_did_is_partial_and_missing_all_is_unknown(self):
        s = self.session(); original = s.transport.uds_request
        def read(target, payload, **kw):
            if target == 1 or (target == 0x32 and payload == bytes.fromhex('22f18c')):
                return {}
            return original(target, payload, **kw)
        s.transport.uds_request = read
        rows = {r['target']: r for r in s.scan_modules()['modules']}
        self.assertEqual(rows['01']['status'], 'No reply; presence unknown')
        self.assertEqual(rows['32']['status'], 'Partial identity (3/4)')
        self.assertNotIn('F18C', rows['32']['fields'])

    def test_negative_and_wrong_source_are_not_identified(self):
        s = self.session()
        s.transport.uds_request = lambda t, p, **kw: {0x18DAF100 | t: bytes.fromhex('7f2231')}
        self.assertTrue(all(r['status'] == 'Reply received; identity unknown' for r in s.scan_modules()['modules']))
        s.transport.uds_request = lambda t, p, **kw: {0x18DAF177: identity()}
        self.assertTrue(all(r['status'] == 'No reply; presence unknown' for r in s.scan_modules()['modules']))

    def test_stop_does_not_start_any_requests(self):
        s = self.session(); stop = threading.Event(); stop.set()
        s.transport.uds_request = Mock()
        result = s.scan_modules(stop)
        s.transport.uds_request.assert_not_called()
        self.assertEqual(len(result['modules']), 6)
        self.assertTrue(all(r['status'] == 'not checked; stopped' for r in result['modules']))

    def test_transport_failure_preserves_partial_module_and_aborts(self):
        s = self.session(); original = s.transport.uds_request
        def read(target, payload, **kw):
            if target == 1 and payload == bytes.fromhex('22f191'):
                raise DriverError('synthetic unplug')
            return original(target, payload, **kw)
        s.transport.uds_request = read
        with self.assertRaises(DriverError): s.scan_modules()
        result = s.report()['module_scans'][-1]
        self.assertEqual(result['status'], 'transport error; partial scan')
        self.assertEqual(result['modules'][3]['status'], 'Partial identity (1/4)')
        self.assertEqual(result['modules'][3]['operation_status'], 'transport error; unknown')
        self.assertEqual(result['modules'][4]['status'], 'not checked; scan aborted')
        self.assertEqual(len(result['modules']), 6)


class InventoryDLL(Fake29DLL):
    """Assert new targets use their own exact filter and retain OBD configuration."""
    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        p = C.cast(pattern, C.POINTER(Message)).contents
        address = int.from_bytes(bytes(p.Data[:4]), 'big')
        if address == 0x18DAF110:
            return super().StartMsgFilter(channel, kind, mask, pattern, flow, pointer)
        target = address & 255
        assert target in (1, 0x1A, 0x32)
        assert (channel, kind) == (23, 3)
        for ptr, expected, flags in ((mask, 0xFFFFFFFF, 0x100),
                (pattern, 0x18DAF100 | target, 0x100), (flow, 0x18DA00F1 | (target << 8), 0x140)):
            m = C.cast(ptr, C.POINTER(Message)).contents
            assert (m.ProtocolID, m.DataSize, m.TxFlags) == (6, 4, flags)
            assert int.from_bytes(bytes(m.Data[:4]), 'big') == expected
        self.filter_count += 1
        set_u32(pointer, self.filter_count)
        return 0

    def WriteMsgs(self, channel, pointer, count, timeout):
        m = C.cast(pointer, C.POINTER(Message)).contents
        data = bytes(m.Data[:m.DataSize])
        address = int.from_bytes(data[:4], 'big')
        if address == 0x18DB33F1:
            return super().WriteMsgs(channel, pointer, count, timeout)
        assert address in (0x18DA01F1, 0x18DA1AF1, 0x18DA32F1)
        assert data[4:] == bytes.fromhex('22f191')
        self.sent.append(data)
        self.queued = [reply(0x18DAF100 | ((address >> 8) & 255), identity())]
        set_u32(count, 1)
        return 0


class NewTargetTransportTests(unittest.TestCase):
    def test_each_target_correlates_and_restores_original_obd_filters(self):
        fake = InventoryDLL(); driver = J2534('fake.dll', dll=fake, clock=Clock())
        driver.open(); self.addCleanup(driver.close)
        for target in (1, 0x1A, 0x32):
            response = driver.uds_request(target, bytes.fromhex('22f191'))
            self.assertEqual(list(response), [0x18DAF100 | target])
            self.assertEqual(driver.filters, [1])
            self.assertEqual(driver.filter_pairs, [(0x18DAF110, 0x18DA10F1)])
            self.assertIn(0x18DAF110, driver.request(bytes.fromhex('010c')))
        self.assertEqual(fake.calls.count('connect'), 1)


class VoltageTests(unittest.TestCase):
    def test_separate_sources_age_stale_disconnected_and_simulation(self):
        state = VoltageState()
        self.assertIn('not sampled', state.display('ecu', 0, False)[1])
        state.update('adapter', 12.44, 'hardware', 10, 'Adapter supply')
        state.update('ecu', 12.2, 'simulation', 12, 'ECU 18DAF110 PID 42')
        self.assertEqual(state.display('adapter', 14, True)[0], '12.44 V')
        self.assertIn('recent, 4.0s', state.display('adapter', 14, True)[1])
        self.assertIn('stale', state.display('adapter', 16, True)[1])
        self.assertIn('disconnected', state.display('adapter', 16, False)[1])
        self.assertIn('SIMULATED', state.display('ecu', 14, True)[1])
        self.assertIn('18DAF110', state.display('ecu', 14, True)[1])
        self.assertEqual(state.display('ecu', 14, True)[0], '12.20 V')

    def test_invalid_sample_clears_prior_number(self):
        for value in (None, float('nan'), float('inf'), -1, 0, 61, True, '12.3'):
            state = VoltageState(); state.update('adapter', 12.4, 'hardware', 0, 'Adapter supply')
            state.update('adapter', value, 'hardware', 1, 'Adapter supply')
            self.assertEqual(state.display('adapter', 2, True)[0], '-- V')
            self.assertIn('unavailable', state.display('adapter', 2, True)[1])

    def test_sampling_failure_retained_and_exported_without_old_voltage(self):
        s = Session(Simulator()); s.open(); self.addCleanup(s.close)
        self.assertEqual(s.sample_adapter_voltage()['value'], 13.9)
        s.transport.voltage = Mock(side_effect=RuntimeError('not supported'))
        self.assertIsNone(s.sample_adapter_voltage()['value'])
        report = json.loads(json.dumps(s.report()))
        self.assertEqual(len(report['adapter_voltage_samples']), 2)
        self.assertIn('unavailable', render_review(report))
        self.assertEqual(report['adapter_voltage_samples'][-1]['detail'], 'not supported')

    def test_retention_is_bounded_and_drops_counted(self):
        s = Session(Simulator()); s.open(); self.addCleanup(s.close)
        for _ in range(2002): s.sample_adapter_voltage()
        self.assertEqual(len(s.report()['adapter_voltage_samples']), 2000)
        self.assertEqual(s.report()['dropped_older_voltage_samples'], 2)

    def app(self):
        Application = application()
        app = Application.__new__(Application)
        app.voltage_state = VoltageState(); app.voltage_widgets = {'adapter': (Mock(), Mock())}
        app.connected = True; app.busy = app.closing = app.voltage_pending = False
        app.next_voltage_at = 0; app.executor = Mock(); app.session = Mock(); app.post = Mock()
        return app

    def test_poll_schedules_serial_worker_only_once_not_ui_driver_call(self):
        app = self.app()
        with patch('xc90.ui.time.monotonic', return_value=10):
            app.poll_voltage(); app.poll_voltage()
        app.executor.submit.assert_called_once()
        app.session.sample_adapter_voltage.assert_not_called()
        self.assertTrue(app.voltage_pending)
        app.executor.submit.call_args[0][0]()
        app.session.sample_adapter_voltage.assert_called_once()
        self.assertEqual(app.post.call_args[0][0], 'voltage')

    def test_no_poll_while_busy_closing_disconnected_or_before_interval(self):
        for attr, value in (('busy', True), ('closing', True), ('connected', False), ('next_voltage_at', 11)):
            app = self.app(); setattr(app, attr, value)
            with patch('xc90.ui.time.monotonic', return_value=10): app.poll_voltage()
            app.executor.submit.assert_not_called()

    def test_imported_new_fields_validated(self):
        for value in ({'module_scans': [{'modules': [None]}]}, {'adapter_voltage_samples': 'bad'},
                      {'module_scans': [{'modules': [{'fields': []}]}]}):
            with self.assertRaises(ValueError): validate_report(dict(application='XC90 Workbench', **value))


if __name__ == '__main__': unittest.main()
