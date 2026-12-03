"""Hardware-free tests of actual SDK Python code; no fake adapter or fake driver."""
import ctypes as C
import json
from pathlib import Path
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
    def bad(self):
        m=self.message(); m.DataSize=13; return m
    def raised(self, d, **kw):
        with self.assertRaises((J2534Error, DataError)) as ctx: d.read_can(**kw)
        return ctx.exception
    # GPT-MJ-01: completeness accounts for native status, count, validation and loss.
    def test_valid_complete_read(self):
        b=self.fake_driver(0, [self.message()]*2).read_can(count=2, timeout_ms=10)
        self.assertEqual((b.status, b.native_count, b.invalid, b.problems), (0, 2, (), ()))
        self.assertTrue(b.complete); self.assertFalse(b.data_lost)
    def test_valid_zero_timeout_read(self):
        b=self.fake_driver(0, [self.message()]).read_can(count=4, timeout_ms=0)
        self.assertTrue(b.complete)  # zero timeout: everything queued was returned
    def test_partial_timed_read(self):
        d=self.fake_driver(9, [self.message()])
        b=d.read_can(count=4, timeout_ms=10)
        self.assertEqual((b.status, len(b.frames), b.complete), (9, 1, False)); self.assertFalse(d._faulted)
    def test_empty_read(self):
        b=self.fake_driver(16, []).read_can(count=4, timeout_ms=10)
        self.assertEqual((b.frames, b.complete), ((), False))
    def test_status_zero_with_malformed_message(self):
        d=self.fake_driver(0, [self.message(0x7e8), self.bad()])
        e=self.raised(d, count=2, timeout_ms=0)
        self.assertIsInstance(e, DataError); self.assertEqual(e.batch.status, 0)  # native status preserved
        self.assertFalse(e.batch.complete); self.assertTrue(e.batch.data_lost)
        self.assertEqual([i for i, _ in e.batch.invalid], [1]); self.assertTrue(d._faulted)
    def test_status_zero_with_impossible_count_relationship(self):
        e=self.raised(self.fake_driver(0, [self.message()]*2), count=4, timeout_ms=10)
        self.assertIsInstance(e, DataError); self.assertFalse(e.batch.complete)
        self.assertEqual(len(e.batch.frames), 2); self.assertTrue(e.batch.problems)
    def test_status_zero_with_zero_messages(self):
        e=self.raised(self.fake_driver(0, []), count=4, timeout_ms=0)
        self.assertIsInstance(e, DataError); self.assertFalse(e.batch.complete)
    def test_count_beyond_buffer_reads_nothing(self):
        d=self.fake_driver(0, [self.message()]*2, reported=3)
        e=self.raised(d, count=2, timeout_ms=0)
        self.assertIsInstance(e, DataError); self.assertIsNone(e.batch); self.assertTrue(d._faulted)
    def test_buffer_overflow_and_invalid_message_status(self):
        for status in (18, 10):
            with self.subTest(status=status):
                d=self.fake_driver(status, [self.message(0x7e8), self.message(0x7e9)])
                e=self.raised(d, count=4, timeout_ms=0)
                self.assertIsInstance(e, ReadLossError); self.assertIsInstance(e, J2534Error)
                self.assertEqual((e.status, e.batch.status), (status, status))
                self.assertEqual([f.arbitration_id for f in e.batch.frames], [0x7e8, 0x7e9])
                self.assertFalse(e.batch.complete); self.assertTrue(e.batch.data_lost)
                self.assertEqual(e.detail, 'loss'); self.assertTrue(d._faulted)
    def test_overflow_with_no_frames(self):
        e=self.raised(self.fake_driver(18, []), count=4, timeout_ms=100)
        self.assertIsInstance(e, ReadLossError); self.assertEqual(e.batch.frames, ())
    def test_status_count_contract(self):
        cases=((0, 2, 4, 10), (9, 1, 4, 0), (9, 4, 4, 10), (9, 0, 4, 10), (16, 1, 4, 10))
        for status, n, count, timeout in cases:
            with self.subTest(status=status, n=n, timeout=timeout):
                e=self.raised(self.fake_driver(status, [self.message()]*n), count=count, timeout_ms=timeout)
                self.assertIsInstance(e, DataError); self.assertEqual(len(e.batch.frames), n)
                self.assertFalse(e.batch.complete)
    # GPT-MJ-02: every independently valid message is kept; invalid ones are listed by native index.
    def test_valid_frames_after_malformed_are_kept(self):
        d=self.fake_driver(0, [self.bad(), self.message(0x101), self.bad(), self.message(0x102)])
        e=self.raised(d, count=4, timeout_ms=10)
        self.assertEqual([f.arbitration_id for f in e.batch.frames], [0x101, 0x102])
        self.assertEqual([i for i, _ in e.batch.invalid], [0, 2]); self.assertEqual(e.batch.native_count, 4)
        self.assertIn('2 of 4 messages failed validation', str(e))
    def test_no_exception_batch_claims_complete(self):
        layouts=([], ['ok'], ['ok', 'ok'], ['bad'], ['ok', 'bad'], ['bad', 'ok', 'ok', 'ok'])
        for status in (0, 9, 10, 16, 18):
            for layout in layouts:
                for count, timeout in ((1, 0), (4, 0), (4, 10), (len(layout) or 1, 10)):
                    if len(layout) > count: continue
                    msgs=[self.message() if k == 'ok' else self.bad() for k in layout]
                    try: batch=self.fake_driver(status, msgs).read_can(count=count, timeout_ms=timeout)
                    except (J2534Error, DataError) as exc:
                        with self.subTest(status=status, layout=layout, count=count, timeout=timeout):
                            self.assertFalse(exc.batch is not None and exc.batch.complete)
                    else:
                        with self.subTest(status=status, layout=layout, count=count, timeout=timeout, returned=True):
                            self.assertFalse(batch.invalid or batch.problems or batch.data_lost)
                            self.assertEqual(batch.complete, status == 0)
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
    def run_wrapper(self, python, name, tmp, env=None):
        import shutil
        shutil.copy(name, tmp)
        flags=Path(name).read_text().splitlines()[0].split()[1:]  # the shebang's interpreter flags
        return subprocess.run([python, *flags, f'{tmp}/{name}', 'abi'], capture_output=True, text=True, env=env, cwd=tmp)
    def test_wrappers_are_isolated(self):
        for name in ('mongoose-sdk','mongoose-health'):
            self.assertEqual(Path(name).read_text().splitlines()[0].strip(), '#!/usr/bin/python3 -I')
    def test_wrappers_explain_missing_sdk(self):
        import tempfile
        for name in ('mongoose-sdk','mongoose-health'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                p=self.run_wrapper(sys.executable, name, tmp)
                self.assertEqual(p.returncode,1); self.assertIn('rebuild and reinstall',p.stderr)
    def test_wrappers_ignore_pythonpath_sdk(self):
        import os, tempfile
        for name in ('mongoose-sdk','mongoose-health'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as plant:
                pkg=os.path.join(plant,'mongoose_j2534'); os.mkdir(pkg)
                for mod in ('__init__','__main__','health'):
                    Path(pkg, mod+'.py').write_text('def main(*a):\n    print("PLANTED"); return 0\n')
                p=self.run_wrapper(sys.executable, name, tmp, env={**os.environ, 'PYTHONPATH': plant})
                self.assertNotIn('PLANTED', p.stdout+p.stderr); self.assertEqual(p.returncode, 1)
    def test_wrappers_load_installed_sdk(self):
        # A venv stands in for the system interpreter: -I keeps its site-packages, as for /usr/bin/python3.
        import os, shutil, sysconfig, tempfile, venv
        with tempfile.TemporaryDirectory() as tmp:
            venv.EnvBuilder(with_pip=False).create(os.path.join(tmp,'env'))
            python=os.path.join(tmp,'env','bin','python')
            site=subprocess.run([python,'-c','import sysconfig;print(sysconfig.get_path("purelib"))'],capture_output=True,text=True,check=True).stdout.strip()
            shutil.copytree('mongoose_j2534', os.path.join(site,'mongoose_j2534'), ignore=shutil.ignore_patterns('__pycache__'))
            for name in ('mongoose-sdk','mongoose-health'):
                with self.subTest(name=name):
                    out=os.path.join(tmp,name); os.makedirs(out)
                    p=self.run_wrapper(python, name, out)
                    if name=='mongoose-sdk':
                        self.assertEqual(p.returncode,0,p.stderr); self.assertEqual(json.loads(p.stdout)['abi'],a.EXPECTED)
                    else:
                        self.assertEqual(p.returncode,2)  # argparse rejects 'abi': the installed SDK was imported
                        self.assertNotIn('rebuild and reinstall', p.stderr)
    def test_cli_missing_library(self):
        p=subprocess.run([sys.executable,'-m','mongoose_j2534','--library','/no/such.so','exports'],capture_output=True,text=True)
        self.assertEqual(p.returncode,1); self.assertIn('error',json.loads(p.stderr))

if __name__=='__main__': unittest.main()
