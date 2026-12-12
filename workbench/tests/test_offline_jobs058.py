import threading
import unittest
from xc90.offline_jobs import OfflineJob

class OfflineJobTests(unittest.TestCase):
    def test_analysis_runs_off_caller_thread(self):
        caller=threading.get_ident()
        def work(cancel,progress):
            progress('loading');return threading.get_ident()
        job=OfflineJob(work)
        self.assertEqual(job.events.get(timeout=2),('progress','loading'))
        kind,value=job.events.get(timeout=2);self.assertEqual(kind,'result');self.assertNotEqual(value,caller)
        job.thread.join(2);self.assertFalse(job.thread.is_alive())
    def test_cancel_discards_late_result(self):
        entered=threading.Event();release=threading.Event()
        def work(cancel,progress):entered.set();release.wait(2);return 123
        job=OfflineJob(work);self.assertTrue(entered.wait(2));job.cancel();release.set()
        self.assertEqual(job.events.get(timeout=2),('cancelled',None));job.thread.join(2)
    def test_exception_reported(self):
        def work(cancel,progress):raise ValueError('test')
        job=OfflineJob(work);kind,exc=job.events.get(timeout=2);self.assertEqual(kind,'error');self.assertIsInstance(exc,ValueError);job.thread.join(2)
    def test_error_text_redacted(self):
        from tk_test_support import require_tk
        require_tk()
        from xc90.offline_review_ui import error_message
        self.assertEqual(error_message(ValueError('SQL readout missing or ambiguous')),'SQL readout missing or ambiguous')
        self.assertNotIn('private-marker',error_message(ValueError('private-marker')))
