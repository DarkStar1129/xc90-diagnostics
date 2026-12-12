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
        self.assertTrue(r.runtime_matches('offline', (3,14,10), 32, True, 'nt', 17763))
        self.assertFalse(r.runtime_matches('offline', (3,14,10), 16, True, 'nt', 17763))
        self.assertFalse(r.runtime_matches('unknown', (3,14,10), 64, True, 'nt', 17763))
        self.assertFalse(r.runtime_matches('collector', (3,14,10), 32, True, 'nt', 17763))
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

class FakeKey:
    def __init__(self, name):
        self.name = name
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass


class FakeRegistry:
    KEY_WOW64_32KEY=1; KEY_WOW64_64KEY=2; KEY_READ=4
    HKEY_LOCAL_MACHINE=10; HKEY_CURRENT_USER=11

    def __init__(self, names, paths, enum_failures=None, entry_failures=None, count=None):
        self.names, self.paths = names, paths
        self.enum_failures = enum_failures or {}
        self.entry_failures = entry_failures or {}
        self.count = len(names) if count is None else count
        self.open_calls = []
        self.enum_calls = []

    def OpenKey(self, parent, name, reserved, flags):
        self.open_calls.append((name, flags))
        if name in self.entry_failures:
            raise self.entry_failures[name]
        return FakeKey(name)

    def QueryInfoKey(self, key):
        return (self.count, 0, 0)

    def EnumKey(self, key, index):
        self.enum_calls.append(index)
        if index in self.enum_failures:
            raise self.enum_failures[index]
        return self.names[index]

    def QueryValueEx(self, key, name):
        return self.paths[key.name], 1


