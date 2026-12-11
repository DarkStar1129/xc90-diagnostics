"""Read-only, privacy-minimized summary of a Workbench JSON export.
No adapter access, no changes to operation authorizations. Python stdlib only.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics


def classify_request(row):
    """Distinguish observed completion from J2534 read status alone.

    A matching reply can be negative at the diagnostic protocol layer; this
    classification does not establish a successful diagnostic operation.
    """
    expected = row.get('expected_responders')
    matching = row.get('matching_responders')
    if not isinstance(expected, list) or not isinstance(matching, list) or not all(
        isinstance(x, str) and x for x in expected + matching
    ):
        return 'indeterminate'
    result = row.get('write_result')
    if result is not None and (type(result) is not int or result != 0):
        return 'write_error'
    if result != 0 or type(result) is not int or type(row.get('write_count')) is not int or row.get('write_count') != 1:
        return 'indeterminate'
    expected, matching = set(expected), set(matching)
    if not expected:
        return 'indeterminate'
    if expected <= matching:
        return 'all_responders_observed' if row.get('phase') == 'complete' else 'indeterminate'
    if expected & matching:
        return 'partial_response'
    return 'no_matching_response'


def number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def summarize(export):
    if export.get('application') != 'XC90 Workbench':
        raise ValueError('not a Workbench export')
    diag = export.get('transport_diagnostics', {})
    requests = diag.get('requests', [])
    if not isinstance(requests, list):
        raise ValueError('invalid requests collection')
    counts = Counter(classify_request(row) for row in requests)
    status = Counter()
    for row in requests:
        for key, value in (row.get('read_status_counts') if isinstance(row.get('read_status_counts'), dict) else {}).items():
            if key in ('0x00', '0x09', '0x10') and type(value) is int and value >= 0:
                status[key] += value
            elif type(value) is int and value >= 0:
                status['other'] += value
    duration = [r['elapsed_ms'] for r in requests if number(r.get('elapsed_ms'))]
    voltage = [r['value'] for r in export.get('adapter_voltage_samples', [])
               if r.get('source') == 'hardware' and r.get('unit') == 'V'
               and r.get('status') == 'sampled' and number(r.get('value'))]
    runtime = export.get('runtime', {})
    if not isinstance(runtime, dict): runtime = {}
    version = export.get('version')
    import re
    version = version if isinstance(version, str) and re.fullmatch(r'\d{1,3}\.\d{1,3}\.\d{1,3}', version) else None
    dropped = diag.get('dropped_older_requests')
    return {
        'schema': 'xc90-offline-acceptance-summary-1',
        'scope': 'exported records only; not proof of operation success or full-module coverage',
        'producer_version': version,
        'source': export.get('source') if export.get('source') in ('hardware', 'replay', 'simulation', 'simulated') else 'unknown',
        'process_bits': runtime.get('process_bits') if runtime.get('process_bits') in (32, 64) else None,
        'request_count': len(requests),
        'classification': dict(sorted(counts.items())),
        'read_status_counts': dict(sorted(status.items())),
        'complete_with_timeout_status': sum(classify_request(r) == 'all_responders_observed' and isinstance(r.get('read_status_counts'), dict) and type(r['read_status_counts'].get('0x09')) is int and r['read_status_counts']['0x09'] > 0 for r in requests),
        'dropped_older_requests': dropped if type(dropped) is int and dropped >= 0 else None,
        'complete_record_window': type(dropped) is int and dropped == 0,
        'median_elapsed_ms': round(statistics.median(duration), 3) if duration else None,
        'voltage': {'count': len(voltage), 'minimum_v': min(voltage, default=None),
                    'maximum_v': max(voltage, default=None),
                    'below_12v_count': sum(v < 12 for v in voltage),
                    'meaning': 'advisory only; not a write interlock or battery diagnosis'},
        'application_issue_count': len(export.get('issues', [])),
        'write_authorization_assessed': False,
        'hardware_validation_granted': False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('export', type=Path)
    a = p.parse_args()
    try:
        from .review import load_report
        report = summarize(load_report(a.export))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        p.exit(2, f'Invalid or unreadable export ({type(exc).__name__})\n')
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
