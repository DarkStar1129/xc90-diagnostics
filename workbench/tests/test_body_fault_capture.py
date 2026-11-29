import ctypes as C
import unittest
from unittest.mock import patch
from test_body_live import BodyDLL
from test_workbench import set_u32
from xc90.body_live import capture, message
from xc90.body import request_frame
from xc90.j2534 import J2534, Message
from xc90.body_review import render

class FaultDLL(BodyDLL):
    def WriteMsgs(self,ch,ptr,count,timeout):
        if not self.body:return super().WriteMsgs(ch,ptr,count,timeout)
        m=C.cast(ptr,C.POINTER(Message)).contents
        raw=bytes(m.Data[:m.DataSize]);self.sent.append(raw)
        assert raw[4:]==request_frame(self.target,'AE1B')
        reply=message(0x800003,bytes([0xCB,int(self.target,16),0xEE,0x1B,0,0,0,0]))
        reply.RxStatus=0x100;self.queued=[reply];set_u32(count,1);return 0

class FaultTests(unittest.TestCase):
    @patch('xc90.body_live.time.sleep')
    def test_all_selected_targets_keep_raw_and_recover(self,_):
        for target in ('40','29','47','46','6D'):
            with self.subTest(target=target):
                d=FaultDLL();d.target=target;t=J2534('fake',dll=d);t.open();r={}
                capture(t,r,request='AE1B',target=target)
                self.assertEqual(r['status'],'capture complete; fault status unknown')
                self.assertTrue(r['obd_restored']);self.assertIsNone(r['raw_status'])
                self.assertEqual(len(r['frames']),1);self.assertIn('stop-periodic',d.calls)
                self.assertIn('BODY FAULT CAPTURE',render({'body_checks':[r]}))
    def test_unlisted_target_rejected_before_switch(self):
        d=FaultDLL();t=J2534('fake',dll=d);t.open();before=list(d.calls)
        with self.assertRaises(ValueError):capture(t,{},request='AE1B',target='FF')
        self.assertEqual(before,d.calls)
