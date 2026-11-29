import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from xc90.review import engine_statistics, load_report, render_review


def report():
    return {"application": "XC90 Workbench", "version": "0.1.6", "source": "hardware",
            "samples": [], "polling": {"mode": "not started"}}


class ReviewTests(unittest.TestCase):
    def test_empty_missing_results_are_not_clean_scan(self):
        text = render_review(report())
        self.assertIn("communication completeness unknown", text)
        self.assertIn("No Volvo operations recorded", text)
        self.assertIn("No standard OBD fault results recorded", text)
        self.assertIn("Live polling was not started", text)

    def test_stats_group_by_responder_pid_and_unit(self):
        data = report()
        base = {"address": "18DAF110", "pid": "05", "unit": "C", "name": "Coolant"}
        data["samples"] = [dict(base, value=10, time_utc="2030"), dict(base, value=20, time_utc="2010"),
                           dict(base, value=30, time_utc="2020"), dict(base, value=50, unit="F"),
                           dict(base, value=99, address="OTHER")]
        rows, skipped = engine_statistics(data)
        self.assertEqual((len(rows), skipped), (3, 0))
        row = rows[0]
        self.assertEqual((row["minimum"], row["maximum"], row["mean"], row["last"], row["count"]),
                         (10, 30, 20, 30, 3))
        self.assertEqual(row["last_time"], "2020")

    def test_invalid_numeric_values_excluded(self):
        data = report()
        data["samples"] = [{"address": "ECM", "pid": "0C", "unit": "rpm", "value": v}
                           for v in (None, True, "10", float("nan"), float("inf"), 0)]
        rows, skipped = engine_statistics(data)
        self.assertEqual(skipped, 5)
        self.assertEqual(rows[0]["last"], 0)

    def test_fault_filters_retained_and_failed_empty_is_unknown(self):
        data = report()
        data["volvo_diagnostics"] = [
            {"module": "ECM", "responses": [{"status": "decoded", "requested_status_mask_hex": mask,
                "codes": [{"code": "ECM-U012087", "status_hex": "6C", "raw_dtc_hex": "C12087"}]}]}
            for mask in ("0C", "2E")]
        data["volvo_diagnostics"].append({"module": "TCM", "responses": [{"status": "timeout", "codes": []}]})
        text = render_review(data)
        self.assertEqual(text.count("ECM-U012087"), 2)
        self.assertIn("Requested status mask: 0C", text)
        self.assertIn("Requested status mask: 2E", text)
        self.assertIn("UNKNOWN (timeout)", text)
        self.assertNotIn("No codes returned", text)

    def test_valid_empty_filtered_reply(self):
        data = report()
        data["volvo_diagnostics"] = [{"module": "TCM", "responses": [
            {"status": "decoded", "codes": [], "requested_status_mask_hex": "20"}]}]
        text = render_review(data)
        self.assertIn("No codes returned for this filter", text)
        self.assertIn("Requested status mask: 20", text)

    def test_communication_success_does_not_hide_faults(self):
        data = report()
        data["diagnostic_checks"] = [{"status": "complete; all checks passed", "obd_after_verified": True}]
        data["transport_diagnostics"] = {"requests": [
            {"phase": "complete", "completion_reason": "all configured responders replied", "elapsed_ms": 100},
            {"phase": "complete", "completion_reason": "deadline", "elapsed_ms": 500}]}
        text = render_review(data)
        self.assertIn("all configured replies: 1; other outcomes: 1", text)
        self.assertIn("not a fault-free vehicle", text)
        self.assertIn("engine replies afterward: verified", text)
        self.assertIn("mean 300.0 ms; maximum 500.0 ms", text)

    def test_simulation_and_unknown_source_labeled(self):
        for source, expected in (("simulation", "SIMULATED DATA"), ("other", "SOURCE UNKNOWN")):
            data = report()
            data["source"] = source
            self.assertIn(expected, render_review(data))

    def test_adaptive_rate_is_aggregate(self):
        data = report()
        data["polling"] = {"mode": "adaptive", "attempts": 20, "elapsed_s": 4}
        self.assertIn("5.00 aggregate requests/s (not per parameter)", render_review(data))

    def test_non_workbench_or_bad_structure_rejected(self):
        for bad in ([], {}, {"application": "other"}, dict(report(), samples=["bad"]),
                    dict(report(), codes={"row": None}), dict(report(), polling=None),
                    dict(report(), volvo_diagnostics=[{"responses": [{"codes": "bad"}]}])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_review(bad)

    def test_read_bom_and_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(json.dumps(report()), encoding="utf-8-sig")
            self.assertEqual(load_report(path), report())
            with patch("xc90.review.MAX_REPORT_BYTES", 8), self.assertRaises(ValueError):
                load_report(path)

    def test_invalid_file_fails_clearly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for content in (b"not json", b"\xff\xfe"):
                path.write_bytes(content)
                with self.assertRaisesRegex(ValueError, "Cannot read"):
                    load_report(path)

    def test_review_does_not_mutate_input(self):
        data = report()
        original = copy.deepcopy(data)
        render_review(data)
        self.assertEqual(original, data)

    def test_cli_works_without_driver_and_preserves_original(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            path, output = Path(directory) / "input.json", Path(directory) / "review.txt"
            raw = json.dumps(report())
            path.write_text(raw)
            command = [sys.executable, str(root / "main.py"), "--review-report", str(path), "--review-output"]
            good = subprocess.run(command + [str(output)], capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn("HARDWARE RECORDING", output.read_text())
            bad = subprocess.run(command + [str(path)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(path.read_text(), raw)

    def test_review_has_no_transport_dependency(self):
        root = Path(__file__).resolve().parents[1]
        code = "import sys; import xc90.review; assert 'xc90.j2534' not in sys.modules; assert 'xc90.session' not in sys.modules"
        result = subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
