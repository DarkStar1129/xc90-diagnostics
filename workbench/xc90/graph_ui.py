"""Separate offline graph window. Saved data never replaces live session data."""
import bisect
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .graphs import catalog, build_series
from .review import load_report, clean, number


class SavedGraphs:
    def __init__(self, parent, tcm=False):
        self.tcm = tcm
        self.temperature_notice = ""
        self.root = tk.Toplevel(parent)
        self.root.title("XC90 Workbench - saved %s graphs" % ("TCM temperature" if tcm else "engine recording"))
        self.root.geometry("900x620")
        self.root.minsize(700, 480)
        self.report = None
        self.keys = []
        self.series = None
        self.recording_ids = ["all"]
        self.origin = tk.StringVar(value="Open a saved Workbench JSON. No vehicle connection is used.")
        self.conditions = tk.StringVar(value="Conditions: not loaded")
        self.details = tk.StringVar(value="")
        self.hover = tk.StringVar(value="Move the pointer over the graph to inspect a sample.")
        self.gap = tk.StringVar(value="15")
        body = ttk.Frame(self.root, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Button(body, text="Open saved JSON", command=self.open).pack(anchor="w")
        ttk.Label(body, textvariable=self.origin, wraplength=820).pack(anchor="w", pady=6)
        row = ttk.Frame(body); row.pack(fill="x")
        ttk.Label(row, text="Recording").pack(side="left")
        self.recording = ttk.Combobox(row, state="readonly", width=48)
        self.recording.pack(side="left", padx=6)
        self.recording.bind("<<ComboboxSelected>>", self.select_recording)
        ttk.Label(row, text="Break gaps > seconds").pack(side="left")
        self.gap_choice = ttk.Combobox(row, state="readonly", textvariable=self.gap, values=("2", "5", "15", "30", "60", "Never"), width=6)
        self.gap_choice.pack(side="left", padx=6)
        self.gap_choice.bind("<<ComboboxSelected>>", self.select_signal)
        self.signal = ttk.Combobox(body, state="readonly")
        self.signal.pack(fill="x", pady=8)
        self.signal.bind("<<ComboboxSelected>>", self.select_signal)
        ttk.Label(body, textvariable=self.conditions, wraplength=820).pack(anchor="w")
        self.canvas = tk.Canvas(body, bg="#f2f6fa", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=8)
        self.canvas.bind("<Configure>", lambda event: self.draw())
        self.canvas.bind("<Motion>", self.inspect_point)
        ttk.Label(body, textvariable=self.hover, wraplength=820).pack(anchor="w")
        ttk.Label(body, textvariable=self.details, wraplength=820).pack(anchor="w", pady=6)

    def open(self):
        path = filedialog.askopenfilename(parent=self.root, title="Open recording for graphs", filetypes=[("Workbench JSON", "*.json")])
        if not path:
            return
        try:
            report = load_report(path)
            if self.tcm:
                from .tcm_temperature import graph_report, profile_status, EVIDENCE
                self.temperature_notice = (profile_status(report) or EVIDENCE) + " Raw history retained; absent older snapshots may reflect the 30-operation limit."
                if report.get("dropped_older_tcm_recordings"):
                    self.temperature_notice += " Older TCM runs were dropped."
                report = graph_report(report)
            catalog(report)
        except (OSError, ValueError, RecursionError) as exc:
            messagebox.showerror("Cannot graph recording", str(exc), parent=self.root)
            return
        self.report = report
        label = "SIMULATED / FICTIONAL" if report.get("source") == "simulation" else ("HARDWARE RECORDING" if report.get("source") == "hardware" else "SOURCE UNKNOWN")
        self.origin.set(label + " - historical data - " + path + ("\n" + self.temperature_notice if self.tcm else ""))
        labels = ["All retained observations", "Snapshots / unassigned observations"]
        self.recording_ids = ["all", None]
        for record in report.get("recordings", []):
            ident = record.get("id")
            if type(ident) is not int or ident in self.recording_ids:
                continue
            self.recording_ids.append(ident)
            labels.append("#%s %s | %s" % (ident, clean(record.get("conditions", {}).get("label", "")), clean(record.get("status", "unknown"))))
        self.recording.configure(values=labels)
        self.recording.current(len(labels)-1 if self.tcm and len(labels)>2 else 0)
        self.select_recording()

    def select_recording(self, event=None):
        if self.report is None:
            return
        rid = self.recording_ids[self.recording.current()]
        available = catalog(self.report, rid)
        self.keys = sorted(available)
        self.signal.configure(values=["%s | %s %s | %s [%s]" % (k[0], "DID" if self.tcm else "PID", k[1], available[k], k[2]) for k in self.keys])
        self.conditions.set("Conditions are user-entered at recording start; select a run to view them.")
        for record in self.report.get("recordings", []):
            if record.get("id") == rid:
                notes = record.get("conditions", {})
                self.conditions.set("User notes: ignition %s; engine %s | %s | actual %s s; requested %s s" %
                    (clean(notes.get("ignition", "Unknown")), clean(notes.get("engine", "Unknown")),
                     clean(notes.get("notes", "")), record.get("actual_duration_s", "unknown"),
                     record.get("requested_duration_s", "until stopped")))
        if self.keys:
            self.signal.current(0)
        else:
            self.signal.set("")
        self.select_signal()

    def select_signal(self, event=None):
        self.hover.set("Move the pointer over the graph to inspect a sample.")
        index = self.signal.current()
        if self.report is None or index < 0 or index >= len(self.keys):
            self.series = None
        else:
            self.series = build_series(self.report, self.keys[index], self.recording_ids[self.recording.current()],
                                       None if self.gap.get() == "Never" else float(self.gap.get()))
        self.draw()

    def draw(self):
        c = self.canvas; c.delete("all")
        self.plot = None
        if not self.series or not self.series["count"]:
            c.create_text(20, 30, anchor="w", text="No numeric samples for this selection.", fill="#53667a")
            self.details.set("No data plotted.")
            return
        w, h = c.winfo_width(), c.winfo_height()
        if w < 200 or h < 100:
            return
        series = self.series
        low, high = series["minimum"], series["maximum"]
        if high == low:
            low, high = low - 1, high + 1
        left, right, top, bottom = 80, w - 20, 20, h - 50
        end = max((p["x"] for p in series["points"]), default=1)
        span = max(end, 1)
        self.plot = (left, right, span)
        for y, value in ((top, high), (bottom, low)):
            c.create_line(left, y, right, y, fill="#ccd8e4")
            c.create_text(left - 7, y, anchor="e", text="%.3f" % value, fill="#53667a")
        for segment in series["segments"]:
            xy = []
            for point in segment:
                xy.extend((left + (right - left) * point["x"] / span,
                           bottom - (bottom - top) * (point["value"] - low) / (high - low)))
            if len(xy) >= 4:
                c.create_line(*xy, fill="#196a9d", width=2)
            else:
                x, y = xy
                c.create_oval(x-3, y-3, x+3, y+3, fill="#196a9d", outline="")
        c.create_text(left, h-32, anchor="w", text="0", fill="#53667a")
        c.create_text(right, h-32, anchor="e", text="%.2f" % span, fill="#53667a")
        c.create_text(left, h-12, anchor="w", text=series["axis"], fill="#53667a")
        self.details.set("%d samples; %d missing/invalid; min %.3f; max %.3f. %s" %
                         (series["count"], series["gaps"], series["minimum"], series["maximum"], " ".join(series["warnings"])))

    def inspect_point(self, event):
        if not self.series or not self.plot:
            return
        left, right, span = self.plot
        x = max(0, min(span, (event.x-left) / max(1, right-left) * span))
        points = self.series["points"]
        index = bisect.bisect_left([p["x"] for p in points], x)
        candidates = [i for i in (index-1, index) if 0 <= i < len(points)]
        point = points[min(candidates, key=lambda i: abs(points[i]["x"]-x))]
        value = "%.3f" % point["value"] if number(point["value"]) else "missing / invalid"
        self.hover.set("x %.3f | %s %s | recorded %s | run %s" %
                       (point["x"], value, self.keys[self.signal.current()][2], point["time_utc"], point["recording_id"]))
        if self.tcm:
            self.hover.set(self.hover.get() + " | raw %s | %s" %
                           (point.get("raw_data_hex") or "--", point.get("interpretation", "")))
