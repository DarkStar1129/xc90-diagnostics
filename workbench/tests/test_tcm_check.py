import ctypes as C
import json
import threading
import unittest

from test_volvo_uds import UdsDLL, identity, reply
from test_workbench import Clock, set_u32
from xc90 import volvo_uds as uds
from xc90.j2534 import J2534, Message, DriverError
from xc90.session import Session, Simulator


class TcmDLL(UdsDLL):
    def StartMsgFilter(self, channel, kind, mask, pattern, flow, pointer):
        m=C.cast(pattern,C.POINTER(Message)).contents
        if bytes(m.Data[:4]) != bytes.fromhex('18DAF118'):
            return super().StartMsgFilter(channel,kind,mask,pattern,flow,pointer)
        assert (channel,kind)==(23,3)
        for ptr, expected, flags in ((mask,0xFFFFFFFF,0x100),(pattern,0x18DAF118,0x100),(flow,0x18DA18F1,0x140)):
            x=C.cast(ptr,C.POINTER(Message)).contents
            assert (x.ProtocolID,x.DataSize,x.TxFlags)==(6,4,flags)
            assert int.from_bytes(bytes(x.Data[:4]),'big')==expected
        self.filter_count+=1
        if self.scenario=='filter_error':return 7
        set_u32(pointer,self.filter_count);return 0

    def WriteMsgs(self, channel, pointer, count, timeout):
        m=C.cast(pointer,C.POINTER(Message)).contents
        data=bytes(m.Data[:m.DataSize])
        if data[:4]!=bytes.fromhex('18DA18F1'):
            return super().WriteMsgs(channel,pointer,count,timeout)
        assert (m.ProtocolID,m.TxFlags)==(6,0x140)
        self.sent.append(data);req=data[4:];uds.validate_request(0x18,req)
        response=identity(int.from_bytes(req[1:],'big'),b'30735597 AA') if req[0]==0x22 else bytes.fromhex('5902FF')
        self.queued=[] if self.scenario=='silent' else [reply(0x18DAF110 if self.scenario=='wrong_target' else 0x18DAF118,response)]
        set_u32(count,1);return 0


class TcmTests(unittest.TestCase):
    def driver(self,scenario='good'):
        f=TcmDLL(scenario);d=J2534('fake.dll',dll=f,clock=Clock());d.open()
        self.addCleanup(d.close);return d,f

    def test_recorded_identity_bytes(self):
        records={0xF110:'30774456 AB',0xF191:'30735597 AA',0xF188:'31216194 AB'}
        for did,value in records.items():
            r=uds.decode_response(0x18,b'\x22'+did.to_bytes(2,'big'),identity(did,value.encode()))
            self.assertEqual(r['value'],value)

    def test_tcm_fault_mask_and_module_label(self):
        req=uds.requests_for(0x18,'TCM fault codes')[0]
        self.assertEqual(req,bytes.fromhex('190220'))
        self.assertEqual(uds.decode_response(0x18,req,bytes.fromhex('5902FF'))['codes'],[])
        r=uds.decode_response(0x18,req,bytes.fromhex('5902FF01234520'))
        self.assertEqual(r['codes'][0]['code'],'TCM-P012345')
        self.assertEqual(r['requested_status_mask_hex'],'20')
        self.assertIn('TCM',r['scope'])

    def test_expanded_ecm_exact_mask(self):
        req=uds.requests_for(0x10,'ECM broader faults')[0]
        self.assertEqual(req,bytes.fromhex('19022E'))
        r=uds.decode_response(0x10,req,bytes.fromhex('5902FE04300060C120876C'))
        self.assertEqual(r['requested_status_mask_hex'],'2E')
        self.assertEqual(len(r['codes']),2)

    def test_target_specific_allowlists(self):
        for t,data in ((0x18,'19020C'),(0x18,'19022E'),(0x18,'22D10E'),(0x18,'1902FF'),
                       (0x50,'190220'),(0x10,'190220'),(0x18,'14000000'),(0x18,'2701'),(0x18,'2EF191')):
            with self.subTest(t=t,data=data),self.assertRaises(ValueError):uds.validate_request(t,bytes.fromhex(data))
        self.assertEqual(uds.operations_for(0x18),('Identification','TCM fault codes','TCM parameter snapshot (raw)','TCM oil candidate (raw)'))
        self.assertEqual(uds.operations_for(0x50),('Identification',))

    def test_tcm_filter_cleanup_then_engine_read(self):
        d,f=self.driver();s=Session(d)
        s.discover();r=s.read_volvo_uds(0x18,'Identification')
        self.assertEqual(r['module'],'TCM');self.assertEqual(r['status'],'read complete')
        self.assertEqual(d.filters,[1]);self.assertEqual(len(f.stopped_filters),4)
        self.assertEqual(len(s.snapshot([12])),1)
        self.assertEqual(f.calls.count('connect'),1)
        self.assertTrue(any(x[:4]==bytes.fromhex('18DA18F1') for x in f.sent))

    def test_silence_wrong_responder_and_cleanup_failure(self):
        for scenario in ('silent','wrong_target'):
            d,f=self.driver(scenario)
            self.assertEqual(d.uds_request(0x18,bytes.fromhex('22F191'),timeout=.3),{})
            self.assertEqual(d.filters,[1])
        d,f=self.driver('cleanup_error')
        with self.assertRaises(DriverError):d.uds_request(0x18,bytes.fromhex('22F191'))
        self.assertEqual(d.filters,[1,2]);f.scenario='good'


