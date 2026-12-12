"""Pure overview presentation; no driver or widget calls."""
from .view_models import ModeStatus, SessionSummary, VoltageView

class OverviewController:
    @staticmethod
    def mode(index):
        if index==0:return ModeStatus('simulator','SIMULATOR SELECTED — fictional data; no vehicle connection','simulator')
        return ModeStatus('hardware','HARDWARE SELECTED — reads plus separately confirmed experimental emissions clear','hardware')

    @staticmethod
    def should_sample_voltage(connected,busy,closing,pending,now,next_at):
        return connected and not busy and not closing and not pending and now>=next_at

    @staticmethod
    def voltage(state,key,now,connected):
        row=state.rows.get(key)
        age=max(0,now-row['when']) if row is not None else None
        low=bool(row and row['value'] is not None and row['source']=='hardware' and connected and age<=5 and row['value']<12)
        return VoltageView(key, state.presentation(key,now,connected), low, age)

    @staticmethod
    def session_summary(count,saved,tcm_count,saved_tcm):
        pending = max(0, count - saved)
        if not count:
            text = "No timed/live recordings yet. Snapshots use Read all snapshot; recordings use Start recording."
        elif pending:
            text = "%d recording(s) not yet exported to JSON. Export JSON before closing or reconnecting; CSV omits notes." % pending
        else:
            text = "JSON export completed through recording #%d (retention limits apply). Later snapshots/checks need a new export." % count
        if tcm_count:
            tcm_pending = max(0, tcm_count - saved_tcm)
            text += (" | TCM: %d run(s) not yet exported to JSON." % tcm_pending if tcm_pending else
                     " | TCM runs exported through #%d." % tcm_count)
        return SessionSummary(count,pending,tcm_count,max(0,tcm_count-saved_tcm),text)

