import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader('doctor', str(Path(__file__).resolve().parent / 'mongoose-doctor'))
spec = importlib.util.spec_from_loader(loader.name, loader)
doctor = importlib.util.module_from_spec(spec)
loader.exec_module(doctor)

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sys = self.root / 'sys'
        self.dev = self.root / 'dev'
        self.usb = self.sys / 'bus/usb/devices'
        self.tty = self.sys / 'class/tty'
        for directory in (self.usb, self.tty, self.dev): directory.mkdir(parents=True)

    def add_usb(self, name='1-1', vid='18e1', pid='0104'):
        d = self.sys / 'devices' / name
        d.mkdir(parents=True)
        (d / 'idVendor').write_text(vid)
        (d / 'idProduct').write_text(pid)
        (self.usb / name).symlink_to(d, target_is_directory=True)
        return d

    def add_tty(self, usb, name='ttyACM0', node=True):
        interface = usb / '1-1:1.0'
        interface.mkdir()
        (self.tty / name).mkdir()
        (self.tty / name / 'device').symlink_to(interface, target_is_directory=True)
        if node: (self.dev / name).touch()

    def test_empty(self):
        self.assertEqual(doctor.discover(self.sys, self.dev), [])

    def test_wrong_id_ignored(self):
        self.add_usb(pid='0105')
        self.assertEqual(doctor.discover(self.sys, self.dev), [])

    def test_matched_without_tty(self):
        self.add_usb()
        self.assertEqual(doctor.discover(self.sys, self.dev)[0]['ports'], [])

    def test_matched_with_tty(self):
        self.add_tty(self.add_usb())
        self.add_tty(self.add_usb(name='1-2', vid='1234'), 'ttyACM1')
        ports = doctor.discover(self.sys, self.dev)[0]['ports']
        self.assertEqual(len(ports), 1)
        self.assertTrue(ports[0]['read_write'])
        self.assertTrue(ports[0]['node'].endswith('ttyACM0'))

    def test_missing_node(self):
        self.add_tty(self.add_usb(), node=False)
        self.assertFalse(doctor.discover(self.sys, self.dev)[0]['ports'][0]['read_write'])

    def test_denied_access(self):
        self.add_tty(self.add_usb())
        with patch.object(doctor.os, 'access', return_value=False):
            self.assertFalse(doctor.discover(self.sys, self.dev)[0]['ports'][0]['read_write'])

    def test_library_relative_path_refused(self):
        with patch.object(doctor.ctypes, 'CDLL') as load:
            self.assertFalse(doctor.library_check('libmongoose_j2534.so')['loadable']); load.assert_not_called()
    def test_library_absolute_path_hashed(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(doctor.ctypes, 'CDLL', return_value=object()) as load:
            result = doctor.library_check(f.name)
        load.assert_called_once_with(f.name)
        self.assertEqual(result['sha256'], 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')
    def test_library_missing(self):
        with patch.object(doctor.ctypes, 'CDLL', side_effect=OSError('missing')):
            self.assertFalse(doctor.library_check()['loadable'])

    def test_library_missing_symbols(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(doctor.ctypes, 'CDLL', return_value=object()):
            self.assertEqual(doctor.library_check(f.name)['missing_symbols'], list(doctor.SYMBOLS))

    def test_other_vendor_device_reported_not_supported(self):
        self.add_usb(pid='0105')
        self.assertEqual(doctor.vendor_candidates(self.sys)[0]['product'], '0105')
        self.assertEqual(doctor.discover(self.sys, self.dev), [])

    def test_multiple_adapters_not_ready(self):
        self.add_tty(self.add_usb())
        self.add_usb(name='1-2')
        self.assertEqual(doctor.readiness(doctor.discover(self.sys, self.dev),
                          {'loadable': True, 'missing_symbols': []}), 'multiple_adapters_select_explicitly')

    def test_ready_one_adapter(self):
        self.add_tty(self.add_usb())
        self.assertEqual(doctor.readiness(doctor.discover(self.sys, self.dev),
                         {'loadable': True, 'missing_symbols': []}), 'ready_for_bench')

    def test_all_14_exports_checked(self):
        self.assertEqual(len(set(doctor.SYMBOLS)), 14)

    def test_missing_export_prevents_readiness(self):
        self.add_tty(self.add_usb())
        self.assertEqual(doctor.readiness(doctor.discover(self.sys, self.dev),
                         {'loadable': True, 'missing_symbols': ['PassThruReadMsgs']}), 'not_ready')

if __name__ == '__main__': unittest.main()
