import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from xc90.vida_log import inspect_text, render_log_review, tcm_summary
from xc90.tcm_evidence import render_evidence
from tk_test_support import application


H = "Starting new logsession: 2026-10-16 20:18:01\n"


def line(text, level="VehCom", time="20:18:10,000"):
    return "%s [DiagConnection][A][%s] %s\n" % (time, level, text)


REQ = line("VehComm request: Ecu '18', Message '22F191'")
RESP = line("VehComm response: '62F191'" + "")
FAIL = line("Complete readout failed, setting reference mode", "Error")
CONVERT = line("Could not convert property: Node='Output' Name='EcuType' Types='String->Int' Value='CPM'", "Error")
SCRIPT = line("Running script: ScriptInfo docno: 'VCC-246740' version:'1.13' title: 'ECU identification, P2 20V8'", "Info")


class ReadoutFailureTests(unittest.TestCase):
    def test_reply_then_failure_and_release_are_visible(self):
        data = inspect_text(H + "VIDA release: VIDA2012D\n" + SCRIPT + REQ + RESP + CONVERT + FAIL)
        summary = tcm_summary(data["sessions"][0])
        self.assertTrue(summary["replies_before_failure"])
        self.assertEqual(len(summary["failures"]), 1)
        for output in (render_log_review(data), render_evidence([("test", data)])):
            self.assertIn("VIDA2012D", output)
            self.assertIn("TCM replied before an overall VIDA readout failure", output)
            self.assertIn("VCC-246740", output)
            self.assertIn("Value='CPM'", output)

    def test_failure_before_reply_not_reversed(self):
        s = inspect_text(H + FAIL + REQ + RESP)["sessions"][0]
        self.assertFalse(tcm_summary(s)["replies_before_failure"])

    def test_old_reply_not_used_for_new_session(self):
        d = inspect_text(H + "VIDA release: VIDA2014D\n" + REQ + RESP + H + CONVERT + FAIL)
        s = d["sessions"][-1]
        self.assertEqual(s["release"], "not recorded")
        self.assertFalse(tcm_summary(s)["replies_before_failure"])

    def test_conversion_alone_not_claimed_as_complete_failure(self):
        s = inspect_text(H + CONVERT)["sessions"][0]
        self.assertEqual(tcm_summary(s)["failures"], [])

    def test_negative_reply_counts_but_pending_does_not(self):
        for payload, expected in (("7F2231", True), ("7F2278", False)):
            s = inspect_text(H + REQ + line("VehComm response: '%s'" % payload) + FAIL)["sessions"][0]
            self.assertEqual(tcm_summary(s)["replies_before_failure"], expected)

    def test_line_order_used_despite_wrong_clock(self):
        s = inspect_text(H + REQ + RESP + line("Complete readout failed", "Error", "00:00:00,000"))["sessions"][0]
        self.assertTrue(tcm_summary(s)["replies_before_failure"])

    def test_specification_exception_separate(self):
        d = inspect_text(H + line("GetVehCommSpecification threw an exception.", "Error"))
        s = tcm_summary(d["sessions"][0])
        self.assertEqual(len(s["specifications"]), 1)
        self.assertFalse(s["failures"])


class ExportReminderTests(unittest.TestCase):
    def make_app(self):
        Application = application()
        app = Application.__new__(Application)
        app.session = SimpleNamespace(recording_count=2, source="hardware")
        app.saved_recording_count = 0
        app.recording_save_status = Mock()
        app.status = Mock()
        return app

    def test_successful_json_clears_pending_but_new_run_restores_it(self):
        app = self.make_app()
        with patch("xc90.ui.filedialog.asksaveasfilename", return_value="test.json"):
            app.export("json", Mock())
        self.assertEqual(app.saved_recording_count, 2)
        self.assertIn("through recording #2", app.recording_save_status.set.call_args[0][0])
        app.session.recording_count += 1
        app.update_recording_save_status()
        self.assertIn("1 recording(s) not yet exported", app.recording_save_status.set.call_args[0][0])

    def test_csv_and_cancel_do_not_clear_pending(self):
        for extension, path in (("csv", "test.csv"), ("json", "")):
            app = self.make_app()
            with patch("xc90.ui.filedialog.asksaveasfilename", return_value=path):
                app.export(extension, Mock())
            self.assertEqual(app.saved_recording_count, 0)

    def test_write_failure_does_not_clear_pending(self):
        app = self.make_app()
        with patch("xc90.ui.filedialog.asksaveasfilename", return_value="test.json"), patch("xc90.ui.messagebox.showerror"):
            app.export("json", Mock(side_effect=OSError("disk full")))
        self.assertEqual(app.saved_recording_count, 0)

    def test_no_runs_and_disconnected_session(self):
        app = self.make_app()
        app.session.recording_count = 0
        app.update_recording_save_status()
        self.assertIn("No timed/live recordings", app.recording_save_status.set.call_args[0][0])
        app.session.recording_count = 1
        app.connected = False
        app.update_recording_save_status()
        self.assertIn("1 recording(s) not yet exported", app.recording_save_status.set.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
