import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from xc90.tcm_evidence import load_evidence, render_evidence
from xc90.vida_log import inspect_text, tcm_summary, render_log_review


def line(message, level="VehCom"):
    return "17:18:12,000 [DiagConnection][A][%s] %s\n" % (level, message)


HEADER = "Starting new logsession: 2026-10-16 17:18:12\n"
REQUEST = line("VehComm request: Ecu '18', Message '190220'")
REPLY = line("VehComm response: '5902FF'")
DISABLED = line("Access disabled for ecu 'TCM'", "Warning")
PROFILE = line("The SessionManager has not been initialized correctly => incorrect profile", "Warning")


def report(source="hardware", vin="YV4TEST0000000000"):
    return {"application": "XC90 Workbench", "source": source, "vins": {"ECM": vin}, "volvo_diagnostics": [{
        "module": "TCM", "status": "read complete", "source": source,
        "responses": [{"status": "decoded", "did": did, "value": did + "-test"}
                      for did in ("F110", "F191", "F18C", "F188")]}]}


class TcmEvidenceTests(unittest.TestCase):
    def test_historical_success_does_not_hide_latest_disabled(self):
        data = inspect_text(HEADER + REQUEST + REPLY + HEADER + DISABLED + PROFILE)
        self.assertEqual(tcm_summary(data["sessions"][0])["positive"], 1)
        last = tcm_summary(data["sessions"][-1])
        self.assertEqual(last["total"], 0)
        self.assertIn("access disabled", last["state"])
        text = render_evidence([("vehicle.log", data)])
        self.assertIn("OLDER SESSION 1", text)
        self.assertIn("LATEST SESSION 2", text)
        self.assertIn("does not prove the cause", text)

    def test_unsupported_service_still_counts_as_request(self):
        data = inspect_text(HEADER + line("VehComm request: Ecu '0018', Message '1003'"))
        s = tcm_summary(data["sessions"][0])
        self.assertEqual((s["total"], s["inspected"]), (1, 0))
        self.assertIn("does not decode", s["state"])
        self.assertNotIn("no direct TCM requests logged", s["state"])

    def test_negative_reply_is_reachability_not_absence(self):
        data = inspect_text(HEADER + REQUEST + line("VehComm response: '7F1931'"))
        self.assertIn("the target replied", tcm_summary(data["sessions"][0])["state"])

    def test_unanswered_is_unknown(self):
        data = inspect_text(HEADER + REQUEST)
        s = tcm_summary(data["sessions"][0])
        self.assertEqual(s["unresolved"], 1)
        self.assertIn("no matching final replies", s["state"])

    def test_mixed_replies_and_disabled_retains_both(self):
        text = render_log_review(inspect_text(HEADER + REQUEST + REPLY + DISABLED))
        self.assertIn("Both replies and disabled-access", text)

    def test_simulation_and_unknown_excluded(self):
        for source in ("simulation", "unknown"):
            text = render_evidence([], report(source))
            self.assertIn("excluded from vehicle communication evidence", text)
            self.assertNotIn("Complete TCM identity reads: 1", text)

    def test_hardware_identity_comparison_and_changed_identity(self):
        r = report()
        self.assertIn("all retained reads match", render_evidence([], r))
        import copy
        changed = copy.deepcopy(r["volvo_diagnostics"][0])
        changed["responses"][0]["value"] = "DIFFERENT"
        r["volvo_diagnostics"].append(changed)
        self.assertIn("DIFFERENT identities", render_evidence([], r))

    def test_partial_and_simulated_operations_not_counted(self):
        r = report()
        r["volvo_diagnostics"][0]["responses"].pop()
        self.assertIn("Complete TCM identity reads: 0", render_evidence([], r))
        r = report()
        r["volvo_diagnostics"][0]["source"] = "simulation"
        self.assertIn("Complete TCM identity reads: 0", render_evidence([], r))

    def test_vin_mismatch_and_missing_are_explicit(self):
        data = inspect_text(HEADER + line("Vehicle identified: YV4TEST0000000000"))
        self.assertIn("VIN text matches", render_evidence([("a", data)], report()))
        self.assertIn("VIN MISMATCH", render_evidence([("a", data)], report(vin="OTHER")))
        data = inspect_text(HEADER)
        self.assertIn("VIN correlation incomplete", render_evidence([("a", data)], report()))

    def test_filters_and_malformed_rows(self):
        r = report()
        r["volvo_diagnostics"][0]["responses"].append({"status": "decoded", "codes": [],
                                                       "requested_status_mask_hex": "20"})
        self.assertIn("filter 20 | 0 returned code(s)", render_evidence([], r))
        r["volvo_diagnostics"][0]["responses"] = [42]
        with self.assertRaises(ValueError):
            render_evidence([], r)

    def test_cli_source_protection_and_no_transport_import(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.log"
            original = HEADER + DISABLED
            path.write_text(original)
            cmd = [sys.executable, str(root / "main.py"), "--tcm-evidence", str(path)]
            run = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("TCM access disabled", run.stdout)
            bad = subprocess.run(cmd + ["--tcm-output", str(path)], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(path.read_text(), original)
        code = "import sys; import xc90.tcm_evidence; assert 'xc90.j2534' not in sys.modules; assert 'xc90.session' not in sys.modules"
        run = subprocess.run([sys.executable, "-c", code], cwd=str(root), capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_file_count_guard(self):
        for paths in ([], ["missing"] * 9):
            with self.assertRaises(ValueError):
                load_evidence(paths)


if __name__ == "__main__":
    unittest.main()
