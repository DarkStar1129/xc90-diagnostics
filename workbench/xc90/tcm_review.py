"""Offline TCM run review and CSV export. Never opens a vehicle connection."""
import csv
import io
from .review import validate_report, clean, number, save_text
from .graphs import timestamp
from .tcm_parameters import RAW_OPERATIONS, raw_result
from .tcm_recording import captures
from .tcm_temperature import reading, EVIDENCE


COLUMNS = ('source', 'run_id', 'operation_sequence', 'elapsed_s', 'time_utc',
           'did', 'request', 'response', 'raw_data_hex', 'status',
           'temperature_c', 'temperature_f', 'temperature_status', 'capture_note')


def operation_rows(op, report):
    """One row per expected DID; unattempted DIDs remain explicit unknowns."""
    if op.get('target') != '18' or op.get('operation') not in RAW_OPERATIONS:
        return []
    temperature = reading(op, report)
    result = []
    for did in RAW_OPERATIONS[op['operation']]:
        request = '22%04X' % did
        replies = [r for r in op.get('responses', []) if isinstance(r.get('request'), str)
                   and ''.join(r['request'].split()).upper() == request]
        response = replies[0] if len(replies) == 1 else {}
        status = response.get('status', 'not attempted / unknown')
        raw = None
        if len(replies) > 1:
            status = 'duplicate replies / unknown'
        elif status == 'raw reply captured':
            try:
                if op.get('source') != report.get('source') or report.get('source') not in ('hardware', 'simulation'):
                    raise ValueError('source mismatch')
                if response.get('response_id', '18DAF118') != '18DAF118':
                    raise ValueError('unexpected responder')
                raw = raw_result(0x18, bytes.fromhex(request), bytes.fromhex(response.get('response', '')))['raw_data_hex']
            except (ValueError, TypeError):
                status = 'invalid reply or source / unknown'
        result.append(dict(source=op.get('source', 'unknown'), run_id=op.get('tcm_recording_id'),
            operation_sequence=op.get('operation_sequence'), elapsed_s=op.get('recording_elapsed_s'),
            time_utc=response.get('time_utc', op.get('time_utc')), did='%04X' % did,
            request=request, response=response.get('response'), raw_data_hex=raw, status=status,
            temperature_c=temperature['celsius'] if did == 0xD904 else None,
            temperature_f=temperature['fahrenheit'] if did == 0xD904 else None,
            temperature_status=temperature['status'] if did == 0xD904 else '',
            capture_note=op.get('capture_note', '')))
    return result


def csv_text(report):
    validate_report(report)
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=COLUMNS)
    writer.writeheader()
    for op in captures(report):
        for row in operation_rows(op, report):
            # Protect user-entered notes and imported text when opened in a spreadsheet.
            for key, value in row.items():
                if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n'))):
                    row[key] = "'" + value
            writer.writerow(row)
    return '\ufeff' + stream.getvalue()


def export_csv(report, path, protected_paths=()):
    save_text(path, csv_text(report), protected_paths)


def engine_after(report, run, next_run=None):
    """Older logs lack cross-stream monotonic ordering: qualify wall-clock evidence."""
    start, end = timestamp(run.get('started_utc')), timestamp(run.get('finished_utc'))
    actual = run.get('actual_duration_s')
    if start is None or end is None or end < start:
        return 'Unknown: run timestamps unavailable or reversed.'
    if number(actual) and abs(end - start - actual) > 2:
        return 'Unknown: laptop time disagrees with recording duration.'
    ordered = [timestamp(r.get('time_utc')) for r in report.get('trace', [])]
    ordered = [t for t in ordered if t is not None]
    if any(b < a for a, b in zip(ordered, ordered[1:])):
        return 'Unknown: laptop clock moved backward in retained trace.'
    boundary = timestamp(next_run.get('started_utc')) if next_run else None
    if next_run is not None and (boundary is None or boundary < end):
        return 'Unknown: next run timing is unavailable or overlaps.'
    found = {}
    for row in report.get('samples', []):
        t = timestamp(row.get('time_utc'))
        if (t is not None and t > end and (boundary is None or t < boundary)
                and row.get('source') == report.get('source')
                and row.get('source') in ('hardware', 'simulation') and number(row.get('value'))):
            found.setdefault(clean(row.get('address', 'unknown')), set()).add(row.get('pid'))
    if any({'0C', '42'} <= pids for pids in found.values()):
        return 'RPM and ECU-voltage replies recorded afterward (laptop timestamps; not a continuous link test).'
    if any({'0C', '42'} & pids for pids in found.values()):
        return 'Partial: only RPM or ECU voltage recorded afterward (laptop timestamps).'
    return 'Not demonstrated: no retained RPM/ECU-voltage samples after this run. This is not a communication failure.'