class GuidedTests(unittest.TestCase):
    def session(self):
        s=Session(Simulator());s.open();s.discover();self.addCleanup(s.close);return s

    def test_full_check_order_and_fresh_obd(self):
        s=self.session();r=s.diagnostic_check()
        self.assertEqual(r['status'],'complete; all checks passed')
        self.assertTrue(r['obd_after_verified'])
        self.assertEqual(len(r['steps']),8)
        self.assertEqual(len(s.volvo_results),6)
        self.assertEqual(len(s.samples),4)
        self.assertEqual([x['kind'] for x in r['steps']],['engine']+['volvo']*6+['engine'])
        self.assertEqual(r['steps'][3]['module'],'TCM')
        report=json.loads(json.dumps(s.report()))
        self.assertEqual(report['diagnostic_checks'][0]['source'],'simulation')
        self.assertTrue(report['diagnostic_checks'][0]['finished_utc'])

    def test_fake_driver_complete_check_and_original_filters(self):
        f=TcmDLL();s=Session(J2534('fake.dll',dll=f,clock=Clock()))
        s.open();self.addCleanup(s.close);s.discover()
        r=s.diagnostic_check()
        self.assertEqual(r['status'],'complete; all checks passed')
        self.assertEqual(s.transport.filters,[1])
        self.assertEqual(f.calls.count('connect'),1)
        self.assertEqual(f.sent[-2:], [bytes.fromhex('18DB33F1010C'),bytes.fromhex('18DB33F10142')])

    def test_failed_baseline_prevents_volvo_transmissions(self):
        s=self.session();s.transport.request=lambda *a,**k:{}
        r=s.diagnostic_check()
        self.assertIn('baseline failed',r['status']);self.assertEqual(len(s.volvo_results),0)
        self.assertFalse(r['obd_after_verified'])

    def test_silent_tcm_skips_faults_and_checks_engine_after(self):
        s=self.session();original=s.transport.uds_request
        s.transport.uds_request=lambda t,p,**kw:{} if t==0x18 else original(t,p,**kw)
        r=s.diagnostic_check()
        self.assertTrue(r['obd_after_verified']);self.assertIn('unknown',r['status'])
        self.assertEqual(r['steps'][4]['kind'],'skipped')
        self.assertNotIn('codes',r['steps'][3]['result']['responses'][0])

    def test_failed_after_check_not_hidden_by_good_baseline(self):
        s=self.session();old=s.transport.request;calls=[]
        def request(p,**kw):
            calls.append(p)
            return old(p,**kw) if len(calls)<=2 else {}
        s.transport.request=request
        r=s.diagnostic_check()
        self.assertFalse(r['obd_after_verified']);self.assertIn('failed',r['status'])
        self.assertEqual(len(s.samples),2)

    def test_stop_before_and_during_reads(self):
        s=self.session();stop=threading.Event();stop.set()
        r=s.diagnostic_check(stop)
        self.assertEqual(r['steps'],[]);self.assertIn('stopped',r['status'])
        stop.clear();orig=s.transport.uds_request;calls=[]
        def req(t,p,**kw):
            calls.append(p);stop.set();return orig(t,p,**kw)
        s.transport.uds_request=req;r=s.diagnostic_check(stop)
        self.assertIn('stopped',r['status']);self.assertEqual(len(calls),1)
        self.assertEqual(len(s.samples),2);self.assertFalse(r['obd_after_verified'])

    def test_transport_error_preserves_partial_report(self):
        s=self.session()
        def fail(*a,**k):raise DriverError('test error')
        s.transport.uds_request=fail
        with self.assertRaises(DriverError):s.diagnostic_check()
        r=s.report()['diagnostic_checks'][-1]
        self.assertIn('transport error',r['status']);self.assertTrue(r['finished_utc'])
        self.assertEqual(len(s.volvo_results),1)
        self.assertFalse(r['obd_after_verified'])


if __name__=='__main__':unittest.main()
