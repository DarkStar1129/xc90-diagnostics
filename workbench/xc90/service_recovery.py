"""Offline service recovery evidence review. No transport, no unlocking.
Explicitly selected audit files only; reports omit raw samples, VINs and paths.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
try:
    from . import ecm_acceptance, service_validation
except ImportError:
    import ecm_acceptance, service_validation

MAX_AUDITS = 128
MAX_AUDIT = 1024 * 1024
TIMING_REFERENCE = {'date': '2026-12-01', 'observations': 1,
                    'elapsed_s': 0.047, 'pending_count': 1,
                    'provisional_deadline_s': 5, 'provisional_pending_limit': 8,
                    'note': 'Previously reported passive VIDA observation; not a validated upper bound. Deadline-edge replies remain uncertain.'}


def classify(raw):
    """Private result with vehicle hash for migration; do not export that field."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_AUDIT:
        raise ValueError('Invalid audit size')
    events = [json.loads(line, object_pairs_hook=ecm_acceptance._unique_pairs,
                         parse_constant=ecm_acceptance._no_constant)
              for line in raw.splitlines() if line.strip()]
    if not events or len(events) > 5:
        raise ValueError('Invalid audit event count')
    fmt = events[0]['format']
    vin = events[0]['data']['before']['vin_sha256']
    if not isinstance(vin, str) or not re.fullmatch('[0-9a-f]{64}', vin):
        raise ValueError('Invalid vehicle fingerprint')
    phases = [e['event'] for e in events]
    final = events[-1]['data'] if phases[-1] == 'finished' else {}
    if fmt == ecm_acceptance.FORMAT:
        r = ecm_acceptance.review_bytes(raw)
        kind = 'ecm'
        # Require finalization, not merely an earlier recorded ack/post-read.
        verified = phases[-1] == 'finished' and r['positive_ecm_reply'] and r['adapter_accepted'] and final.get('verification') == 'complete in supported masks' and final.get('after') is not None and final.get('status') in ('acknowledged; no faults observed in supported masks','acknowledged; faults remain or returned')
        not_sent = phases[-1] == 'finished' and r['recorded_state'] == 'reported not sent'
    elif fmt == service_validation.FORMAT:
        r = service_validation.review_audit_bytes(raw)
        kind = 'generic'
        verified = phases[-1] == 'finished' and r['positive_ecm_reply'] and final.get('after') is not None and final.get('status') in ('ECM acknowledged; stored/pending now empty','ECM acknowledged; faults remain or returned')
        not_sent = phases[-1] == 'cancelled' or (phases[-1] == 'finished' and final.get('not_sent') is True and final.get('status') == 'Not sent: stopped before transmission')
    else:
        raise ValueError('Unsupported audit format')
    return {'vehicle_hash': vin, 'audit_sha256': hashlib.sha256(raw).hexdigest(),
            'operation': kind, 'events': phases,
            'prepared_audit_sha256': hashlib.sha256(raw.splitlines(keepends=True)[0]).hexdigest(),
            'state': 'verified' if verified else 'not sent' if not_sent else 'unresolved'}


def read_audit(path):
    return classify(ecm_acceptance.read_bounded(path, MAX_AUDIT))


def review(paths, post_read=None):
    if not 1 <= len(paths) <= MAX_AUDITS:
        raise ValueError('Select 1–128 explicit audit files')
    rows = []
    seen = set()
    for path in paths:
        try:
            row = read_audit(path)
            row.pop('vehicle_hash')
            if row['audit_sha256'] in seen:
                raise ValueError('Duplicate audit')
            seen.add(row['audit_sha256'])
            rows.append(row)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            rows.append({'state': 'invalid or duplicate; review required'})
    report = {'format': 'xc90-service-recovery-review-1', 'audits': rows,
            'unresolved_count': sum(r['state'] not in ('verified','not sent') for r in rows),
            'timing_reference': dict(TIMING_REFERENCE), 'live_authorized': False,
            'note': 'Selected files only; no claim of complete history. Structural consistency is not authenticity. No registry change or unlock. Independent readout and separately reviewed resolution required.'}
    if post_read is not None:
        if len(rows)!=1 or rows[0]['state']!='unresolved':
            raise ValueError('Associate an independent post-read with exactly one valid unresolved audit')
        evidence=ecm_acceptance.read_bounded(post_read,ecm_acceptance.MAX_EXTERNAL)
        evidence_hash=hashlib.sha256(evidence).hexdigest()
        if evidence_hash==rows[0]['audit_sha256']:
            raise ValueError('Independent evidence must not be the same audit')
        report['resolution_proposal']={'audit_sha256':rows[0]['audit_sha256'], 'post_read_sha256':evidence_hash,'post_read_size':len(evidence), 'association':'operator-selected; content, identity, timing and completeness unverified', 'resolution_approved':False, 'unlock_available':False}
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('audits', nargs='+')
    p.add_argument('--post-read', help='Optional independent evidence file; fingerprint only')
    p.add_argument('--output', required=True)
    a = p.parse_args()
    try:
        report = review(a.audits,a.post_read)
        with Path(a.output).open('x', encoding='utf-8') as f:
            json.dump(report, f, indent=2, allow_nan=False)
        print('Recovery report written; no operation authorized')
    except (OSError, ValueError):
        p.exit(2, 'Recovery review refused; check selection and output.\n')


if __name__ == '__main__':
    main()
