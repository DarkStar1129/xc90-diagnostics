import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from xc90.session import Session, Simulator
from xc90.recording import settings, selected_pids
from xc90.graphs import build_series, catalog
from xc90.review import render_review


class Clock:
    now = 0.0
    def __call__(self): return self.now


class Stop:
    stopped = False
    def __init__(self, clock, at=None): self.clock, self.at = clock, at
    def is_set(self): return self.stopped or (self.at is not None and self.clock() >= self.at)
    def wait(self, seconds): self.clock.now += seconds; return self.is_set()


class Transport(Simulator):
    def __init__(self, clock, delay=0.1, missing=False, fail_at=None):
        super().__init__()
        self.clock, self.delay, self.missing, self.fail_at = clock, delay, missing, fail_at
        self.sent = []
    def request(self, payload, timeout=1):
        self.sent.append((self.clock(), payload))
        self.clock.now += self.delay
        if self.fail_at and len(self.sent) >= self.fail_at:
            raise RuntimeError("test driver failure")
        return {} if self.missing else super().request(payload, timeout)


def setup(delay=0.1, missing=False, fail_at=None):
    clock = Clock()
    transport = Transport(clock, delay, missing, fail_at)
    session = Session(transport, clock=clock)
    session.open(); session.supported = {0x7E8: {5, 12, 0x42}}
    return session, clock, transport


def graph_report(rows, gaps=None):
    report = {"application": "XC90 Workbench", "source": "hardware", "samples": rows}
    if gaps is not None: report["sample_gaps"] = gaps
    return report


def row(t, value, sequence, rid=1, wall="2026-10-16T00:00:00+00:00"):
    return {"address": "ECM", "pid": "0C", "unit": "rpm", "name": "RPM", "value": value,
            "elapsed_s": t, "sequence": sequence, "recording_id": rid, "time_utc": wall}


KEY = ("ECM", "0C", "rpm")


class RecordingTests(unittest.TestCase):
    def test_timed_adaptive_stops_without_further_request(self):
        s, clock, transport = setup()
        record = s.live([12], Stop(clock), duration=1)
        self.assertEqual(record["status"], "duration reached")
        self.assertAlmostEqual(record["actual_duration_s"], 1)
        self.assertTrue(all(start < 1 and payload == b"\x01\x0c" for start, payload in transport.sent))
        self.assertFalse(s.polling_summary["running"])
        self.assertIsNone(s.active_recording)

    def test_fixed_deadline_checked_between_parameters(self):
        s, clock, transport = setup(delay=0.6)
        record = s.live([5, 12, 0x42], Stop(clock), adaptive=False, duration=1)
        self.assertEqual([p for t,p in transport.sent], [b"\x01\x05", b"\x01\x0c"])
        self.assertAlmostEqual(record["actual_duration_s"], 1.2)
        self.assertEqual(record["status"], "duration reached")

    def test_inflight_overrun_is_recorded_not_resubmitted(self):
        s, clock, transport = setup(delay=2)
        record = s.live([12], Stop(clock), duration=1)
        self.assertEqual(len(transport.sent), 1)
        self.assertEqual(record["actual_duration_s"], 2)
        self.assertEqual(s.samples[0]["elapsed_s"], 2)

    def test_manual_and_prestopped_recordings(self):
        s, clock, transport = setup()
        record = s.live([12], Stop(clock, at=0.5), duration=30)
        self.assertEqual(record["status"], "stopped by user")
        self.assertLess(record["actual_duration_s"], 30)
        before = len(transport.sent)
        record = s.live([12], Stop(clock, at=0))
        self.assertEqual(record["sample_count"], 0)
        self.assertEqual(len(transport.sent), before)

    def test_error_keeps_notes_partial_run_and_finalizes(self):
        s, clock, transport = setup(fail_at=2)
        with self.assertRaises(RuntimeError):
            s.live([12], Stop(clock), duration=10, notes={"ignition": "II", "engine": "Off", "label": "baseline"})
        record = s.report()["recordings"][0]
        self.assertEqual(record["status"], "error; partial recording")
        self.assertEqual(record["sample_count"], 1)
        self.assertEqual(record["conditions"]["ignition"], "II")
        self.assertIsNone(s.active_recording)

    def test_selection_deduplicates_and_rejects_unknown(self):
        self.assertEqual(selected_pids([12,12,5], {1:{12}}), [12])
        for selection in ([], [255], [True], [5]):
            with self.assertRaises(ValueError): selected_pids(selection, {1:{12}})

    def test_invalid_configuration_sends_nothing(self):
        for duration in (0,-1,3601,True,float("nan")):
            s, clock, transport = setup()
            with self.assertRaises(ValueError): s.live([12], Stop(clock), duration=duration)
            self.assertEqual(transport.sent, [])
            self.assertEqual(len(s.recordings), 0)
        with self.assertRaises(ValueError): settings(notes={"engine":"inferred"})
        with self.assertRaises(ValueError): settings(notes={"notes":"x"*2001})

    def test_each_run_has_its_own_notes_selection_and_ids(self):
        s, clock, transport = setup()
        s.snapshot([5])
        s.live([12], Stop(clock), duration=1, notes={"label":"A", "engine":"Off"})
        s.live([5], Stop(clock), duration=1, notes={"label":"B", "engine":"Idling"})
        self.assertIsNone(s.samples[0]["recording_id"])
        self.assertEqual([r["id"] for r in s.recordings], [1,2])
        self.assertEqual(s.recordings[0]["conditions"]["engine"], "Off")
        self.assertEqual(s.recordings[1]["selected_pids"], ["05"])
        self.assertEqual(set(r["pid"] for r in s.samples if r["recording_id"]==1), {"0C"})

    def test_missing_responses_export_gaps_separately(self):
        s, clock, transport = setup(missing=True)
        record = s.live([12], Stop(clock), duration=1)
        self.assertEqual(record["sample_count"], 0)
        self.assertGreater(record["gap_count"], 0)
        self.assertIsNone(s.report()["sample_gaps"][0]["value"])

    def test_clock_changes_do_not_change_duration(self):
        s, clock, transport = setup()
        with patch("xc90.session.stamp", return_value="2010-01-01T00:00:00+00:00"):
            record = s.live([12], Stop(clock), duration=1)
        self.assertEqual(record["actual_duration_s"], 1)
        self.assertTrue(all(r["time_utc"].startswith("2010") for r in s.samples))

    def test_json_csv_and_review_preserve_metadata(self):
        s, clock, transport = setup()
        s.live([12], Stop(clock), duration=1, notes={"label":"Cold test", "ignition":"II", "engine":"Off", "notes":"Charger attached"})
        with tempfile.TemporaryDirectory() as folder:
            j,c = Path(folder)/"report.json", Path(folder)/"samples.csv"
            s.export_json(j); s.export_csv(c)
            data = json.loads(j.read_text())
            with c.open(encoding="utf-8-sig") as stream: rows=list(csv.DictReader(stream))
            self.assertEqual(rows[0]["recording_id"], "1")
            self.assertEqual(float(rows[0]["elapsed_s"]), data["samples"][0]["elapsed_s"])
            self.assertIn("Charger attached", render_review(data))
            self.assertIn("User-entered initial conditions (not measured)", render_review(data))


