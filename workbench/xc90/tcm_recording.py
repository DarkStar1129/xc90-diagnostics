"""Bounded TCM recording settings and offline raw-byte comparisons."""
import math
from .tcm_parameters import RAW_DIDS, RAW_OPERATIONS, raw_result


def settings(operation, duration, pause, note):
    if operation not in RAW_OPERATIONS:
        raise ValueError('Choose one of the two fixed raw TCM operations.')
    for value, lower, upper, name in ((duration, 5, 300, 'Duration'), (pause, 2, 10, 'Pause')):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError('%s is out of range (%d to %d seconds).' % (name, lower, upper))
    if not isinstance(note, str) or len(note) > 240:
        raise ValueError('Capture note must be text, up to 240 characters.')
    return operation, float(duration), float(pause), note


def captures(report):
    """De-duplicate recording sweeps also present in the recent-operation ring."""
    ops = list(report.get('volvo_diagnostics', []))
    for run in report.get('tcm_recordings', []):
        ops.extend(run.get('captures', []))
    result, seen = [], set()
    for op in ops:
        if op.get('target') != '18' or op.get('operation') not in RAW_OPERATIONS:
            continue
        sequence = op.get('operation_sequence')
        if type(sequence) is int and sequence > 0:
            if sequence in seen: continue
            seen.add(sequence)
        result.append(op)
    # New reports use per-session monotonic operation sequence; old reports keep
    # original list order. A wall-clock correction never reorders captures.
    if result and all(type(o.get('operation_sequence')) is int and o['operation_sequence'] > 0 for o in result):
        result.sort(key=lambda o: o['operation_sequence'])
    return result


def latest_raw(report):
    result = {}
    for op in captures(report):
        for did in RAW_OPERATIONS[op['operation']]:
            key = '%04X' % did
            result[key] = {'bytes': None, 'status': 'not read in latest capture',
                           'time': op.get('time_utc', 'unknown'), 'note': op.get('capture_note', '')}
        for r in op.get('responses', []):
            req = r.get('request')
            if not isinstance(req, str): continue
            try:
                request = bytes.fromhex(req)
                did = int.from_bytes(request[1:], 'big')
                if did not in RAW_OPERATIONS[op['operation']]: continue
                current = result['%04X' % did]
                current['bytes'] = None
                current['status'] = r.get('status', 'unknown')
                if r.get('status') != 'raw reply captured': continue
                if op.get('source', report.get('source')) != report.get('source'):
                    current['status'] = 'source mismatch'; continue
                current['bytes'] = raw_result(0x18, request, bytes.fromhex(r.get('response', '')))['raw_data_hex']
            except (ValueError, TypeError):
                continue
    return result


def render_comparison(first, second, name_a='A', name_b='B'):
    from .compare import check_pair, latest_operations, identity_fields
    from .review import clean
    warnings = check_pair(first, second)
    ia = identity_fields(latest_operations(first).get(('TCM','18','Identification')))
    ib = identity_fields(latest_operations(second).get(('TCM','18','Identification')))
    for field in ('F110','F191','F18C','F188'):
        if ia.get(field) and ib.get(field) and ia[field] != ib[field]:
            raise ValueError('TCM identity differs (%s). Do not compare raw sensor layouts across different modules/software.' % field)
    if any(not ia.get(f) or not ib.get(f) for f in ('F110','F191','F18C','F188')):
        warnings.append('TCM identity verification incomplete; confirm both captures use the same module/software.')
    a, b = latest_raw(first), latest_raw(second)
    lines = ['TCM RAW CAPTURE COMPARISON - OFFLINE', 'A: ' + clean(name_a), 'B: ' + clean(name_b),
             'Source: '+clean(first.get('source')), 'SIMULATED DATA - fictional.' if first.get('source') == 'simulation' else 'Historical hardware captures.',
             'Raw bytes only; CHANGED is not a fault or a measured engineering-unit delta.',
             'A/B order is user-selected. Latest means operation order, never greatest timestamp.',
             'A failed/stopped latest capture remains unknown; older successes are not substituted.']
    lines.extend('NOTICE: '+w for w in warnings)
    for did in sorted(set(a)|set(b)):
        x,y=a.get(did,{}),b.get(did,{})
        state = 'UNKNOWN / NOT COMPARABLE' if x.get('bytes') is None or y.get('bytes') is None else ('UNCHANGED' if x['bytes']==y['bytes'] else 'CHANGED')
        lines.append('DID %s | A %s | B %s | %s' % (did,x.get('bytes') or '--',y.get('bytes') or '--',state))
        for label,row in (('A',x),('B',y)):
            lines.append('  %s: %s | %s | user note: %s' % (label,clean(row.get('time','not recorded')),clean(row.get('status','not recorded')),clean(row.get('note',''))))
    if not a and not b: lines.append('No raw TCM captures in either report.')
    return '\n'.join(lines)+'\n'
