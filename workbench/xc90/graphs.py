"""Offline graph data preparation; no GUI or transport dependency."""
from datetime import datetime

from .review import clean, number, validate_report, objects


def observations(report, recording="all"):
    validate_report(report)
    rows = list(report.get("samples", [])) + list(objects(report.get("sample_gaps", []), "sample_gaps"))
    if recording != "all":
        rows = [r for r in rows if r.get("recording_id") == recording]
    if rows and all(type(r.get("sequence")) is int for r in rows):
        rows.sort(key=lambda r: r["sequence"])
    return rows


def catalog(report, recording="all"):
    result = {}
    for row in observations(report, recording):
        if all(isinstance(row.get(k), str) for k in ("address", "pid", "unit")):
            key = (row["address"], row["pid"], row["unit"])
            result[key] = clean(row.get("name", row["pid"]))
    return result


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        date = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if date.tzinfo is None:
            return None
        result = date.timestamp()
        return result if number(result) else None
    except (ValueError, OverflowError, OSError):
        return None


def build_series(report, key, recording="all", gap_seconds=15.0):
    if gap_seconds is not None and (not number(gap_seconds) or gap_seconds <= 0):
        raise ValueError("Gap threshold must be a positive number or None.")
    rows = [r for r in observations(report, recording)
            if (r.get("address"), r.get("pid"), r.get("unit")) == key]
    warnings = []
    elapsed = [r.get("elapsed_s") for r in rows]
    if rows and all(number(t) and t >= 0 for t in elapsed) and all(b >= a for a, b in zip(elapsed, elapsed[1:])):
        times = [t - elapsed[0] for t in elapsed]
        axis = "Elapsed seconds from first retained observation (monotonic)"
        timed = True
    else:
        wall = [timestamp(r.get("time_utc")) for r in rows]
        if rows and all(t is not None for t in wall) and all(b >= a for a, b in zip(wall, wall[1:])):
            times = [t - wall[0] for t in wall]
            axis = "Seconds from first retained observation (laptop timestamps)"
            warnings.append("Older/incomplete timing data: elapsed time uses the recorded laptop clock.")
            timed = True
        else:
            times = list(range(len(rows)))
            axis = "Observation index (time unavailable or clock moved backward)"
            warnings.append("No reliable time axis; points use recording order, not inferred elapsed seconds.")
            timed = False
    points, segments, segment = [], [], []
    previous = None
    for row, x in zip(rows, times):
        point = {"x": x, "value": row.get("value"), "time_utc": clean(row.get("time_utc", "unknown")),
                 "recording_id": row.get("recording_id"), "sequence": row.get("sequence"),
                 "raw_data_hex": row.get("raw_data_hex"), "interpretation": clean(row.get("interpretation", ""))}
        points.append(point)
        gap = previous is not None and (row.get("recording_id") != previous["recording_id"] or
              (timed and gap_seconds is not None and x - previous["x"] > gap_seconds))
        if gap or not number(point["value"]):
            if segment:
                segments.append(segment)
                segment = []
        if number(point["value"]):
            segment.append(point)
        previous = point
    if segment:
        segments.append(segment)
    values = [p["value"] for p in points if number(p["value"])]
    if "sample_gaps" not in report:
        warnings.append("This older report has no explicit missing-sample history; long gaps are inferred only.")
    dropped = report.get("dropped_older_samples", 0)
    gaps_dropped = report.get("dropped_older_gaps", 0)
    if dropped or gaps_dropped:
        warnings.append("Earlier samples/gaps were dropped by retention limits; this graph is incomplete.")
    return {"points": points, "segments": segments, "axis": axis, "warnings": warnings,
            "count": len(values), "gaps": len(points) - len(values),
            "minimum": min(values) if values else None, "maximum": max(values) if values else None}
