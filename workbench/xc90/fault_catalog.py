"""Descriptions paraphrased from user-supplied VIDA 2014D pages, October 29.

For this project's 2007 XC90 B6324S profile, not a universal DTC dictionary.
"""
from collections import OrderedDict

DESCRIPTIONS = {
 'UEM-0004': 'Siren Communication fault. November 27 VIDA report: current-cycle fault; frozen UEM voltage 13.6 V, engine running. Historical evidence, not a diagnosis of the siren hardware.',
 'ECM-P073768': 'Informational event: ECM declined the TCM request for increased RPM before a downshift. VIDA lists low vehicle speed as one possible reason and poor shifting quality as a possible symptom. This code alone does not identify a failed sensor or transmission.',
 'ECM-U012087': 'Missing communication with the alternator control module over LIN. VIDA includes a regulator not designed for LIN, wiring/connectors and regulator faults as possible causes. This does not by itself prove that charging has stopped.'
}


def grouped_codes(codes):
    """Count identical records within ONE reply, not real-world fault events."""
    groups = OrderedDict()
    for code in codes:
        key = tuple(code.get(k) for k in ('code','raw_dtc_hex','status_hex','failure_type_hex'))
        if key not in groups:
            groups[key] = dict(code, record_count=0)
        groups[key]['record_count'] += 1
    return list(groups.values())


def format_codes(codes):
    lines = []
    for code in grouped_codes(codes):
        lines.append('%s | status %s | raw DTC %s | failure type %s | records in this reply: %d' %
                     (code.get('code','unknown'),code.get('status_hex','?'),code.get('raw_dtc_hex','?'),
                      code.get('failure_type_hex','?'),code['record_count']))
        if code.get('code') in DESCRIPTIONS:
            lines.append('  XC90 VIDA reference: ' + DESCRIPTIONS[code['code']])
    if lines:
        lines.append('Record counts are duplicates within this reply, not fault occurrence counters. Raw records remain in JSON.')
    return lines
