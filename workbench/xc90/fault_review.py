"""Offline fault summary; no transport access, replay or vehicle writes."""
from .review import clean, validate_report
from .fault_catalog import format_codes
from .volvo_uds import FAULT_READS, MODULES, decode_response


def latest_faults(report):
    """Latest retained attempt per fixed target/mask, in export list order.

    Re-decode raw replies rather than trusting cached/imported code labels.
    A failed newest attempt supersedes an older successful attempt.
    """
    validate_report(report)
    latest = {}
    for op in report.get('volvo_diagnostics', []):
        try:
            target = int(op.get('target', ''), 16)
        except (ValueError, TypeError):
            continue
        if not isinstance(op.get('operation'), str):
            continue
        request = FAULT_READS.get((target, op.get('operation')))
        if request is None:
            continue
        row = dict(module=MODULES[target], target='%02X' % target,
                   mask=request[2], time=clean(op.get('time_utc', 'not recorded')),
                   source=clean(op.get('source', 'unknown')), request=request.hex(' ').upper(),
                   response='', decoded=None, detail='No successful matching reply in latest attempt.')
        # Later matching response wins, including a failure. Missing rows stay unknown.
        for reply in op.get('responses', []):
            try:
                match = bytes.fromhex(reply.get('request', '')) == request
            except (TypeError, ValueError):
                match = False
            if not match:
                continue
            row['decoded'] = None
            row['response'] = clean(reply.get('response', ''))
            row['detail'] = clean(reply.get('detail', reply.get('status', 'unknown')))
            if op.get('status') != 'read complete' or reply.get('status') != 'decoded':
                continue
            try:
                decoded = decode_response(target, request, bytes.fromhex(reply.get('response', '')))
                if 'codes' in decoded:
                    row['decoded'] = decoded
            except (ValueError, TypeError):
                row['detail'] = 'Raw reply failed validation; result unknown.'
        latest[(target, request[2])] = row
    return latest


def render(report):
    rows = latest_faults(report)
    lines = ['XC90 Workbench - fault summary (offline)',
             'Report version: ' + clean(report.get('version', 'unknown')),
             'Report source: ' + clean(report.get('source', 'unknown')),
             'Exported: ' + clean(report.get('exported_utc', 'not recorded')),
             '', 'Latest RETAINED attempt per target and status mask; historical results, not live health.',
             'List order determines the latest attempt; laptop wall-clock times may be incorrect.',
             'No codes for one mask does not mean fault-free. Missing/failed reads mean unknown.',
             'Old attempts may have been dropped from the export. No vehicle requests are sent.',
             '', 'VOLVO MODULE FAULT READS']
    for (target, operation), request in FAULT_READS.items():
        row = rows.get((target, request[2]))
        lines.append('\n%s [%02X] / mask %02X' % (MODULES[target], target, request[2]))
        if row is None:
            lines.append('Not captured in retained module fault history; result unknown.')
            continue
        lines.append('Captured: %s | source: %s' % (row['time'], row['source']))
        lines.append('Request: %s | reply: %s' % (row['request'], row['response'] or '(none)'))
        d = row['decoded']
        if d is None:
            lines.append('UNKNOWN: ' + row['detail'])
            continue
        lines.append('ECU status-availability mask: ' + d['status_availability_mask_hex'])
        if not d['codes']:
            lines.append('No codes returned for requested mask %02X.' % request[2])
        lines.extend(format_codes(d['codes']))
    lines.extend(['', 'STANDARD EMISSIONS OBD (separate scope)',
                  'Generic OBD and Volvo module fault reads can legitimately return different results.'])
    if not report.get('codes'):
        lines.append('No retained standard OBD code results; unknown.')
    for key, item in report.get('codes', {}).items():
        lines.append('%s | %s | %s' % (clean(key), clean(item.get('time_utc', 'not recorded')),
                                     clean(item.get('status', 'unknown'))))
        if item.get('status') == 'response received':
            lines.append('Codes: ' + (', '.join(clean(c) for c in item.get('codes', [])) or 'none returned'))
        else:
            lines.append('Result unknown; do not reuse an earlier successful read.')
    lines.extend(['', 'COVERAGE GAPS',
                  'CEM fault reads and CCM/UEM/AUD cabin-module reads are not implemented.',
                  'Target 32 is associated with SAS in the November 27 VIDA live script; legacy operation names retained. Identity-only scans do not read faults.',
                  'No key authentication verdict or programming capability is inferred.',
                  'Preserve the source JSON; this summary does not include all original evidence.'])
    return '\n'.join(lines) + '\n'
