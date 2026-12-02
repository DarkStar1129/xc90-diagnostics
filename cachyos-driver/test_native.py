"""SDK bindings against the real compiled library. Opt-in: MONGOOSE_TEST_LIBRARY=/abs/path/libmongoose_j2534.so.

No adapter is opened: every call uses an invalid handle, or a serial selector that cannot match, which
upstream rejects after a sysfs scan and before opening any device node. Run by the PKGBUILD check().
"""
import ctypes as C
import os
import unittest
from mongoose_j2534 import Driver, J2534Error, ReadLossError, StateError
from mongoose_j2534 import abi as a

LIBRARY = os.environ.get('MONGOOSE_TEST_LIBRARY')


@unittest.skipUnless(LIBRARY, 'set MONGOOSE_TEST_LIBRARY to an absolute libmongoose_j2534.so path')
class NativeTests(unittest.TestCase):
    def driver(self, device=None, channel=None):
        d = Driver(LIBRARY)
        d._device, d._channel = device, channel  # invalid handles; nothing is open
        return d

    def test_all_exports_bound(self):
        d = Driver(LIBRARY)
        for name, args in a.SIGNATURES.items():
            with self.subTest(name=name):
                self.assertEqual(list(getattr(d._lib, name).argtypes), list(args))

    def test_unmatched_serial_is_not_connected(self):
        d = Driver(LIBRARY)
        with self.assertRaises(J2534Error) as ctx: d.open('serial:NO-SUCH-ADAPTER-0')
        self.assertIn(ctx.exception.status_name, ('ERR_DEVICE_NOT_CONNECTED',))
        self.assertTrue(ctx.exception.detail)  # PassThruGetLastError text came back through ctypes
        with self.assertRaises(StateError): d.open('serial:NO-SUCH-ADAPTER-0')

    def test_invalid_device_handle(self):
        d = self.driver(device=0xDEAD)
        for call in (d.read_version, d.read_battery_mv):
            with self.subTest(call=call.__name__), self.assertRaises(J2534Error) as ctx: call()
            self.assertEqual(ctx.exception.status_name, 'ERR_INVALID_DEVICE_ID')
        d._device = None

    def test_read_invalid_channel_is_not_a_loss(self):
        d = self.driver(device=0xDEAD, channel=0xBEEF)
        with self.assertRaises(J2534Error) as ctx: d.read_can(count=4, timeout_ms=0)
        self.assertNotIsInstance(ctx.exception, ReadLossError)
        self.assertEqual(ctx.exception.status_name, 'ERR_INVALID_CHANNEL_ID')
        self.assertIsNone(ctx.exception.batch)
        d._device = d._channel = None

    def test_native_argument_checks(self):
        lib = Driver(LIBRARY)._lib
        n = a.U32(0)
        self.assertEqual(lib.PassThruReadMsgs(1, (a.PassThruMsg * 1)(), C.byref(n), 0), a.Status.ERR_INVALID_CHANNEL_ID)
        self.assertEqual(lib.PassThruGetLastError(None), a.Status.ERR_NULL_PARAMETER)
        self.assertEqual(lib.PassThruIoctl(0xDEAD, 0x7777, None, None), a.Status.ERR_INVALID_IOCTL_ID)


if __name__ == '__main__':
    unittest.main()
