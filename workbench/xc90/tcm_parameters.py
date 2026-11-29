"""Fixed observed TCM parameter reads; byte layouts only, no engineering units."""
from collections import Counter

# Payload lengths from repeated positive replies in the supplied 2014D capture.
RAW_DIDS = {0xDCE4: 1, 0xDFB5: 1, 0xDFB6: 1, 0xD904: 2, 0xDD02: 1,
            0xD900: 2, 0xE504: 1, 0xDF08: 1, 0xDFB2: 1, 0xD912: 2}
RAW_OPERATIONS = {"TCM parameter snapshot (raw)": tuple(RAW_DIDS),
                  "TCM oil candidate (raw)": (0xD904,)}


def raw_result(target, request, response):
    did = int.from_bytes(request[1:], 'big')
    if target != 0x18 or len(request) != 3 or request[0] != 0x22 or did not in RAW_DIDS:
        raise ValueError('Not an allowlisted TCM parameter read.')
    if response[:3] != b'\x62' + request[1:] or len(response) != 3 + RAW_DIDS[did]:
        raise ValueError('TCM raw reply header or payload length differs from the recorded shape.')
    return {'did': '%04X' % did, 'raw_data_hex': response[3:].hex(' ').upper(),
            'byte_count': RAW_DIDS[did], 'interpretation': 'Unverified units/scaling; raw bytes only'}


def summarize(records):
    """Group fixed TCM requests; preserve failures and source order, never clock-sort."""
    result = []
    for did in RAW_DIDS:
        request = '22%04X' % did
        rows = [r for r in records if r.get('target') == '18' and isinstance(r.get('request'), str) and r['request'].replace(' ', '').upper() == request]
        if not rows:
            continue
        values, negative, missing, malformed = [], 0, 0, 0
        for row in rows:
            response = row.get('response')
            if not response:
                missing += 1
                continue
            try:
                payload = bytes.fromhex(response)
            except (ValueError, TypeError):
                malformed += 1
                continue
            if len(payload) == 3 and payload[:2] == b'\x7f\x22':
                if payload[2] == 0x78: missing += 1
                else: negative += 1
                continue
            try:
                values.append(raw_result(0x18, bytes.fromhex(request), payload)['raw_data_hex'])
            except ValueError:
                malformed += 1
        counts = Counter(values)
        result.append({'did': '%04X' % did, 'attempts': len(rows), 'valid_shape': len(values),
                       'negative': negative, 'missing': missing, 'malformed': malformed,
                       'distinct': len(counts), 'first': values[0] if values else None,
                       'last': values[-1] if values else None,
                       'last_attempt_valid': bool(rows[-1].get('response')) and _valid(rows[-1], request),
                       'common': counts.most_common(8)})
    return result


def _valid(row, request):
    try:
        raw_result(0x18, bytes.fromhex(request), bytes.fromhex(row.get('response', '')))
        return True
    except (ValueError, TypeError):
        return False


def render_rows(rows):
    lines = []
    for row in summarize(rows):
        lines.append('DID {did}: {attempts} attempts | {valid_shape} valid byte shapes | {negative} negative | {missing} no final reply | {malformed} malformed'.format(**row))
        lines.append('  First valid bytes: %s | last valid bytes: %s | distinct payloads: %d' %
                     (row['first'] or '--', row['last'] or '--', row['distinct']))
        if not row['last_attempt_valid']:
            lines.append('  Latest attempt is not valid; last valid bytes are historical.')
        lines.append('  Most frequent (up to 8): ' + ('; '.join('%s x%d' % (v, n) for v, n in row['common']) or 'none'))
    return lines or ['No fixed TCM parameter requests found in this section.']


def load_parameter_summary(paths):
    from pathlib import Path
    from .vida_log import load_log
    from .review import load_report, clean
    if not 1 <= len(paths) <= 8:
        raise ValueError('Choose one to eight VIDA logs or Workbench JSON reports.')
    lines = ['TCM PARAMETER CAPTURE SUMMARY - OFFLINE',
             'Raw bytes only: shape validation does not verify units, scaling or sensor meaning.',
             'Each file/session is kept separate. Times are labels; source order is authoritative.',
             'No automatic vehicle, session or parameter-name matching across files.',
             'D904 matches VIDA screenshots at 26 C (00 1A), 41 C (00 29), and 63 C (00 3F).',
             'Positive scaling is supported at those points. Negative/special encodings remain unverified; use the TCM temperature graph for derived values.']
    for path in paths:
        lines += ['', 'FILE: ' + clean(Path(path).name)]
        if Path(path).suffix.lower() == '.json':
            report = load_report(path)
            lines.append('Workbench %s | source: %s' % (clean(report.get('version', '?')), clean(report.get('source', 'unknown'))))
            if report.get('source') == 'simulation': lines.append('SIMULATED DATA - fictional, not vehicle evidence.')
            operations = [o for o in report.get('volvo_diagnostics', []) if o.get('target') == '18' and o.get('operation') in RAW_OPERATIONS and not o.get('tcm_recording_id')]
            if not operations and not report.get('tcm_recordings'): lines.append('No TCM raw captures in this report.')
            for op in operations:
                lines.append('CAPTURE: %s | %s | %s' % (clean(op.get('time_utc', '?')), clean(op.get('operation')), clean(op.get('status'))))
                lines.append('User note (not measured): ' + clean(op.get('capture_note', '')))
                lines.extend(render_rows([dict(r, target='18') for r in op.get('responses', [])]))
            for run in report.get('tcm_recordings', []):
                lines.append('TCM RECORDING #%s | %s | %s | elapsed %s s' % (clean(run.get('id')), clean(run.get('source')), clean(run.get('status')), clean(run.get('actual_duration_s'))))
                lines.append('User note (not measured): ' + clean(run.get('capture_note', '')))
                lines.append('Sweeps: %d; pause after sweep: %s s' % (len(run.get('captures', [])), clean(run.get('pause_after_sweep_s'))))
                rows = [dict(r, target='18') for op in run.get('captures', []) for r in op.get('responses', [])]
                lines.extend(render_rows(rows))
                if run.get('captures') and run['captures'][-1].get('status') != 'read complete':
                    lines.append('Final sweep incomplete: some DIDs may not have been attempted before stop/deadline/error.')
        else:
            data = load_log(path)
            for index, session in enumerate(data['sessions'], 1):
                lines.append('SESSION %d | %s | %s' % (index, session['start'], session['release']))
                lines.extend(render_rows(session['records']))
                selections = [p for p in session['parameters'] if p['ecu_variant'] == '1323']
                if selections:
                    lines.append('VIDA parameter-selection references for recorded TCM variant 1323 (labels/formulas not supplied):')
                    for p in selections:
                        lines.append('  line {line} | {time} | DID {identifier} | TextId {text_id}'.format(**p))
                lines.append('Parameter-selection references alone are not proof a value was read.')
    return '\n'.join(lines) + '\n'
