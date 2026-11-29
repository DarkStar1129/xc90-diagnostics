"""Offline D904 interpretation for the observed XC90 TCM software only.

No transport calls. Positive scaling is corroborated at 26, 41 and 63 C.
The display bounds below are an interpretation guard, not an operating limit.
"""
from .tcm_parameters import RAW_OPERATIONS, raw_result
from .tcm_recording import captures
from .compare import identity_fields
from .review import clean, validate_report


EVIDENCE = ('D904: direct positive Celsius supported at 26, 41 and 63 C. '
            'Other values in 0..200 C are provisional; negative/special encodings are unknown. '
            'This is not a fluid-level or overheating judgment.')
IDENTITY = {'F110': '30774456AB', 'F188': '31216194AB'}


def profile_status(report):
    if report.get('source') == 'simulation':
        return None  # Every display/graph keeps the simulation source label.
    if report.get('source') != 'hardware':
        return 'Unknown data source'
    retained = report.get('tcm_identity')
    if isinstance(retained, dict):
        if retained.get('source') != 'hardware' or retained.get('target') != '18' or retained.get('operation') != 'Identification':
            return 'TCM identity source or target mismatch'
        if retained.get('status') != 'read complete':
            return 'Latest TCM identity attempt incomplete; read Identification again'
        fields = identity_fields(retained)
        for did, expected in IDENTITY.items():
            value = fields.get(did)
            if not isinstance(value, str):
                return 'Latest TCM identity missing required fields'
            if ''.join(value.split()).upper() != expected:
                return 'TCM identity differs from the verified software'
        return None
    identities = []
    ops = list(report.get('volvo_diagnostics', []))
    for check in report.get('diagnostic_checks', []):
        steps = check.get('steps', [])
        if not isinstance(steps, list):
            continue
        ops.extend(s['result'] for s in steps
                   if isinstance(s, dict) and isinstance(s.get('result'), dict))
    for op in ops:
        if op.get('target') == '18' and op.get('operation') == 'Identification':
            if op.get('source') != 'hardware':
                return 'TCM identity source mismatch'
            identities.append(identity_fields(op))
    for scan in report.get('module_scans', []):
        for module in scan.get('modules', []):
            if module.get('target') == '18':
                if module.get('source') != 'hardware':
                    return 'TCM identity source mismatch'
                identities.append(module.get('fields', {}))
    seen = set()
    for fields in identities:
        for did, expected in IDENTITY.items():
            value = fields.get(did)
            if value is None:
                continue
            if not isinstance(value, str) or ''.join(value.split()).upper() != expected:
                return 'TCM identity differs from the verified software'
            seen.add(did)
    if seen != set(IDENTITY):
        return 'Read TCM Identification or run the read-only check first'
    return None


def decode(response):
    """Validate the wire reply, preserve raw bytes, never guess signed encoding."""
    raw = raw_result(0x18, bytes.fromhex('22 D9 04'), bytes.fromhex(response))
    value = int.from_bytes(bytes.fromhex(raw['raw_data_hex']), 'big')
    result = dict(raw, celsius=None, fahrenheit=None, status='Unknown encoding; raw bytes retained')
    result['interpretation'] = EVIDENCE
    if 0 <= value <= 200:
        result.update(celsius=value, fahrenheit=round(value * 1.8 + 32, 1),
                      status=('VIDA-matched value' if value in (26, 41, 63)
                              else 'Provisional positive-range value'))
    return result


def reading(operation, report):
    result = {'celsius': None, 'fahrenheit': None, 'raw_data_hex': None,
              'status': 'D904 not returned in latest capture',
              'time_utc': operation.get('time_utc', 'unknown'),
              'source': operation.get('source', 'unknown')}
    if operation.get('target') != '18' or operation.get('operation') not in RAW_OPERATIONS:
        return result
    rows = [r for r in operation.get('responses', [])
            if isinstance(r.get('request'), str) and ''.join(r['request'].split()).upper() == '22D904']
    if len(rows) != 1:
        return result
    row = rows[0]
    result['time_utc'] = row.get('time_utc', result['time_utc'])
    if row.get('status') != 'raw reply captured':
        result['status'] = clean(row.get('status', 'Unknown reply'))
        return result
    if row.get('response_id', '18DAF118') != '18DAF118':
        result['status'] = 'Unexpected responder'; return result
    try:
        result.update(decode(row.get('response', '')))
    except (ValueError, TypeError):
        result['status'] = 'Invalid D904 response'; return result
    reason = profile_status(report)
    if operation.get('source') != report.get('source'):
        reason = 'Capture source mismatch'
    if reason:
        result.update(celsius=None, fahrenheit=None, status=reason)
    return result


def latest(report):
    ops = captures(report)
    if not ops:
        return {'celsius': None, 'fahrenheit': None, 'raw_data_hex': None,
                'status': 'No TCM temperature capture yet', 'source': report.get('source'),
                'time_utc': 'not read'}
    return reading(ops[-1], report)


def graph_report(report):
    """Project raw history for the existing graph engine, without editing imports."""
    validate_report(report)
    projected = dict(report, samples=[], sample_gaps=[], recordings=[],
                     dropped_older_samples=0, dropped_older_gaps=0)
    for run in report.get('tcm_recordings', []):
        projected['recordings'].append(dict(run, conditions={'label': 'TCM oil temperature',
            'notes': clean(run.get('capture_note', ''))}))
    for sequence, op in enumerate(captures(report), 1):
        item = reading(op, report)
        for field, unit in (('celsius', '°C'), ('fahrenheit', '°F')):
            projected['samples'].append({'address': 'TCM 18', 'pid': 'D904', 'unit': unit,
                'name': 'Transmission oil temperature', 'value': item[field],
                'time_utc': item['time_utc'], 'source': item['source'],
                'recording_id': op.get('tcm_recording_id'), 'sequence': sequence,
                'elapsed_s': op.get('recording_elapsed_s'), 'interpretation': item['status'],
                'raw_data_hex': item.get('raw_data_hex')})
    return projected
