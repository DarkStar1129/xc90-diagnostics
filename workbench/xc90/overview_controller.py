"""Pure overview presentation; no driver or widget calls."""
from .view_models import ModeStatus, SessionSummary, VoltageView, Observation, Provenance

class OverviewController:
    @staticmethod
    def mode(index,connected=False,busy=False,closing=False,source=None,link_text='',connecting=False):
        connection='closing' if closing else 'connected' if connected else 'connecting' if connecting and busy else 'disconnected'
        interface='simulator' if index==0 else 'hardware'
        if source=='simulation' or (source is None and interface=='simulator'):
            text,kind='SIMULATOR SELECTED — fictional data; no vehicle connection','simulator'
        elif source=='hardware' or source is None:
            text,kind='HARDWARE SELECTED — reads plus separately confirmed experimental emissions clear','hardware'
        else:
            text,kind='SESSION SOURCE UNKNOWN — no verified hardware provenance','unknown'
        return ModeStatus(interface,text,kind,connection,source,link_text)

    @staticmethod
    def should_sample_voltage(connected,busy,closing,pending,now,next_at):
        return connected and not busy and not closing and not pending and now>=next_at

    @staticmethod
    def voltage(state,key,now,connected):
        row=state.rows.get(key)
        age=max(0,now-row['when']) if row is not None else None
        display=state.presentation(key,now,connected)
        p=display['provenance']
        observation=Observation(row['value'] if row else None,'V',Provenance(p['origin'],p['freshness'],p['verification'],p['availability'],p['reason']))
        return VoltageView(key,display,state.low_supply(key,now,connected),age,observation)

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

