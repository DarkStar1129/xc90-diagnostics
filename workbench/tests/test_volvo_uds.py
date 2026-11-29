"""Recorded payload regressions plus synthetic adapter failure/correlation cases."""
import ctypes as C
import json
import threading
import unittest

from test_workbench import Fake29DLL, Clock, set_u32
from xc90 import volvo_uds as uds
from xc90.j2534 import J2534, Message, DriverError, make_message
from xc90.session import Session, Simulator


def identity(did=0xF191, text=b'30786890  A'):
    return b'\x62' + did.to_bytes(2, 'big') + text.ljust(uds.IDENTITY[did][1], b'\0')


def reply(address, data):
    m = make_message(address, data, 29)
    m.RxStatus = 0x100
    return m


class DecoderTests(unittest.TestCase):
    def test_recorded_cem_hardware(self):
        data = bytes.fromhex('62F191333037383638393020204100000000000000000000000000')
        self.assertEqual(uds.decode_response(0x50, bytes.fromhex('22F191'), data)['value'], '30786890  A')

    def test_recorded_ecm_fault_and_raw_status(self):
        r = uds.decode_response(0x10, uds.DTC_REQUEST, bytes.fromhex('5902FEC120876C'))
        self.assertEqual(r['codes'], [{'code': 'ECM-U012087', 'base_code': 'U0120',
            'failure_type_hex': '87', 'raw_dtc_hex': 'C12087', 'status_hex': '6C'}])
        self.assertEqual(r['status_availability_mask_hex'], 'FE')
        self.assertEqual(r['requested_status_mask_hex'], '0C')

    def test_empty_faults_require_complete_header(self):
        self.assertEqual(uds.decode_response(0x10, uds.DTC_REQUEST, bytes.fromhex('5902FE'))['codes'], [])
        for data in ('', '5902', '5902FEC1', '5902FEC12087', '7F1912', '7F1978'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                uds.decode_response(0x10, uds.DTC_REQUEST, bytes.fromhex(data))

    def test_multiple_fault_records(self):
        r = uds.decode_response(0x10, uds.DTC_REQUEST, bytes.fromhex('5902FE04300060C120876C'))
        self.assertEqual([c['code'] for c in r['codes']], ['ECM-P043000', 'ECM-U012087'])

    def test_identity_length_ascii_and_padding(self):
        request = bytes.fromhex('22F191')
        for data in (identity()[:-1], identity()+b'\0', identity(text=b'\0'),
                     identity(text=b'A\0B'), identity(text=b'A\xffB'), b'\x62\xF1\x91'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                uds.decode_response(0x50, request, data)

    def test_full_did_and_negative_correlation(self):
        req = bytes.fromhex('22F191')
        self.assertFalse(uds.matches(req, identity(0xF188)))
        self.assertFalse(uds.matches(req, bytes.fromhex('7F1912')))
        self.assertTrue(uds.matches(req, bytes.fromhex('7F2278')))
        self.assertFalse(uds.matches(req, bytes.fromhex('7F227800')))

    def test_only_recorded_reads_allowed(self):
        for target in (0x10, 0x50):
            for req in uds.requests_for(target, 'Identification'):
                uds.validate_request(target, req)
        for target, data in ((0x50,'19020C'),(0x11,'22F191'),(0x10,'22F190'),
                             (0x10,'1902FF'),(0x10,'2701'),(0x10,'14000000'),
                             (0x50,'2EF191'),(0x10,'1003'),(0x10,'1101')):
            with self.subTest(target=target, data=data), self.assertRaises(ValueError):
                uds.validate_request(target, bytes.fromhex(data))
        with self.assertRaises(ValueError): uds.requests_for(0x50,'ECM fault codes')
        with self.assertRaises(ValueError): uds.validate_request(0x10, bytearray.fromhex('22F191'))


class UdsDLL(Fake29DLL):
    def __init__(self, scenario='good'):
        self.scenario, self.later = scenario, []
        self.stopped_filters = []
        super().__init__()

    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        pattern_msg = C.cast(pattern, C.POINTER(Message)).contents
        address = int.from_bytes(bytes(pattern_msg.Data[:4]), 'big')
        if address == 0x18DAF110:
            return super().StartMsgFilter(channel, kind, mask, pattern, flow, pointer)
        self.filter_count += 1
        assert (channel, kind, address) == (23, 3, 0x18DAF150)
        for ptr, expected, flags in ((mask,0xFFFFFFFF,0x100),
                                     (pattern,0x18DAF150,0x100),(flow,0x18DA50F1,0x140)):
            msg = C.cast(ptr,C.POINTER(Message)).contents
            assert (msg.ProtocolID,msg.DataSize,msg.TxFlags) == (6,4,flags)
            assert int.from_bytes(bytes(msg.Data[:4]),'big') == expected
        if self.scenario == 'filter_error': return 7
        set_u32(pointer,self.filter_count)
        return 0

    def StopMsgFilter(self, channel, fid):
        self.stopped_filters.append(fid)
        if fid > 1 and self.scenario == 'cleanup_error': return 7
        return super().StopMsgFilter(channel,fid)

    def WriteMsgs(self, channel, pointer, count, timeout):
        m = C.cast(pointer,C.POINTER(Message)).contents
        data = bytes(m.Data[:m.DataSize])
        address = int.from_bytes(data[:4], 'big')
        if address == 0x18DB33F1:
            return super().WriteMsgs(channel,pointer,count,timeout)
        assert (m.ProtocolID,m.TxFlags) == (6,0x140)
        assert address in (0x18DA10F1,0x18DA50F1)
        self.sent.append(data)
        target = (address >> 8) & 255
        req = data[4:]
        uds.validate_request(target,req)
        response = identity(int.from_bytes(req[1:],'big')) if req[0]==0x22 else bytes.fromhex('5902FEC120876C')
        aid = 0x18DAF100 | target
        self.queued, self.later = [], []
        if self.scenario == 'wrong_target': self.queued = [reply(0x18DAF150 if target==0x10 else 0x18DAF110,response)]
        elif self.scenario == 'wrong_did': self.queued = [reply(aid,identity(0xF188))]
        elif self.scenario == 'negative': self.queued = [reply(aid,bytes([0x7F,req[0],0x12]))]
        elif self.scenario == 'silent': pass
        elif self.scenario in ('pending','pending_only'):
            self.queued = [reply(aid,bytes([0x7F,req[0],0x78]))]
            if self.scenario == 'pending': self.later = [reply(aid,response)]
        else: self.queued = [reply(aid,response)]
        set_u32(count,1)
        return 0

    def ReadMsgs(self, channel, buffer, count, timeout):
        result = super().ReadMsgs(channel,buffer,count,timeout)
        if self.later:
            self.queued,self.later = self.later,[]
        return result


class TransportTests(unittest.TestCase):
    def driver(self, scenario='good'):
        fake=UdsDLL(scenario); driver=J2534('fake.dll',dll=fake,clock=Clock())
        driver.open(); self.addCleanup(driver.close)
        return driver,fake

    def test_physical_ecm_reuses_filter_and_obd_still_works(self):
        d,f=self.driver()
        r=d.uds_request(0x10,uds.DTC_REQUEST)
        self.assertEqual(r[0x18DAF110],bytes.fromhex('5902FEC120876C'))
        self.assertEqual(f.sent[-1],bytes.fromhex('18DA10F119020C'))
        self.assertEqual(f.filter_count,1)
        self.assertIn(0x18DAF110,d.request(bytes.fromhex('010C')))
        self.assertEqual(f.calls.count('connect'),1)

    def test_cem_filter_removed_and_obd_configuration_unchanged(self):
        d,f=self.driver(); before=list(d.filters)
        r=d.uds_request(0x50,bytes.fromhex('22F191'))
        self.assertEqual(uds.decode_response(0x50,bytes.fromhex('22F191'),r[0x18DAF150])['value'],'30786890  A')
        self.assertEqual(d.filters,before)
        self.assertEqual(f.stopped_filters,[2])
        self.assertEqual(d.filter_pairs,[(0x18DAF110,0x18DA10F1)])
        self.assertEqual(d.request_id,0x18DB33F1)
        self.assertIn(0x18DAF110,d.request(bytes.fromhex('010C')))
        self.assertEqual(f.calls.count('connect'),1)

    def test_pending_then_final_in_later_read(self):
        d,f=self.driver('pending')
        r=d.uds_request(0x10,uds.DTC_REQUEST)
        self.assertEqual(r[0x18DAF110],bytes.fromhex('5902FEC120876C'))
        self.assertEqual(d.request_records[-1]['read_calls'],2)
        self.assertEqual(d.request_records[-1]['discard_reasons']['response pending'],1)

    def test_wrong_target_wrong_did_silence_pending_only_are_unknown(self):
        for scenario in ('wrong_target','wrong_did','silent','pending_only'):
            with self.subTest(scenario=scenario):
                d,f=self.driver(scenario)
                self.assertEqual(d.uds_request(0x50,bytes.fromhex('22F191'),timeout=0.3),{})
                self.assertEqual(d.request_records[-1]['completion_reason'],'response deadline')
                self.assertEqual(d.filters,[1])

    def test_negative_reply_is_retained(self):
        d,f=self.driver('negative')
        self.assertEqual(d.uds_request(0x10,uds.DTC_REQUEST)[0x18DAF110],bytes.fromhex('7F1912'))

    def test_disallowed_request_never_transmits_or_adds_filter(self):
        d,f=self.driver(); before=list(f.calls)
        with self.assertRaises(ValueError): d.uds_request(0x50,uds.DTC_REQUEST)
        with self.assertRaises(ValueError): d.request(bytes.fromhex('22F191'))
        self.assertEqual(f.calls,before); self.assertEqual(f.sent,[])
        self.assertEqual(f.filter_count,1)

    def test_cem_filter_failure_never_transmits(self):
        d,f=self.driver('filter_error')
        with self.assertRaises(DriverError): d.uds_request(0x50,bytes.fromhex('22F191'))
        self.assertEqual(f.sent,[]); self.assertEqual(d.filters,[1])

    def test_cleanup_failure_is_error_and_handle_retained(self):
        d,f=self.driver('cleanup_error')
        with self.assertRaises(DriverError): d.uds_request(0x50,bytes.fromhex('22F191'))
        self.assertEqual(d.filters,[1,2])
        f.scenario='good'; d.close()
        self.assertEqual(f.stopped_filters.count(2),2)

    def test_read_error_cleans_up_temporary_filter(self):
        d,f=self.driver(); f.unplug=True
        with self.assertRaises(DriverError): d.uds_request(0x50,bytes.fromhex('22F191'))
        self.assertEqual(d.filters,[1]); self.assertEqual(f.stopped_filters,[2])

    def test_stop_before_transmit(self):
        d,f=self.driver(); stop=threading.Event();stop.set()
        self.assertEqual(d.uds_request(0x50,bytes.fromhex('22F191'),stop=stop),{})
        self.assertEqual(f.sent,[]); self.assertEqual(f.filter_count,1)

    def test_stop_during_pending_read_cleans_filter(self):
        d,f=self.driver('pending_only'); stop=threading.Event()
        original=f.PassThruReadMsgs.call
        def read(*args):
            result=original(*args); stop.set(); return result
        f.PassThruReadMsgs.call=read
        self.assertEqual(d.uds_request(0x50,bytes.fromhex('22F191'),stop=stop),{})
        self.assertEqual(d.request_records[-1]['completion_reason'],'stopped')
        self.assertEqual(d.filters,[1])


class SessionTests(unittest.TestCase):
    def session(self):
        s=Session(Simulator());s.open();self.addCleanup(s.close);return s

    def test_simulated_identities_faults_and_export(self):
        s=self.session()
        for target in (0x10,0x50):
            r=s.read_volvo_uds(target,'Identification')
            self.assertEqual(len(r['responses']),4)
            self.assertEqual(r['status'],'read complete')
            self.assertIn('SIM-',uds.format_result(r))
        r=s.read_volvo_uds(0x10,'ECM fault codes')
        self.assertEqual(r['responses'][0]['codes'][0]['code'],'ECM-P012345')
        report=json.loads(json.dumps(s.report()))
        self.assertEqual(len(report['volvo_diagnostics']),3)
        self.assertTrue(all(r['source']=='simulation' for r in report['volvo_diagnostics']))

    def test_silence_does_not_reuse_old_codes(self):
        s=self.session();s.read_volvo_uds(0x10,'ECM fault codes')
        s.transport.uds_request=lambda *a,**kw: {}
        r=s.read_volvo_uds(0x10,'ECM fault codes')
        self.assertIn('unknown',r['status'])
        self.assertNotIn('codes',r['responses'][0])
        self.assertIn('no response',uds.format_result(r))

    def test_partial_identities_are_individually_reported(self):
        s=self.session(); original=s.transport.uds_request
        s.transport.uds_request=lambda t,p,**kw: {} if p==bytes.fromhex('22F18C') else original(t,p,**kw)
        r=s.read_volvo_uds(0x50,'Identification')
        self.assertIn('incomplete',r['status'])
        self.assertEqual(sum(x['status']=='decoded' for x in r['responses']),3)

    def test_stopped_and_transport_failure_preserve_report(self):
        s=self.session(); stop=threading.Event();stop.set()
        r=s.read_volvo_uds(0x10,'Identification',stop)
        self.assertIn('stopped',r['status']);self.assertEqual(r['responses'],[])
        def fail(*a,**kw): raise DriverError('synthetic failure')
        s.transport.uds_request=fail
        with self.assertRaises(DriverError): s.read_volvo_uds(0x10,'ECM fault codes')
        self.assertIn('transport error',s.report()['volvo_diagnostics'][-1]['status'])


if __name__=='__main__': unittest.main()
