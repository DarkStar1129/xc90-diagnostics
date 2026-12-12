import unittest
from xc90.offline_registry import OfflineJobRegistry

class ManualThread:
    pending=[]
    def __init__(self,target,daemon):self.target=target
    def start(self):self.pending.append(self.target)

class RegistryTests(unittest.TestCase):
    def setUp(self):
        ManualThread.pending.clear();self.allowed=True;self.called=[]
        self.r=OfflineJobRegistry(lambda e:'Safe error',lambda:self.allowed,thread_factory=ManualThread)
        def job(inputs,cancel,progress):
            self.called.append(inputs)
            for i in range(1000):progress(str(i))
            if inputs==('error',):raise ValueError('/private/path')
            return inputs
        self.r.register('review',job)
    def run_next(self):ManualThread.pending.pop(0)()
    def test_serial_and_progress_coalescing(self):
        a=self.r.submit('review',('a',),'one');b=self.r.submit('review',('b',),'two')
        self.assertNotEqual(a,b);self.assertEqual(len(ManualThread.pending),1)
        self.run_next();events=self.r.poll();self.assertEqual(events[0].result,('a',));self.assertEqual(events[0].status.progress_text,'999')
        self.run_next();self.assertEqual(self.r.poll()[0].result,('b',));self.assertTrue(self.r.drained())
    def test_cancel_queued_and_running(self):
        a=self.r.submit('review',('a',),'one');b=self.r.submit('review',('b',),'two')
        self.r.cancel_owner('two');self.r.cancel(a);self.run_next()
        self.assertEqual([e.status.state for e in self.r.poll()],['CANCELLED','CANCELLED']);self.assertEqual(self.called,[])
    def test_gate_at_delivery(self):
        self.r.submit('review',('a',),'one');self.run_next();self.allowed=False
        e=self.r.poll()[0];self.assertEqual(e.status.state,'DISCARDED');self.assertIsNone(e.result)
    def test_invalidation(self):
        self.r.submit('review',('a',),'one');self.run_next();self.r.invalidate();e=self.r.poll()[0];self.assertEqual(e.status.state,'DISCARDED');self.assertIsNone(e.result)
    def test_error_safe_and_shutdown(self):
        self.r.submit('review',('error',),'one');self.run_next();e=self.r.poll()[0];self.assertEqual(e.status.error_text,'Safe error');self.assertEqual(e.status.state,'FAILED')
        self.r.submit('review',('a',),'one');self.r.begin_shutdown();self.assertFalse(self.r.drained());self.run_next();self.assertTrue(self.r.drained())
        with self.assertRaises(ValueError):self.r.submit('review',('b',),'one')
    def test_limits_and_inputs(self):
        with self.assertRaises(ValueError):self.r.submit('transport',(),'one')
        with self.assertRaises(ValueError):self.r.submit('review',(object(),),'one')
        for i in range(5):self.r.submit('review',(i,),'one')
        with self.assertRaises(ValueError):self.r.submit('review',(6,),'one')
