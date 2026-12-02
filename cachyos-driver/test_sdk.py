"""Hardware-free tests of actual SDK Python code; no fake adapter or fake driver."""
import ctypes as C
import json
import subprocess
import sys
import unittest
from mongoose_j2534 import abi as a
from mongoose_j2534.core import (selector_bytes, decode_frame, check_read_args,
    Driver, DataError, J2534Error, ReadLossError)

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
    def fake_driver(self, status, frames, reported=None):
        # Isolated stand-in for the native ReadMsgs contract only; not an adapter or driver simulation.
        class Lib:
            def PassThruReadMsgs(self, channel, msgs, count, timeout):
                n=C.cast(count, C.POINTER(a.U32)).contents
                for i, m in enumerate(frames): C.memmove(C.addressof(msgs[i]), C.addressof(m), C.sizeof(m))
                n.value=len(frames) if reported is None else reported; return status
            def PassThruGetLastError(self, buf):
                C.memmove(buf, b'loss\0', 5); return 0
        d=Driver.__new__(Driver); d._lib=Lib(); d._lock=__import__('threading').RLock()
        d._device, d._channel, d._faulted = 1, 2, False
        return d
    def test_overflow_keeps_delivered_frames(self):
        for status in (10, 18):
            with self.subTest(status=status):
                d=self.fake_driver(status, [self.message(0x7e8), self.message(0x7e9)])
                with self.assertRaises(ReadLossError) as ctx: d.read_can(count=4, timeout_ms=0)
                self.assertIsInstance(ctx.exception, J2534Error)
                self.assertEqual(ctx.exception.status, status)
                self.assertEqual([f.arbitration_id for f in ctx.exception.batch.frames], [0x7e8, 0x7e9])
                self.assertFalse(ctx.exception.batch.complete)
                self.assertEqual(ctx.exception.detail, 'loss'); self.assertTrue(d._faulted)
    def test_overflow_with_no_frames(self):
        d=self.fake_driver(18, [])
        with self.assertRaises(ReadLossError) as ctx: d.read_can(count=4, timeout_ms=100)
        self.assertEqual(ctx.exception.batch.frames, ())
    def test_complete_and_partial_batches(self):
        full=self.fake_driver(0, [self.message()]*2).read_can(count=2, timeout_ms=10)
        self.assertTrue(full.complete); self.assertEqual(len(full.frames), 2)
        drained=self.fake_driver(0, [self.message()]).read_can(count=4, timeout_ms=0)
        self.assertTrue(drained.complete)  # zero timeout: everything queued was returned
        d=self.fake_driver(9, [self.message()])
        partial=d.read_can(count=4, timeout_ms=10)
        self.assertEqual((partial.status, len(partial.frames), partial.complete), (9, 1, False)); self.assertFalse(d._faulted)
        empty=self.fake_driver(16, []).read_can(count=4, timeout_ms=10)
        self.assertEqual((empty.frames, empty.complete), ((), False))
    def test_impossible_count_reads_nothing(self):
        d=self.fake_driver(0, [self.message()]*2, reported=3)
        with self.assertRaises(DataError) as ctx: d.read_can(count=2, timeout_ms=0)
        self.assertIsNone(ctx.exception.batch); self.assertTrue(d._faulted)
    def test_status_count_contract(self):
        cases=((0, 0, 4, 10), (0, 2, 4, 10), (9, 1, 4, 0), (9, 4, 4, 10), (9, 0, 4, 10), (16, 1, 4, 10))
        for status, n, count, timeout in cases:
            with self.subTest(status=status, n=n, timeout=timeout):
                d=self.fake_driver(status, [self.message()]*n)
                with self.assertRaises(DataError) as ctx: d.read_can(count=count, timeout_ms=timeout)
                self.assertEqual(len(ctx.exception.batch.frames), n); self.assertTrue(d._faulted)
    def test_malformed_frame_keeps_earlier_frames(self):
        bad=self.message(); bad.DataSize=13
        d=self.fake_driver(0, [self.message(0x7e8), bad])
        with self.assertRaises(DataError) as ctx: d.read_can(count=2, timeout_ms=0)
        self.assertEqual([f.arbitration_id for f in ctx.exception.batch.frames], [0x7e8])
        self.assertIn('Message 1 of 2', str(ctx.exception))
    def test_other_error_has_no_batch(self):
        for status in (8, 999):
            with self.subTest(status=status):
                d=self.fake_driver(status, [])
                with self.assertRaises(J2534Error) as ctx: d.read_can()
                self.assertNotIsInstance(ctx.exception, ReadLossError); self.assertIsNone(ctx.exception.batch)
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
    def test_wrappers_explain_missing_sdk(self):
        import shutil, tempfile
        for name in ('mongoose-sdk','mongoose-health'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                shutil.copy(name, tmp)  # alone in a directory: the SDK cannot be imported (-I ignores cwd and PYTHONPATH)
                p=subprocess.run([sys.executable,'-I',f'{tmp}/{name}','abi'],capture_output=True,text=True)
                self.assertEqual(p.returncode,1); self.assertIn('rebuild and reinstall',p.stderr)
                self.assertTrue(open(name).readline().startswith('#!/usr/bin/python3'))
    def test_cli_missing_library(self):
        p=subprocess.run([sys.executable,'-m','mongoose_j2534','--library','/no/such.so','exports'],capture_output=True,text=True)
        self.assertEqual(p.returncode,1); self.assertIn('error',json.loads(p.stderr))

if __name__=='__main__': unittest.main()
