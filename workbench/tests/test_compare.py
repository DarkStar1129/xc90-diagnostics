import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from xc90.compare import (check_pair, fault_changes, fault_read, identity_fields,
                          latest_operations, render_comparison)
from xc90.review import number, save_text


def report():
    return {"application": "XC90 Workbench", "source": "hardware", "version": "0.1.6",
            "vins": {"ECM": "YV4TEST0000000000"}, "samples": [], "volvo_diagnostics": []}


def code(status="6C"):
    return {"code": "ECM-U012087", "raw_dtc_hex": "C12087", "status_hex": status}


def faults(codes, mask="0C", status="decoded", available="FE"):
    return {"module": "ECM", "target": "10",
            "operation": "ECM fault codes" if mask == "0C" else "ECM broader faults",
            "responses": [{"request": "19 02 " + mask, "status": status, "codes": codes,
                           "requested_status_mask_hex": mask, "status_availability_mask_hex": available}]}


class ComparisonTests(unittest.TestCase):
    def test_different_vin_rejected_missing_flagged(self):
        a, b = report(), report()
        b["vins"] = {"ECM": "OTHER"}
        with self.assertRaisesRegex(ValueError, "different VINs"):
            check_pair(a, b)
        b["vins"] = {}
        self.assertIn("VIN missing", render_comparison(a, b))

    def test_ambiguous_vin_and_mixed_sources_rejected(self):
        for change in ({"vins": {"A": "ONE", "B": "TWO"}}, {"source": "simulation"}, {"source": "unknown"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_pair(report(), dict(report(), **change))

    def test_simulation_comparison_is_labeled(self):
        a = dict(report(), source="simulation")
        self.assertIn("SIMULATED DATA - fictional", render_comparison(a, a))

    def test_fault_added_not_returned_and_status_changes(self):
        empty = fault_read(faults([]), "19020C")
        present = fault_read(faults([code()]), "19020C")
        changed = fault_read(faults([code("68")]), "19020C")
        self.assertEqual(fault_changes(empty, present)["new"], ["C12087"])
        self.assertEqual(fault_changes(present, empty)["not_returned"], ["C12087"])
        self.assertEqual(fault_changes(present, changed)["status_changed"], ["C12087"])
        self.assertEqual(fault_changes(present, present)["unchanged"], ["C12087"])

    def test_failed_missing_and_different_availability_are_unknown(self):
        good = fault_read(faults([]), "19020C")
        for bad in (None, faults([], status="timeout"), faults([], available="FF")):
            self.assertIsNone(fault_changes(good, fault_read(bad, "19020C")))

    def test_fault_filter_mismatch_is_not_empty_success(self):
        self.assertFalse(fault_read(faults([], mask="2E"), "19020C")["known"])
        data = faults([])
        data["responses"][0]["requested_status_mask_hex"] = "2E"
        self.assertFalse(fault_read(data, "19020C")["known"])

    def test_incomplete_or_duplicate_faults_are_unknown(self):
        for values in ([{"code": "U012087"}], [code(), code()]):
            self.assertFalse(fault_read(faults(values), "19020C")["known"])
        data = faults([])
        del data["responses"][0]["codes"]
        self.assertFalse(fault_read(data, "19020C")["known"])

    def test_latest_attempt_uses_record_order_and_preserves_failure(self):
        a, b = report(), report()
        a["volvo_diagnostics"] = [faults([code()])]
        b["volvo_diagnostics"] = [dict(faults([]), time_utc="2030"),
                                  dict(faults([], status="timeout"), time_utc="2010")]
        text = render_comparison(a, b)
        self.assertIn("B: UNKNOWN (timeout)", text)
        self.assertNotIn("Not returned in B for this filter:", text)

    def test_fault_masks_are_not_combined(self):
        a, b = report(), report()
        a["volvo_diagnostics"] = [faults([code()])]
        b["volvo_diagnostics"] = [faults([], mask="2E")]
        text = render_comparison(a, b)
        self.assertEqual(text.count("NOT COMPARABLE: missing/failed"), 2)
        self.assertNotIn("Not returned in B for this filter:", text)

    def test_empty_in_b_not_claimed_cleared(self):
        a, b = report(), report()
        a["volvo_diagnostics"] = [faults([code()])]
        b["volvo_diagnostics"] = [faults([])]
        text = render_comparison(a, b)
        self.assertIn("Not returned in B for this filter: ECM-U012087", text)
        self.assertIn("does NOT mean cleared, repaired", text)

    def test_latest_partial_identity_does_not_reuse_older_values(self):
        good = {"module": "TCM", "target": "18", "operation": "Identification", "responses": [
            {"request": "22 F1 91", "did": "F191", "value": "30735597 AA", "status": "decoded"}]}
        failed = copy.deepcopy(good)
        failed["responses"][0]["status"] = "timeout"
        a, b = report(), report()
        a["volvo_diagnostics"] = [good]
        b["volvo_diagnostics"] = [good, failed]
        last = latest_operations(b)[("TCM", "18", "Identification")]
        self.assertIsNone(identity_fields(last)["F191"])
        self.assertIn("F191: A 30735597 AA | B unknown/not recorded | UNKNOWN", render_comparison(a, b))

    def test_changed_identity_is_reported(self):
        a, b = report(), report()
        op = {"module": "TCM", "target": "18", "operation": "Identification", "responses": [
            {"did": "F188", "status": "decoded", "value": "SW-A"}]}
        a["volvo_diagnostics"] = [op]
        b["volvo_diagnostics"] = [copy.deepcopy(op)]
        b["volvo_diagnostics"][0]["responses"][0]["value"] = "SW-B"
        self.assertIn("F188: A SW-A | B SW-B | CHANGED", render_comparison(a, b))

    def test_engine_delta_direction_and_units(self):
        a, b = report(), report()
        sample = {"address": "ECM", "pid": "05", "name": "Coolant", "unit": "C", "value": 20}
        a["samples"] = [sample]
        b["samples"] = [dict(sample, value=35)]
        text = render_comparison(a, b)
        self.assertIn("mean: A 20.000 | B 35.000 | difference +15.000", text)
        b["samples"][0]["unit"] = "F"
        self.assertEqual(render_comparison(a, b).count("NOT COMPARABLE: only recorded in"), 2)

    def test_timing_matches_request_and_responders_excludes_timeouts(self):
        a, b = report(), report()
        good = {"request_id": "18DB33F1", "request": "01 0C", "expected_responders": ["18DAF110"],
                "phase": "complete", "completion_reason": "all configured responders replied", "elapsed_ms": 100}
        a["transport_diagnostics"] = {"requests": [good, dict(good, completion_reason="deadline", elapsed_ms=900)]}
        b["transport_diagnostics"] = {"requests": [dict(good, elapsed_ms=80)]}
        text = render_comparison(a, b)
        self.assertIn("Complete replies / attempts: A 1/2 | B 1/1", text)
        self.assertIn("Mean duration: A 100.0 ms (n=1) | B 80.0 ms (n=1) | difference -20.0 ms", text)
        b["transport_diagnostics"]["requests"][0]["expected_responders"] = ["OTHER"]
        self.assertNotIn("Mean duration:", render_comparison(a, b))

    def test_input_not_mutated(self):
        a, b = report(), report()
        a["volvo_diagnostics"] = [faults([code()])]
        original = copy.deepcopy((a, b))
        render_comparison(a, b)
        self.assertEqual((a, b), original)

    def test_same_path_and_hardlink_output_preserves_both_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b, alias = (Path(directory) / name for name in ("a.json", "b.json", "alias.txt"))
            a.write_text("A"); b.write_text("B")
            for path in (a, b):
                with self.assertRaises(ValueError):
                    save_text(path, "overwritten", (a, b))
            os.link(str(b), str(alias))
            with self.assertRaises(ValueError):
                save_text(alias, "overwritten", (a, b))
            self.assertEqual((a.read_text(), b.read_text()), ("A", "B"))

    def test_cli_comparison_no_transport_import_and_output(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            a, b, out = (Path(directory) / name for name in ("a.json", "b.json", "comparison.txt"))
            a.write_text(json.dumps(report())); b.write_text(json.dumps(report()))
            result = subprocess.run([sys.executable, str(root / "main.py"), "--compare-reports", str(a), str(b),
                                     "--compare-output", str(out)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("RECORDING COMPARISON", out.read_text())
        code_text = "import sys; import xc90.compare; assert 'xc90.j2534' not in sys.modules"
        result = subprocess.run([sys.executable, "-c", code_text], cwd=str(root), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_extreme_integer_sample_is_rejected(self):
        self.assertFalse(number(10 ** 1000))
        a = report()
        a["samples"] = [{"pid": None, "value": 1}]
        self.assertIn("RPM not recorded", render_comparison(a, a))


if __name__ == "__main__":
    unittest.main()
