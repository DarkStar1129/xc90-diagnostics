"""Read-only presentation of existing temperature and recording data."""
from .view_models import TransmissionMeasurement
from .tcm_temperature import latest
from .tcm_recording import captures
from .transmission_timeline import series_segments

class TransmissionController:
    @staticmethod
    def temperature(report,previous_signature,when,now):
        sample=latest(report);ops=captures(report);signature=ops[-1].get('operation_sequence') if ops else None
        return sample,signature,now if signature!=previous_signature else when
    @staticmethod
    def display(sample,when,connected,now):
        if sample is None:return TransmissionMeasurement('TCM oil temperature: not read','Read temperature checks TCM identity, then reads D904 once.')
        prefix='SIMULATED / FICTIONAL — ' if sample.get('source')=='simulation' else ''
        value=sample.get('celsius');age=None if when is None else now-when
        state='Disconnected / historical' if not connected else ('Stale' if age is not None and age>5 else 'Last sample')
        return TransmissionMeasurement(prefix+('TCM oil: %d °C / %.1f °F'%(value,sample['fahrenheit']) if value is not None else 'TCM oil temperature: unknown'),'%s%s | %s | raw %s | %s'%(state,'' if age is None else ' %.1f s ago'%age,sample['status'],sample.get('raw_data_hex') or '--',sample.get('time_utc','not read')))
    @staticmethod
    def series(run,did):
        segments=tuple(tuple(seg) for seg in series_segments(run,did));gaps=[];previous=None
        for sweep in run['sweeps']:
            if (previous is not None and sweep['sequence']!=previous+1) or next(r for r in sweep['values'] if r['did']==did)['value'] is None:gaps.append(sweep['elapsed_s'])
            previous=sweep['sequence']
        return segments,tuple(gaps)