class GraphTests(unittest.TestCase):
    def test_explicit_missing_sample_breaks_line(self):
        result=build_series(graph_report([row(0,800,1),row(2,810,3)],[row(1,None,2)]),KEY)
        self.assertEqual([len(s) for s in result["segments"]], [1,1])
        self.assertEqual(result["gaps"], 1)

    def test_run_boundaries_and_time_gaps_break_line(self):
        result=build_series(graph_report([row(0,800,1),row(1,810,2,rid=2),row(30,820,3,rid=2)],[]),KEY)
        self.assertEqual(len(result["segments"]),3)
        result=build_series(graph_report([row(0,800,1),row(30,820,2)],[]),KEY,gap_seconds=None)
        self.assertEqual(len(result["segments"]),1)

    def test_monotonic_axis_survives_wall_clock_reversal(self):
        result=build_series(graph_report([row(10,800,1,wall="2030-01-01T00:00:00+00:00"),
                                         row(11,810,2,wall="2010-01-01T00:00:00+00:00")],[]),KEY)
        self.assertIn("monotonic",result["axis"])
        self.assertEqual([p["x"] for p in result["points"]],[0,1])

    def test_old_report_uses_timestamps_or_order(self):
        a,b=row(0,800,1),row(1,810,2,wall="2026-10-16T00:00:02+00:00")
        for r in (a,b):del r["elapsed_s"]
        result=build_series(graph_report([a,b]),KEY)
        self.assertEqual([p["x"] for p in result["points"]],[0,2])
        self.assertIn("laptop timestamps",result["axis"])
        b["time_utc"]="2010-01-01T00:00:00+00:00"
        self.assertIn("Observation index",build_series(graph_report([a,b]),KEY)["axis"])

    def test_recording_and_unit_selection(self):
        data=graph_report([row(0,800,1,rid=None),row(1,810,2),dict(row(2,820,3),unit="other")],[])
        self.assertEqual(len(catalog(data)),2)
        self.assertEqual(build_series(data,KEY,recording=1)["count"],1)
        self.assertEqual(build_series(data,KEY,recording=None)["count"],1)

    def test_bad_numbers_and_missing_timestamps_do_not_crash(self):
        a,b=row(0,float("nan"),1,wall="bad"),row(1,810,2,wall="bad")
        for r in (a,b):del r["elapsed_s"]
        result=build_series(graph_report([a,b]),KEY)
        self.assertEqual(result["count"],1)
        self.assertEqual(result["gaps"],1)
        self.assertIn("Observation index",result["axis"])

    def test_retention_limit_warning_and_empty_selection(self):
        data=graph_report([row(0,800,1)],[]);data["dropped_older_samples"]=1
        self.assertTrue(any("incomplete" in w for w in build_series(data,KEY)["warnings"]))
        self.assertEqual(build_series(data,KEY,recording=99)["count"],0)


if __name__ == "__main__":unittest.main()