def summarize_run(report, run, next_run=None):
    rows = [row for op in run.get('captures', []) for row in operation_rows(op, report)]
    valid = sum(row['raw_data_hex'] is not None for row in rows)
    requested, actual = run.get('requested_duration_s'), run.get('actual_duration_s')
    outcome = clean(run.get('status', 'unknown'))
    if outcome == 'duration reached':
        consistent = (number(requested) and requested > 0 and number(actual) and actual >= requested
                      and run.get('source') == report.get('source')
                      and report.get('source') in ('hardware', 'simulation'))
        timer = 'Automatic finish recorded; duration consistent.' if consistent else 'Automatic finish reported, but duration/source metadata is inconsistent or missing.'
    elif outcome == 'stopped by user':
        timer = 'Manually stopped; automatic finish not tested by this run.'
    else:
        timer = 'Automatic finish not established: ' + outcome
    times = [op.get('recording_elapsed_s') for op in run.get('captures', [])]
    intervals = [b-a for a,b in zip(times,times[1:])] if (times and all(number(t) and t >= 0 for t in times)
                 and all(b >= a for a,b in zip(times,times[1:]))) else []
    values = [r['temperature_c'] for r in rows if number(r['temperature_c'])]
    return dict(timer=timer, expected=len(rows), valid=valid, unknown=len(rows)-valid,
                mean_interval=sum(intervals)/len(intervals) if intervals else None,
                minimum=min(values) if values else None, maximum=max(values) if values else None,
                temperature_count=len(values), engine_after=engine_after(report,run,next_run))


def render(report):
    validate_report(report)
    source = report.get('source', 'unknown')
    lines = ['TCM RECORDING REVIEW - OFFLINE',
             'SIMULATED / FICTIONAL - not a car test' if source == 'simulation' else 'Source: '+clean(source)+'; historical evidence only.',
             'Recorded Workbench version: '+clean(report.get('version', 'unknown')), EVIDENCE,
             'Counts below are recomputed from retained replies, not copied from run counters.',
             'CSV export includes retained snapshots and runs; this review summarizes timed runs.']
    runs = report.get('tcm_recordings', [])
    if not runs:
        lines.append('No timed TCM recordings in this report. Single-shot captures may still be exported.')
    for i, run in enumerate(runs):
        s = summarize_run(report, run, runs[i+1] if i+1 < len(runs) else None)
        lines += ['', 'RUN %s | %s | %s' % (clean(run.get('id', '?')), clean(run.get('operation')), clean(run.get('source'))),
                  s['timer'], 'Requested %s s; actual %s s.' % (clean(run.get('requested_duration_s')), clean(run.get('actual_duration_s'))),
                  'Retained expected readings: %d; valid raw: %d; missing/invalid/unattempted: %d.' % (s['expected'],s['valid'],s['unknown']),
                  'Mean interval between scan starts: %s.' % ('%.3f s' % s['mean_interval'] if s['mean_interval'] is not None else 'unavailable'),
                  'Temperature: %s.' % ('%d decoded samples, %g to %g C / %.1f to %.1f F' %
                   (s['temperature_count'],s['minimum'],s['maximum'],s['minimum']*1.8+32,s['maximum']*1.8+32)
                   if s['temperature_count'] else 'unknown; see TCM identity and raw response status'),
                  'Engine check: '+s['engine_after'], 'User note: '+clean(run.get('capture_note',''))]
    lines += ['', 'Older runs dropped: '+clean(report.get('dropped_older_tcm_recordings',0)),
              'Snapshot retention is limited to recent operations; CSV is not a replacement for the full JSON.']
    return '\n'.join(lines)+'\n'
