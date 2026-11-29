from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from xc90.vida_log import inspect_text, load_log, render_log_review


HEADER = "Starting new logsession: 2026-10-12 12:23:15\n"


def line(message, thread="00B", time="12:23:31,000", component="DiagConnection", level="VehCom"):
    return "%s [%s][%s][%s] %s\n" % (time, component, thread, level, message)


def request(payload="190220", target="18", **kwargs):
    return line("VehComm request: Ecu '%s', Message '%s'" % (target, payload), **kwargs)


def response(payload="5902FF", **kwargs):
    return line("VehComm response: '%s'" % payload, **kwargs)


class VidaLogTests(unittest.TestCase):
    def test_empty_filtered_tcm_reply_decodes(self):
        data = inspect_text(HEADER + request() + response())
        row = data["sessions"][0]["records"][0]
        self.assertEqual(row["decoded"]["codes"], [])
        self.assertEqual(row["decoded"]["requested_status_mask_hex"], "20")
        self.assertEqual((row["line"], row["response_line"]), (2, 3))

    def test_exact_identity_decode(self):
        raw = "62F191" + b"30735597 AA".ljust(24, b"\x00").hex()
        row = inspect_text(HEADER + request("22F191") + response(raw))["sessions"][0]["records"][0]
        self.assertEqual(row["decoded"]["value"], "30735597 AA")

    def test_interleaved_threads_do_not_cross_pair(self):
        text = HEADER + request(thread="A") + request("19020C", "10", thread="B")
        text += response("5902FE", thread="B") + response(thread="A")
        rows = inspect_text(text)["sessions"][0]["records"]
        self.assertEqual(rows[0]["response"], "5902FF")
        self.assertEqual(rows[1]["response"], "5902FE")

    def test_thread_mismatch_stays_unknown(self):
        data = inspect_text(HEADER + request(thread="A") + response(thread="B"))
        session = data["sessions"][0]
        self.assertEqual(session["unmatched_responses"], 1)
        self.assertNotIn("response", session["records"][0])

    def test_session_boundary_discards_pending(self):
        data = inspect_text(HEADER + request() + HEADER + response())
        self.assertNotIn("response", data["sessions"][0]["records"][0])
        self.assertEqual(data["sessions"][1]["unmatched_responses"], 1)

    def test_new_unsupported_request_invalidates_pending(self):
        data = inspect_text(HEADER + request() + request("AE11", "40") + response())
        session = data["sessions"][0]
        self.assertEqual(session["other_requests"], 1)
        self.assertNotIn("response", session["records"][0])

    def test_wrong_did_not_matched_then_correct_reply(self):
        text = HEADER + request("22E669") + response("62E67001") + response("62E66902")
        session = inspect_text(text)["sessions"][0]
        self.assertEqual(session["mismatched_responses"], 1)
        self.assertEqual(session["records"][0]["response"], "62E66902")
        self.assertNotIn("decoded", session["records"][0])
        self.assertIn("raw evidence only", session["records"][0]["decode_note"])

    def test_pending_then_positive_and_negative_final(self):
        text = HEADER + request("22E669") + response("7F2278") + response("62E66900")
        row = inspect_text(text)["sessions"][0]["records"][0]
        self.assertEqual(row["pending_count"], 1)
        self.assertEqual(row["status"], "matching positive header recorded")
        row = inspect_text(HEADER + request("22E669") + response("7F2231"))["sessions"][0]["records"][0]
        self.assertEqual(row["status"], "negative reply recorded: NRC 31")

    def test_malformed_positive_not_reported_as_verified_decode(self):
        row = inspect_text(HEADER + request("22F191") + response("62F19101"))["sessions"][0]["records"][0]
        self.assertNotIn("decoded", row)
        self.assertIn("decoding failed", row["decode_note"])

    def test_parameter_refs_and_profile_warnings(self):
        text = HEADER + line("Database: CarCom, SP: vadis_GetParameterData, EcuId: 416, TextId: 64001, Id: DA04",
                             component="CarComRepository", level="Event")
        text += line("Access disabled for ecu 'TCM'", component="DiagnosticVehCom", level="Warning")
        data = inspect_text(text)
        self.assertEqual(data["sessions"][0]["parameters"][0]["identifier"], "DA04")
        self.assertIn("TCM/profile notices", render_log_review(data))
        self.assertIn("does not establish module absence", render_log_review(data))

    def test_no_header_date_not_invented(self):
        data = inspect_text(request() + response())
        self.assertEqual(data["sessions"][0]["start"], "header not present; date unknown")

    def test_raw_can_lines_are_not_semantic_replies(self):
        text = HEADER + request() + line("<--- (0) 18,DA,F1,18,59,02,FF,", component="J2534ChannelMana")
        row = inspect_text(text)["sessions"][0]["records"][0]
        self.assertNotIn("response", row)

    def test_file_encodings_size_and_invalid_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vehicle.log"
            for encoding in ("utf-8-sig", "utf-16", "cp1252"):
                path.write_text(HEADER + request() + response() + "é\n", encoding=encoding)
                self.assertEqual(len(load_log(path)["sessions"][0]["records"]), 1)
            with patch("xc90.vida_log.MAX_LOG_BYTES", 8), self.assertRaises(ValueError):
                load_log(path)
            path.write_bytes(b"not a log")
            with self.assertRaises(ValueError):
                load_log(path)

    def test_output_cap_is_explicit(self):
        text = HEADER + "".join(line("warning %d" % i, level="Warning") for i in range(45))
        rendered = render_log_review(inspect_text(text))
        self.assertIn("45 total; first 40 shown", rendered)
        self.assertNotIn("warning 44", rendered)

    def test_cli_and_no_transport_dependency(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            log, out = Path(directory) / "input.log", Path(directory) / "output.txt"
            text = HEADER + request() + response()
            log.write_text(text)
            command = [sys.executable, str(root / "main.py"), "--vida-log", str(log), "--vida-output"]
            good = subprocess.run(command + [str(out)], capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn("Filter 20: 0 returned code(s)", out.read_text())
            bad = subprocess.run(command + [str(log)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(log.read_text(), text)
        source = "import sys; import xc90.vida_log; assert 'xc90.j2534' not in sys.modules; assert 'xc90.session' not in sys.modules"
        result = subprocess.run([sys.executable, "-c", source], cwd=str(root), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
