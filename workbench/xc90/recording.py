"""Recording settings and deadline handling, independent of driver/UI."""
import math

from .obd import PIDS


IGNITION_STATES = ("Unknown", "Off", "I", "II", "III")
ENGINE_STATES = ("Unknown", "Off", "Idling", "Running")


def settings(duration=None, notes=None):
    if duration is not None:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 1 <= duration <= 3600:
            raise ValueError("Recording duration must be 1 to 3600 seconds, or Until stopped.")
    notes = {} if notes is None else notes
    if not isinstance(notes, dict):
        raise ValueError("Recording notes must be a mapping.")
    result = {"label": notes.get("label", ""), "ignition": notes.get("ignition", "Unknown"),
              "engine": notes.get("engine", "Unknown"), "notes": notes.get("notes", "")}
    if result["ignition"] not in IGNITION_STATES or result["engine"] not in ENGINE_STATES:
        raise ValueError("Choose an ignition and engine state from the available options.")
    for name, limit in (("label", 120), ("notes", 2000)):
        if not isinstance(result[name], str) or len(result[name]) > limit:
            raise ValueError("%s must be text up to %d characters." % (name, limit))
    return duration, dict(result, provenance="User-entered conditions at recording start; not measured by the tool")


def selected_pids(pids, supported):
    chosen = list(pids)
    if any(type(pid) is not int or pid not in PIDS for pid in chosen):
        raise ValueError("Only implemented engine measurement PIDs may be selected.")
    available = set().union(*supported.values()) if supported else set()
    result = list(dict.fromkeys(p for p in chosen if p in available))
    if not result:
        raise ValueError("No selected engine measurements are advertised by the connected ECU.")
    return result


class DeadlineStop:
    def __init__(self, stop, deadline, clock):
        self.stop, self.deadline, self.clock = stop, deadline, clock

    def expired(self):
        return self.deadline is not None and self.clock() >= self.deadline

    def is_set(self):
        return self.stop.is_set() or self.expired()

    def wait(self, seconds):
        if self.is_set():
            return True
        if self.deadline is not None:
            seconds = min(seconds, max(0, self.deadline - self.clock()))
        self.stop.wait(seconds)
        return self.is_set()
