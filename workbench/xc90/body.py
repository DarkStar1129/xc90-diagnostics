"""Transport-independent body read framing and offline VIDA evidence.

Live single-CEM capture is implemented separately in body_live.py.
This module itself has no DLL import or vehicle writes.
"""
from collections import Counter

MODULES = {'40':'CEM','29':'CCM','47':'UEM','46':'REM','6D':'AUD'}
READS = {(t,'AE1B'): 'Fault-list evidence' for t in MODULES}
READS.update({('40','A61A0401'):'Ignition position block (raw)', ('40','A66C4101'):'Immobilizer status block (raw)',
              ('46','A6D0D101'):'REM time block (raw)',
              ('46','A66C0A01'):'REM alarm history (raw)'})
REQUEST_ID = 0x000FFFFE


def request_frame(target, request):
    """Encode only the exact requests observed in the supplied VIDA logs."""
    if (target,request) not in READS:
        raise ValueError('Unsupported body read; not in the fixed evidence allowlist.')
    data = bytes.fromhex(request)
    return bytes([0xC9 + len(data), int(target,16)]) + data + bytes(6-len(data))


def positive_prefix(request):
    data = bytes.fromhex(request)
    return (bytes([data[0]+0x40]) + (data[1:3] if data[0]==0xA6 else data[1:])).hex().upper()


def cem_status_frames(frames):
    """Strict reassembly of the captured two-frame 6C41 shape only.

    Input is an isolated exchange, [(CAN ID integer, eight payload bytes), ...].
    Rejects missing, extra, wrong-source or unknown framing rather than guessing.
    """
    if len(frames)!=2:
        raise ValueError('Expected exactly two CEM status frames.')
    (a,first),(b,last)=frames
    if a!=0x00800003 or b!=a or len(first)!=8 or len(last)!=8:
        raise ValueError('CEM source/length mismatch.')
    if first[:5]!=bytes.fromhex('8F40E66C41') or last[0]!=0x49 or any(last[2:]):
        raise ValueError('Unverified CEM sequence or padding.')
    return first[2:] + last[1:2]


def render(data, name='VIDA log'):
    lines=['BODY MODULE COMMUNICATION EVIDENCE - OFFLINE', 'File: '+str(name),
           'This saved-log view is independent of the experimental live CEM check.',
           'This view reads saved logs only. No request is sent; no imported traffic is replayed.',
           'CEM body address 40 is distinct from the existing high-speed identity target 50.',
           'Header matches establish recorded responses, not complete decoding or module health.']
    for i,s in enumerate(data['sessions'],1):
        lines += ['', 'SESSION %d: %s'%(i,s['start'])]
        rows=[r for r in s['records'] if (r['target'],r['request']) in READS]
        if not rows:
            lines.append('No supported body reads in this session; module presence unknown.')
        for key,label in READS.items():
            subset=[r for r in rows if (r['target'],r['request'])==key]
            if not subset:continue
            latest=subset[-1]
            counts=Counter((r['status'],r.get('response','(none)')) for r in subset)
            lines += ['', '%s [%s] %s | request %s'%(MODULES[key[0]],key[0],label,key[1]),
                      'Attempts: %d; latest line %d at %s: %s'%(len(subset),latest['line'],latest['time'],latest['status']),
                      'Latest reply: '+latest.get('response','(none; unknown)')]
            for (status,reply),count in counts.items():
                lines.append('  %dx | %s | %s'%(count,status,reply))
            if key==('40','A66C4101'):
                lines.append('Raw status only: individual flags/key count not decoded. Compare with the screenshot from the same capture.')
            elif key[1]=='AE1B':
                lines.append('Legacy fault payload retained as hex; do not apply the UDS 19/02 decoder or infer fault-free health.')
            else:
                lines.append('Raw REM block; cause labels, timestamps and scales are not decoded here.')
    return '\n'.join(lines)+'\n'


def cem_position_frame(address, data):
    """Observed 1A04 shape only; the one-byte value remains uninterpreted."""
    if address != 0x00800003 or len(data) != 8 or data[:5] != bytes.fromhex('CD40E61A04') or any(data[6:]):
        raise ValueError('Unverified CEM position response framing.')
    return data[2:6]
