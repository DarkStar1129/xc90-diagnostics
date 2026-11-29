"""Deterministic, bounded polling. No wall-clock timing or synthetic samples."""
import time

# Desired intervals, not promises: requests are serialized on the adapter.
FAST = frozenset((0x04, 0x06, 0x08, 0x0B, 0x0C, 0x0D, 0x0E, 0x10,
                  0x11, 0x43, 0x44, 0x45, 0x47, 0x49, 0x4A, 0x4C))
SLOW = frozenset((0x1F, 0x21, 0x2F, 0x30, 0x31, 0x33, 0x46))


def interval(pid):
    return 0.25 if pid in FAST else (5.0 if pid in SLOW else 1.0)


class AdaptivePoller:
    def __init__(self, pids, clock=None):
        self.clock = clock or time.monotonic
        now = self.clock()
        self.states = {pid: {"due": now, "misses": 0, "attempts": 0,
                             "successes": 0, "rtt": None, "timeout": 1.0,
                             "last_success": None} for pid in dict.fromkeys(pids)}
        self.started = now
        self.ended = None

    def next_due(self):
        if not self.states:
            return None, 0.1
        # Oldest deadline first prevents starvation when the link is saturated.
        pid = min(self.states, key=lambda k: (self.states[k]["due"], k))
        wait = self.states[pid]["due"] - self.clock()
        return (None, min(wait, 0.1)) if wait > 0 else (pid, 0.0)

    def timeout(self, pid):
        return self.states[pid]["timeout"]

    def record(self, pid, success, elapsed):
        state, now = self.states[pid], self.clock()
        state["attempts"] += 1
        if success:
            state["successes"] += 1
            state["misses"] = 0
            state["last_success"] = now
            state["rtt"] = elapsed if state["rtt"] is None else 0.75 * state["rtt"] + 0.25 * elapsed
            # Require three complete successes before tightening the deadline.
            if state["successes"] >= 3:
                state["timeout"] = min(1.0, max(0.3, state["rtt"] * 4 + 0.1))
            delay = interval(pid)
        else:
            state["misses"] += 1
            # A late responder gets a full deadline on its recovery attempt.
            state["timeout"] = 1.0
            delay = min(15.0, max(interval(pid), 0.5 * 2 ** min(state["misses"], 5)))
        state["due"] = now + delay

    def finish(self):
        self.ended = self.clock()

    def report(self):
        now = self.clock()
        attempts = sum(s["attempts"] for s in self.states.values())
        return {"mode": "adaptive", "elapsed_s": round((now if self.ended is None else self.ended) - self.started, 3),
                "attempts": attempts,
                "parameters": {"%02X" % pid: {
                    "attempts": s["attempts"], "successes": s["successes"],
                    "consecutive_misses": s["misses"], "timeout_s": round(s["timeout"], 3),
                    "target_interval_s": interval(pid),
                    "last_success_age_s": None if s["last_success"] is None else round(now - s["last_success"], 3),
                    "retry_in_s": round(max(0, s["due"] - now), 3)}
                    for pid, s in self.states.items()}}
