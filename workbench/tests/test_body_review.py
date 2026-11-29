import copy
import unittest
from unittest.mock import patch
from test_body_live import BodyDLL
from test_workbench import set_u32
from xc90.j2534 import J2534, Message
from xc90.body_live import capture, message
from xc90.body import cem_position_frame
from xc90.body_review import render, compare, verified_raw, latest
import ctypes as C


def row(value='E66C411E234300'):
    data=bytes.fromhex(value)
    return dict(request='A66C4101',status='raw reply received',raw_status=value,source='hardware',
        frames=[dict(protocol=0x8004,rx_status=0x100,data_size=12,extra_data_index=12,data=d) for d in
          [('008000038F40'+data[:6].hex()),('0080000349'+data[6:].hex()+'000000000000')]])

def report(rows):return dict(body_checks=rows,source='hardware',vins={'18DAF110':'test-car'})

class ReviewTests(unittest.TestCase):
    def test_strict_reassembly(self):self.assertEqual(verified_raw(row()),'E66C411E234300')
    def test_corrupted_summary(self):
        r=row();r['raw_status']='E66C413F235308';self.assertIsNone(verified_raw(r))
    def test_missing_frame(self):
        r=row();r['frames'].pop();self.assertIsNone(verified_raw(r))
    def test_invalid_metadata(self):
        for k,v in [('data_size',100),('protocol',6),('rx_status',0x109),('extra_data_index',5)]:
            r=row();r['frames'][0][k]=v;self.assertIsNone(verified_raw(r))
    def test_unknown_latest_overrides_success(self):
        r=row();r.update(status='timeout; status unknown',time_utc='1990-01-01')
        d=report([row(),r]);self.assertIs(latest(d,'A66C4101'),r)
        self.assertIn('Not comparable',compare(report([row()]),d))
    def test_byte_difference(self):
        s=compare(report([row()]),report([row('E66C413F235308')]))
        self.assertIn('Data byte 1: 1E -> 3F',s);self.assertIn('Data byte 4: 00 -> 08',s)
        self.assertNotIn('Start approved',s)
    def test_wrong_vehicle(self):
        a=report([row()]);b=report([row()]);b['vins']={'x':'different'}
        self.assertIn('VIN mismatch',compare(a,b))
    def test_old_report(self):self.assertIn('No CEM checks',render({}))
    def test_unchanged(self):self.assertIn('Unchanged',compare(report([row()]),report([row()])))
    def test_position_shape(self):
        self.assertEqual(cem_position_frame(0x800003,bytes.fromhex('CD40E61A041E0000')).hex(),'e61a041e')
        for data in ['CD40E61A041E0001','CD41E61A041E0000']:
            with self.assertRaises(ValueError):cem_position_frame(0x800003,bytes.fromhex(data))

class PositionDLL(BodyDLL):
    def WriteMsgs(self,ch,ptr,count,timeout):
        if not self.body:return super().WriteMsgs(ch,ptr,count,timeout)
        m=C.cast(ptr,C.POINTER(Message)).contents
        data=bytes(m.Data[:m.DataSize]);self.sent.append(data)
        assert data==bytes.fromhex('000FFFFECD40A61A04010000')
        reply=message(0x800003,bytes.fromhex('CD40E61A041E0000'));reply.RxStatus=0x100
        self.queued=[reply];set_u32(count,1);return 0

class PositionLiveTests(unittest.TestCase):
    @patch('xc90.body_live.time.sleep')
    def test_position_read_and_cleanup(self,_):
        d=PositionDLL();t=J2534('fake',dll=d);t.open();r={}
        capture(t,r,request='A61A0401');self.assertEqual(r['raw_status'],'E61A041E')
        self.assertEqual(verified_raw(r),'E61A041E');self.assertTrue(r['obd_restored'])
        self.assertIn('stop-periodic',d.calls)
    def test_unlisted_request_before_driver_calls(self):
        d=PositionDLL();t=J2534('fake',dll=d);t.open();before=list(d.calls)
        with self.assertRaises(ValueError):capture(t,{},request='A30203A5A5')
        self.assertEqual(before,d.calls)
