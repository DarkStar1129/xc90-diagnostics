"""Hardware-free tests of actual SDK Python code; no fake adapter or fake driver."""
import ctypes as C
import json
import subprocess
import sys
import unittest
from mongoose_j2534 import abi as a
from mongoose_j2534.core import (selector_bytes, decode_frame, check_read_args,
    Driver, DataError, J2534Error)

class SDKTests(unittest.TestCase):
    def test_abi(self): self.assertEqual(a.validate_layout(), a.EXPECTED)
    def test_exports(self): self.assertEqual(len(a.SIGNATURES), 14)
    def test_status(self): self.assertEqual(J2534Error('read',14).status_name,'ERR_DEVICE_IN_USE')
    def test_unknown_status(self): self.assertEqual(J2534Error('read',999).status_name,'UNKNOWN_STATUS')
    def test_selector(self):
        for s in ('tty:/dev/ttyACM0','serial:123-ABC','tty:serial:A_1'):
            self.assertEqual(selector_bytes(s),s.encode())
    def test_bad_selectors(self):
        for s in ('','usb:','tty:/dev/ttyUSB0','tty:/dev/ttyACM0\0','serial:'+'x'*250,'serial:á',None):
            with self.subTest(s=s), self.assertRaises(ValueError): selector_bytes(s)
    def test_read_bounds(self):
        for args in ((0,0),(257,0),(1,-1),(1,2001),(True,1),(1,False)):
            with self.subTest(args=args), self.assertRaises(ValueError): check_read_args(*args)
        check_read_args(256,2000)
    def message(self, ident=0x7e8, status=0, payload=b'\x01\x02'):
        m=a.PassThruMsg(); m.ProtocolID=a.CAN; m.RxStatus=status; m.Timestamp=123
        raw=ident.to_bytes(4,'big')+payload; m.DataSize=m.ExtraDataIndex=len(raw); m.Data[:len(raw)]=raw
        return m
    def test_standard_frame(self):
        f=decode_frame(self.message()); self.assertEqual((f.arbitration_id,f.data,f.timestamp_us,f.extended),(0x7e8,b'\x01\x02',123,False))
    def test_extended_frame(self): self.assertTrue(decode_frame(self.message(0x12345678,0x100)).extended)
    def test_echo(self): self.assertTrue(decode_frame(self.message(status=1)).tx_echo)
    def test_invalid_width(self):
        with self.assertRaises(DataError): decode_frame(self.message(0x800))
    def test_invalid_size(self):
        m=self.message(); m.DataSize=13
        with self.assertRaises(DataError): decode_frame(m)
    def test_invalid_protocol(self):
        m=self.message(); m.ProtocolID=6
        with self.assertRaises(DataError): decode_frame(m)
    def test_invalid_extra_index(self):
        m=self.message(); m.ExtraDataIndex=99
        with self.assertRaises(DataError): decode_frame(m)
    def test_missing_library(self):
        with self.assertRaises(FileNotFoundError): Driver('/nonexistent/libmongoose_j2534.so')
    def test_relative_library(self):
        with self.assertRaises(FileNotFoundError): Driver('libmongoose_j2534.so')
    def test_cli_abi(self):
        p=subprocess.run([sys.executable,'-m','mongoose_j2534','abi'],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(p.stdout)['abi'],a.EXPECTED)
    def test_cli_probe_requires_confirmation(self):
        p=subprocess.run([sys.executable,'-m','mongoose_j2534','probe','--device','tty:/dev/ttyACM0'],capture_output=True,text=True)
        self.assertEqual(p.returncode,2)
    def test_cli_missing_library(self):
        p=subprocess.run([sys.executable,'-m','mongoose_j2534','--library','/no/such.so','exports'],capture_output=True,text=True)
        self.assertEqual(p.returncode,1); self.assertIn('error',json.loads(p.stderr))

if __name__=='__main__': unittest.main()
