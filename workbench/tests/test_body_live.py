import ctypes as C
import threading
import unittest
from unittest.mock import patch
from test_workbench import Fake29DLL, Fn, set_u32
from xc90.j2534 import J2534, Message, DriverError
from xc90.body_live import capture, message, ConfigList
from xc90.session import Session

class BodyDLL(Fake29DLL):
    def __init__(self, failure=None, bad=False):
        super().__init__();self.body=False;self.failure=failure;self.bad=bad;self.configs=[]
        self.PassThruStartPeriodicMsg=Fn(self.StartPeriodic)
        self.PassThruStopPeriodicMsg=Fn(self.StopPeriodic)
    def ReadVersion(self,device,fw,dll,api):
        fw.value,dll.value,api.value=b'fake',b'MongoosePro JLR J2534 Library v1.1.16.0',b'04.04'
        return 0
    def Connect(self,device,protocol,flags,baud,pointer):
        self.body=protocol==0x8004
        if not self.body:return super().Connect(device,protocol,flags,baud,pointer)
        assert (flags,baud)==(0x100,125000)
        self.calls.append('body-connect');set_u32(pointer,24)
        return 7 if self.failure=='connect' else 0
    def Ioctl(self,ident,op,incoming,outgoing):
        if self.body and op==2:
            data=C.cast(incoming,C.POINTER(ConfigList)).contents
            self.configs.append([(x.Parameter,x.Value) for x in data.ConfigPtr[:data.NumOfParams]])
            return 7 if self.failure=='config' else 0
        if self.body and op==8:return 0
        return super().Ioctl(ident,op,incoming,outgoing)
    def StartMsgFilter(self,ch,kind,mask,pattern,flow,pointer):
        if not self.body:return super().StartMsgFilter(ch,kind,mask,pattern,flow,pointer)
        assert kind==1 and flow is None
        for p in (mask,pattern):
            m=C.cast(p,C.POINTER(Message)).contents
            assert (m.ProtocolID,m.TxFlags)==(0x8004,0x100)
            assert bytes(m.Data[:m.DataSize])==bytes.fromhex('00000001')
        set_u32(pointer,33)
        return 7 if self.failure=='filter' else 0
    def StartPeriodic(self,ch,ptr,ident,interval):
        m=C.cast(ptr,C.POINTER(Message)).contents
        assert interval==4000 and m.ProtocolID==0x8004
        assert bytes(m.Data[:m.DataSize])==bytes.fromhex('000FFFFED800000000000000')
        self.calls.append('start-periodic');set_u32(ident,44)
        return 7 if self.failure=='periodic' else 0
    def StopPeriodic(self,ch,ident):
        assert (ch,ident)==(24,44)
        self.calls.append('stop-periodic')
        return 7 if self.failure=='cleanup' else 0
    def WriteMsgs(self,ch,ptr,count,timeout):
        if not self.body:return super().WriteMsgs(ch,ptr,count,timeout)
        m=C.cast(ptr,C.POINTER(Message)).contents;data=bytes(m.Data[:m.DataSize]);self.sent.append(data)
        assert data==bytes.fromhex('000FFFFECD40A66C41010000')
        first=message(0x800003,bytes.fromhex('8F40E66C411E2343'))
        last=message(0x800003,bytes.fromhex('4900000000000000'))
        first.RxStatus=last.RxStatus=0x100
        if self.bad:last.Data[4]=0x48
        self.queued=[first,last];set_u32(count,0 if self.failure=='short' else 1)
        return 7 if self.failure=='write' else 0

class LiveTests(unittest.TestCase):
    def transport(self,**kw):
        d=BodyDLL(**kw);t=J2534('fake',dll=d);t.open();return t,d
    @patch('xc90.body_live.time.sleep')
    def test_success_and_recovery(self,_):
        t,d=self.transport();r={};capture(t,r)
        self.assertEqual(r['raw_status'],'E66C411E234300');self.assertTrue(r['obd_restored'])
        self.assertEqual(d.configs,[[(0x8001,0x030B)],[(1,125000),(3,0),(23,68)]])
        self.assertIn('stop-periodic',d.calls);self.assertTrue(t.request(bytes.fromhex('010C')))
    @patch('xc90.body_live.time.sleep')
    def test_failures(self,_):
        for failure in ('connect','config','filter','periodic','write','short'):
            with self.subTest(failure=failure):
                t,d=self.transport(failure=failure);r={}
                with self.assertRaises(DriverError):capture(t,r)
                self.assertTrue(r['obd_restored']);self.assertEqual(r['status'],'transport error; unknown')
                if failure in ('write','short'):self.assertIn('stop-periodic',d.calls)
    @patch('xc90.body_live.time.sleep')
    def test_cleanup_failure_no_reopen(self,_):
        t,d=self.transport(failure='cleanup');r={}
        with self.assertRaises(DriverError):capture(t,r)
        self.assertFalse(r['obd_restored']);self.assertIsNone(t.device);self.assertTrue(r['cleanup_errors'])
    @patch('xc90.body_live.time.sleep')
    def test_bad_sequence(self,_):
        t,d=self.transport(bad=True);r={};capture(t,r)
        self.assertIsNone(r['raw_status']);self.assertTrue(r['obd_restored'])
    def test_cancel_before_switch(self):
        t,d=self.transport();before=list(d.calls);stop=threading.Event();stop.set();r={}
        capture(t,r,stop);self.assertEqual(before,d.calls);self.assertEqual(r['status'],'stopped')
    @patch('xc90.body_live.time.sleep')
    def test_session_report(self,_):
        d=BodyDLL();t=J2534('fake',dll=d);s=Session(t);s.open();s.supported={0x18DAF110:{0x0C,0x42}}
        r=s.check_cem();self.assertTrue(r['obd_after_verified'])
        self.assertEqual(s.report()['body_checks'][-1]['raw_status'],'E66C411E234300')
    @patch('xc90.body_live.time.sleep')
    def test_cancel_after_setup(self,_):
        class Stop:
            value=False
            def is_set(self):return self.value
            def wait(self,seconds):self.value=True
        t,d=self.transport();r={};capture(t,r,Stop())
        self.assertEqual(r['status'],'stopped');self.assertIn('stop-periodic',d.calls);self.assertEqual(d.sent,[])
