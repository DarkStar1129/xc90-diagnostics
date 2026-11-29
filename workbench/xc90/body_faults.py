"""Offline AE1B interpretation limited to shapes captured on this XC90.

No transport imports or commands. Unknown framing never becomes an empty list.
Status/counter bytes are retained without assigning active/history meanings.
"""
from .body import MODULES

SOURCES = {'40':'00800003', '29':'00801001', '47':'00802001',
           '46':'00800401', '6D':'00804001'}
DESCRIPTIONS = {
    ('29','00A1'): 'Blower fan signal high or missing (prior VIDA description)',
    ('47','0004'): 'Siren communication fault (prior VIDA description)',
    ('6D','0002'): 'Left-front loudspeaker signal missing (prior VIDA description)',
}

def decode(row):
    result = dict(state='unknown', codes=None, raw_payload=None,
                  reason='No complete validated fault reply.', intermediate_replies=[])
    target = row.get('target')
    if row.get('request') != 'AE1B' or target not in SOURCES:
        result['reason']='Unsupported request or target.'
        return result
    if row.get('status') not in ('capture complete; fault status unknown',):
        result['reason']='Capture did not complete normally.'
        return result
    frames=[]
    try:
        for frame in row.get('frames',[]):
            raw=bytes.fromhex(frame['data'])
            if (frame.get('protocol') != 0x8004 or frame.get('rx_status') != 0x100 or
                frame.get('data_size') != 12 or frame.get('extra_data_index') not in (0,12) or len(raw)!=12):
                raise ValueError('Unexpected frame metadata; evidence not decoded.')
            if raw[:4].hex().upper()!=SOURCES[target]:
                raise ValueError('Unexpected response source; evidence not decoded.')
            payload=raw[4:]
            # Only the exact pre-reply sequence observed from AUD is accepted.
            if target=='6D' and payload==bytes.fromhex('CC6D7EAE23000000') and not frames:
                result['intermediate_replies'].append('7EAE23')
                continue
            frames.append(payload)
        addr=int(target,16)
        if frames==[bytes([0xCB,addr,0xEE,0x1B,0,0,0,0])]:
            result.update(state='empty reply', codes=[], raw_payload='EE1B',
                          reason='No fault records returned by this AE1B read; not an all-system health check.')
            return result
        if not (len(frames)==3 and frames[0][:4]==bytes([0x8F,addr,0xEE,0x1B]) and
                frames[1][0]==0x09 and frames[2]==bytes.fromhex('4EFFFFFFFFFFFF00')):
            raise ValueError('Incomplete or unsupported fault framing.')
        payload=frames[0][2:]+frames[1][1:]+frames[2][1:7]
        # Observed one-record layout: service(2), record(8), empty slots(9).
        if len(payload)!=19 or payload[10:]!=b'\xff'*9:
            raise ValueError('Unsupported fault record layout; retained raw.')
        code=payload[2:4].hex().upper()
        if code in ('0000','FFFF'):
            raise ValueError('Unverified fault code sentinel.')
        result.update(state='fault record received', raw_payload=payload.hex().upper(),
                      codes=[dict(code=MODULES[target]+'-'+code,
                          description=DESCRIPTIONS.get((target,code),'Description unavailable'),
                          status='unknown; active/history not decoded',
                          raw_record=payload[2:10].hex().upper(),
                          raw_status_counters=payload[4:10].hex().upper())],
                      reason='Observed one-record layout; status and counters remain undecoded.')
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        result['reason']=str(exc)
    return result

def summary(row):
    d=decode(row)
    if d['state']=='unknown':return 'Fault status UNKNOWN: '+d['reason']
    if d['state']=='empty reply':return d['reason']
    return '; '.join(c['code']+' — '+c['description'] for c in d['codes'])+' | Active/history status unknown.'
