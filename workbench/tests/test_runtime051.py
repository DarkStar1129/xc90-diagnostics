import contextlib
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runtime_preflight as r


class RuntimeTests(unittest.TestCase):
    def test_pe_machines_and_truncation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'synthetic.dll'
            for machine, expected in [(0x14c, 'x86'), (0x8664, 'amd64'), (0xaa64, 'arm64'), (0, None)]:
                h = bytearray(64); h[:2] = b'MZ'; struct.pack_into('<I', h, 60, 64)
                p.write_bytes(h + b'PE\0\0' + struct.pack('<H', machine))
                self.assertEqual(r.pe_architecture(p), expected)
            p.write_bytes(b'MZ'); self.assertIsNone(r.pe_architecture(p))
            struct.pack_into('<I', h, 60, 0xffffffff); p.write_bytes(h)
            self.assertIsNone(r.pe_architecture(p))

    def test_local_paths(self):
        self.assertEqual(r.local_dll_path(r'C:\Tools\driver.dll'), r'C:\Tools\driver.dll')
        for path in [None, 3, r'\\server\share\driver.dll', r'C:driver.dll', r'\driver.dll',
                     r'C:\driver.dll:stream.dll', r'C:\driver.exe', r'\\?\C:\driver.dll']:
            self.assertIsNone(r.local_dll_path(path), repr(path))

    def test_runtime_policy(self):
        self.assertTrue(r.runtime_matches('workbench', (3,14,10), 32, True, 'nt', 17763))
        self.assertTrue(r.runtime_matches('collector', (3,14,10), 64, True, 'nt', 17763))
        self.assertTrue(r.runtime_matches('offline', (3,14,10), 64, True, 'nt', 26100))
        for v,b,tk,os_name,build in [((3,15),32,True,'nt',17763), ((3,14),64,True,'nt',17763),
                                    ((3,14),32,False,'nt',17763), ((3,14),32,True,'posix',None),
                                    ((3,14),32,True,'nt',7601)]:
            self.assertFalse(r.runtime_matches('workbench',v,b,tk,os_name,build))

    def test_report_is_not_acceptance(self):
        value = r.report('collector')
        self.assertFalse(value['hardware_validated']); self.assertFalse(value['live_authorized'])
        self.assertTrue(value['inspection_only'])
        self.assertNotIn('FunctionLibrary', json.dumps(value))

    def test_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'report.json'
            with patch.object(r,'report',return_value={'inspection_only':True}):
                self.assertEqual(r.main(['--role','collector','--output',str(p)]),0)
                first=p.read_bytes()
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    r.main(['--role','collector','--output',str(p)])
                self.assertEqual(p.read_bytes(),first)

    def test_registry_absence_and_access_denied(self):
        class Reg:
            KEY_WOW64_32KEY=1; KEY_WOW64_64KEY=2; KEY_READ=4
            HKEY_LOCAL_MACHINE=10; HKEY_CURRENT_USER=11
            def OpenKey(self, hive, *args):
                if hive==10: raise FileNotFoundError()
                raise PermissionError()
        views=r.registry_inventory(Reg())
        self.assertEqual(len(views),4)
        self.assertEqual([v['status'] for v in views],['not_registered','unavailable']*2)

if __name__ == '__main__': unittest.main()
