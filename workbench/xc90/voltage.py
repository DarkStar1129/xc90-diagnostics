"""Display-only voltage state. No battery-health inference or driver calls."""
import math


class VoltageState:
    def __init__(self):
        self.rows = {}

    def update(self, key, value, source, now, label):
        valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 < value <= 60
        self.rows[key] = dict(value=value if valid else None, source=source, when=now, label=label)

    def low_supply(self,key,now,connected):
        row=self.rows.get(key)
        return bool(row and row['value'] is not None and row['source']=='hardware' and connected and max(0,now-row['when'])<=5 and row['value']<12.0)

    def display(self, key, now, connected):
        row = self.rows.get(key)
        label = row["label"] if row else ("Adapter supply" if key == "adapter" else "ECU PID 42")
        if row is None:
            return "-- V", label + " | not sampled", "#64748b"
        prefix = "SIMULATED | " if row["source"] == "simulation" else ""
        if row["source"] not in ("hardware", "simulation"):
            prefix = "SOURCE UNKNOWN | "
        if row["value"] is None:
            return "-- V", prefix + label + " | unavailable", "#64748b"
        age = max(0, now-row["when"])
        state = "disconnected" if not connected else ("stale" if age > 5 else "recent")
        color = "#176b87" if state == "recent" else "#8a5b20"
        warning = ""
        if self.low_supply(key,now,connected):
            warning = " | LOW: check supply; avoid programming"
            color = "#a14b00"
        return "%.2f V" % row["value"], prefix + label + " | %s, %.1fs" % (state, age) + warning, color

    def presentation(self,key,now,connected):
        from .design_tokens import provenance,present
        row=self.rows.get(key)
        if row is None:return present(None,'V',provenance('unknown',availability='not_interrogated',reason='Not sampled'))
        origin={'hardware':'live','simulation':'synthetic'}.get(row['source'],'unknown')
        age=max(0,now-row['when'])
        freshness=('stale' if not connected or age>5 else 'fresh') if origin=='live' else 'not_applicable'
        number,info,_=self.display(key,now,connected)
        # Preserve original low-voltage advisory and disconnected/age information.
        p=provenance(origin,freshness,availability='missing' if row['value'] is None else 'value',reason=info)
        return present(row['value'],'V',p,numeric_format='%.2f')