class RuntimeReliabilityTests(unittest.TestCase):
    def test_partial_enumeration_retains_later_entries(self):
        reg = FakeRegistry(['Mongoose', 'lost', 'DiCE', 'denied'],
                           {'Mongoose': r'C:\Vendor\m.dll', 'DiCE': r'C:\Vendor\d.dll'},
                           {1: FileNotFoundError()}, {'denied': PermissionError()})
        with patch.object(r, 'pe_architecture', return_value='x86'):
            views = r.registry_inventory(reg, 32, r'C:\Windows')
        for v in views:
            self.assertEqual(v['status'], 'incomplete')
            self.assertEqual(v['registered_count'], 4)
            self.assertEqual(v['enumeration_errors'], 1)
            self.assertEqual(v['entry_errors'], 1)
            self.assertEqual(v['error_count'], 2)
            self.assertEqual(len(v['drivers']), 3)
            self.assertTrue(v['drivers'][0]['mongoose_label'])
            self.assertEqual(v['drivers'][1]['architecture'], 'x86')
            self.assertIsNone(v['drivers'][2]['architecture'])
        self.assertEqual(len(reg.open_calls), 16)
        for i, (_, flags) in enumerate(reg.open_calls):
            self.assertEqual(flags, 5 if i < 8 else 6)

    def test_enumeration_failure_before_first_entry_is_incomplete(self):
        reg = FakeRegistry(['missing'], {}, {0: FileNotFoundError()})
        views = r.registry_inventory(reg)
        self.assertTrue(all(v['status'] == 'incomplete' and v['error_count'] == 1 for v in views))
        self.assertTrue(all(v['registered_count'] == 1 and not v['drivers'] for v in views))

    def test_query_count_failure_is_not_missing_view(self):
        reg = FakeRegistry([], {})
        with patch.object(reg, 'QueryInfoKey', side_effect=PermissionError()):
            views = r.registry_inventory(reg)
        self.assertTrue(all(v['status'] == 'incomplete' and v['registered_count'] is None for v in views))

    def test_enumeration_bound(self):
        names = ['device%d' % n for n in range(257)]
        reg = FakeRegistry(names, {n: r'C:\Vendor\driver.dll' for n in names})
        with patch.object(r, 'pe_architecture', return_value='x86'):
            views = r.registry_inventory(reg)
        self.assertEqual(len(reg.enum_calls), 4 * 256)
        self.assertTrue(all(v['status'] == 'incomplete_limit' and v['limit_reached'] and len(v['drivers']) == 256 for v in views))

    def test_redirected_header_not_opened(self):
        paths = {'Mongoose': r'C:\Windows\System32\driver.dll',
                 'Alias': r'C:\Windows\Sysnative\driver.dll',
                 'Normal': r'C:\Program Files (x86)\Vendor\driver.dll'}
        reg = FakeRegistry(list(paths), paths)
        with patch.object(r, 'pe_architecture', return_value='x86') as pe:
            views = r.registry_inventory(reg, 32, r'C:\Windows')
        self.assertEqual(pe.call_count, 4)
        self.assertTrue(all(call.args == (paths['Normal'],) for call in pe.call_args_list))
        for v in views:
            for row in v['drivers'][:2]:
                self.assertEqual(row['header_status'], 'possible_wow64_redirection_unverified')
                self.assertIsNone(row['architecture'])
            self.assertEqual(v['drivers'][2]['architecture'], 'x86')
        self.assertNotIn('Program Files', json.dumps(views))
        self.assertNotIn('System32', json.dumps(views))

    def test_redirected_header_normalization_and_x64(self):
        for path in (r'c:\WINDOWS\foo\..\System32\a.dll', r'C:\Windows\Sysnative\a.dll',
                     r'C:/Windows/System32/a.dll'):
            self.assertTrue(r.redirected_header_risk(path, 32, r'C:\Windows'))
            self.assertFalse(r.redirected_header_risk(path, 64, r'C:\Windows'))
        self.assertTrue(r.redirected_header_risk(r'D:\unknown\System32\a.dll',32,None))
        self.assertFalse(r.redirected_header_risk(r'C:\Windows\SysWOW64\a.dll',32,r'C:\Windows'))
        self.assertFalse(r.redirected_header_risk(r'C:\Vendor\System32Extra\a.dll',32,r'C:\Windows'))

    def test_invalid_path_does_not_open_header(self):
        reg = FakeRegistry(['Mongoose'], {'Mongoose': r'\\server\share\driver.dll'})
        with patch.object(r, 'pe_architecture') as pe:
            views = r.registry_inventory(reg)
        pe.assert_not_called()
        self.assertTrue(all(v['drivers'][0]['header_status'] == 'invalid_or_unsupported_path' for v in views))

    def test_launchers_pin_interpreter_and_preserve_exit_code(self):
        root = Path(r.__file__).resolve().parent
        bits = 32 if (root / 'xc90').is_dir() else 64
        direct = 0
        for p in sorted(root.glob('*.bat')):
            raw = p.read_bytes()
            self.assertNotIn(b'\n', raw.replace(b'\r\n', b''), p.name)
            lines = p.read_text().splitlines()
            self.assertIn('cd /d "%~dp0" || exit /b 1', lines, p.name)
            if not any(line.startswith('py ') for line in lines):
                expected_calls = {
                    'START_EXPANDED_RESEARCH.bat': 'call START_VIDA_RESEARCH.bat --body-candidates --variant-ids 2015,1323,416,1604,573,1267,1722 %*',
                    'START_SERVICE_RESEARCH.bat': 'call START_EXPANDED_RESEARCH.bat --service-catalog %*',
                }
                self.assertIn(p.name, expected_calls)
                self.assertIn(expected_calls[p.name], lines, p.name)
                self.assertEqual(lines[-1], 'exit /b %ERRORLEVEL%')
                continue
            direct += 1
            self.assertTrue(all(line.startswith('py -3.14-%d ' % bits) for line in lines if line.startswith('py ')), p.name)
            self.assertIn('set "XC90_RC=%ERRORLEVEL%"', lines, p.name)
            self.assertIn('  set "XC90_RC=1"', lines, p.name)
            self.assertIn('  goto :finish', lines, p.name)
            expected = [':finish', 'if "%XC90_PAUSE_ON_EXIT%"=="0" goto :return', 'if defined XC90_PAUSE_ON_EXIT goto :pause', 'if not "%XC90_RC%"=="0" goto :pause', 'if "%~1"=="" goto :pause', 'goto :return', ':pause', 'pause', ':return', 'exit /b %XC90_RC%']
            if p.name == 'START_RESEARCH_CENTER.bat': expected.remove('if "%~1"=="" goto :pause')
            self.assertEqual(lines[-len(expected):],expected,p.name)
        self.assertEqual(direct, 2 if bits == 32 else 12)


if __name__ == '__main__': unittest.main()
