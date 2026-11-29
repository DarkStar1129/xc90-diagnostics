"""Three exact VIDA read paths, with synthetic nonempty/error transport checks."""
import ctypes as C
import threading
import unittest
from unittest.mock import Mock
from xc90 import volvo_uds as uds
from xc90.j2534 import J2534, Message
from xc90.session import Session, Simulator
from test_inventory_voltage import InventoryDLL
from test_workbench import Clock, set_u32
from test_volvo_uds import reply

RECORDED = {1: '59022A', 0x1A: '5902FF', 0x32: '5902FF'}


class FaultDLL(InventoryDLL):
    def WriteMsgs(self, channel, pointer, count, timeout):
        m=C.cast(pointer,C.POINTER(Message)).contents
        data=bytes(m.Data[:m.DataSize]);address=int.from_bytes(data[:4],'big')
        if address==0x18DB33F1:
            return super().WriteMsgs(channel,pointer,count,timeout)
        target=(address>>8)&255
        assert target in RECORDED and address==0x18DA00F1|(target<<8)
        assert data[4:]==bytes.fromhex('190220')
        self.sent.append(data)
        self.queued=[reply(0x18DAF100|target,bytes.fromhex(RECORDED[target]))]
        set_u32(count,1);return 0


class AddedFaultTests(unittest.TestCase):
    def test_three_recorded_empty_replies_and_exact_masks(self):
        for target,response in RECORDED.items():
            op=uds.MODULES[target]+' fault codes'
            self.assertEqual(uds.requests_for(target,op),[bytes.fromhex('190220')])
            row=uds.decode_response(target,bytes.fromhex('190220'),bytes.fromhex(response))
            self.assertEqual(row['codes'],[])
            self.assertEqual(row['requested_status_mask_hex'],'20')
            self.assertEqual(row['status_availability_mask_hex'],response[-2:])
            self.assertIn('not an all-status',row['scope'])
            self.assertIn('0.1.18 car test',uds.validation_for(target,op))

    def test_synthetic_nonempty_codes_keep_module_and_status(self):
        for target in RECORDED:
            row=uds.decode_response(target,bytes.fromhex('190220'),bytes.fromhex('5902FF01234520'))
            self.assertEqual(row['codes'][0]['code'],uds.MODULES[target]+'-P012345')
            self.assertEqual(row['codes'][0]['status_hex'],'20')

    def test_other_masks_targets_writes_and_negative_replies_blocked(self):
        for target in RECORDED:
            for request in ('1902FF','19020C','14000000','2701','1101','1003'):
                with self.assertRaises(ValueError):uds.validate_request(target,bytes.fromhex(request))
            for response in ('7F1931','5902','5902FF01'):
                with self.assertRaises(ValueError):uds.decode_response(target,bytes.fromhex('190220'),bytes.fromhex(response))
        with self.assertRaises(ValueError):uds.validate_request(0x50,bytes.fromhex('190220'))

    def test_temporary_filters_removed_and_obd_still_works(self):
        fake=FaultDLL();driver=J2534('fake.dll',dll=fake,clock=Clock())
        driver.open();self.addCleanup(driver.close)
        for target in RECORDED:
            result=driver.uds_request(target,bytes.fromhex('190220'))
            self.assertEqual(result[0x18DAF100|target],bytes.fromhex(RECORDED[target]))
            self.assertEqual(driver.filters,[1])
            self.assertEqual(driver.filter_pairs,[(0x18DAF110,0x18DA10F1)])
            self.assertIn(0x18DAF110,driver.request(bytes.fromhex('010c')))
        self.assertEqual(fake.calls.count('connect'),1)

    def test_session_exports_and_missing_reply_is_unknown(self):
        s=Session(Simulator());s.open();self.addCleanup(s.close)
        for target in RECORDED:
            op=uds.MODULES[target]+' fault codes'
            row=s.read_volvo_uds(target,op)
            self.assertEqual(row['source'],'simulation');self.assertEqual(row['status'],'read complete')
        self.assertEqual(len(s.report()['volvo_diagnostics']),3)
        s.transport.uds_request=Mock(return_value={})
        row=s.read_volvo_uds(1,'BCM fault codes')
        self.assertEqual(row['responses'][0]['status'],'no response; unknown')
        self.assertNotIn('codes',row['responses'][0])


if __name__=='__main__':unittest.main()
