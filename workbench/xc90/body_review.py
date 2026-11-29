"""Offline review of retained CEM checks; never imports a transport or driver."""
from .body import cem_status_frames, cem_position_frame
from .body_faults import decode, summary
from .capture_conditions import describe

LABELS = {'A66C4101':'Key-status block', 'A61A0401':'Ignition-position block'}

def verified_raw(row):
    if row.get('status') != 'raw reply received':
        return None
    request = row.get('request')
    if request not in LABELS or row.get('target','40') != '40':
        return None
    frames=[]
    try:
        for f in row.get('frames',[]):
            if f.get('protocol') != 0x8004 or f.get('rx_status') != 0x100:
                continue
            raw=bytes.fromhex(f['data'])
            if len(raw)!=12 or f.get('data_size')!=12 or f.get('extra_data_index') not in (0,12):
                continue
            if raw[:4]==bytes.fromhex('00800003'):
                frames.append((0x00800003,raw[4:]))
        result = (cem_status_frames(frames) if request=='A66C4101' else
                  cem_position_frame(*frames[0]) if len(frames)==1 else None)
        value = result.hex().upper() if result is not None else None
        return value if value and value==row.get('raw_status') else None
    except (TypeError, ValueError, KeyError, IndexError, AttributeError):
        return None

def latest(data, request):
    rows=data.get('body_checks',[])
    if not isinstance(rows,list):raise ValueError('body_checks must be a list.')
    # Retained insertion order wins; incorrect laptop clocks do not reorder checks.
    return next((r for r in reversed(rows) if isinstance(r,dict) and r.get('request')==request),None)

def context(row):
    values = {r.get('pid'): r.get('value') for r in row.get('engine_after', [])
              if isinstance(r, dict) and r.get('value') is not None}
    return 'RPM: %s | ECM voltage: %s V | Note: %s' % (
        values.get('0C', 'unknown'), values.get('42', 'unknown'), row.get('capture_note', '')) + '\n'+describe(row.get('reported_conditions'))

def reference(row):
    if verified_raw(row) == 'E66C413E235308':
        return 'Matches captured VIDA start-approved reference; individual flags not decoded.'
    return 'No approved-reference match assigned; this is not a key-fault diagnosis.'

def render(data, name='Current session'):
    rows=data.get('body_checks',[])
    if not isinstance(rows,list):raise ValueError('body_checks must be a list.')
    lines=['CEM CHECK REVIEW',str(name), 'Saved evidence only; no vehicle commands.',
           'Raw byte values are not decoded key flags or a diagnosis.',
           'Retained checks: %d (history retains at most 20)'%len(rows)]
    if rows:
        recent=rows[-1]
        lines[2:2]=['LATEST RESULT: '+str(recent.get('target','40'))+' / '+str(recent.get('request','?')),
                    summary(recent) if recent.get('request')=='AE1B' else 'Raw: '+str(verified_raw(recent) or 'unknown'),
                    context(recent),
                    'Engine recovery verified: '+str(recent.get('obd_after_verified',False)),
                    reference(recent) if recent.get('request')=='A66C4101' else '']
    if not rows:lines.append('No CEM checks in this report; state unknown.')
    for request,label in LABELS.items():
        row=latest(data,request)
        lines+=['',label+' ['+request+']']
        if row is None:
            lines.append('Not captured; unknown.');continue
        value=verified_raw(row)
        lines.append(context(row))
        if request=='A66C4101':lines.append(reference(row))
        lines+=['Latest attempt: '+str(row.get('time_utc','unknown')),
                'Result: '+str(row.get('status','unknown')),
                'Verified raw block: '+(value or 'unknown / incomplete or inconsistent evidence'),
                'Source: '+str(row.get('source','unknown')),
                'OBD channel reopened: '+str(row.get('obd_restored',False)),
                'Engine replies afterward verified: '+str(row.get('obd_after_verified',False)),
                'Note: '+str(row.get('capture_note',''))]
        for field in ('error','restore_error','cleanup_errors'):
            if row.get(field):lines.append(field+': '+str(row[field]))
    for row in rows:
        if isinstance(row,dict) and row.get('request')=='AE1B':
            lines += ['', 'BODY FAULT CAPTURE target '+str(row.get('target')),
                      'Result: '+str(row.get('status')),
                      summary(row),
                      'Engine recovery: '+str(row.get('obd_after_verified',False))]
            decoded = decode(row)
            lines.append('Reply validation: '+decoded['state'])
            lines.append('Assembled payload: '+str(decoded['raw_payload'] or 'unknown'))
            for code in decoded['codes'] or []:
                lines.append('Undecoded status/counters: '+code['raw_status_counters'])
            if decoded['intermediate_replies']:
                lines.append('Intermediate replies retained: '+', '.join(decoded['intermediate_replies']))
            for frame in row.get('frames',[]):
                lines.append('  '+str(frame.get('data','')))
    lines+=['','HISTORY (retained order, oldest first)']
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):raise ValueError('Invalid CEM check record.')
        lines.append('%d | %s | %s | %s | raw %s'%(i,row.get('time_utc','?'),row.get('request','?'),row.get('status','unknown'),verified_raw(row) or 'unknown'))
    lines += ['', key_evidence(data)]
    return '\n'.join(lines)+'\n'

def compare(a,b,aname='Baseline',bname='Follow-up'):
    lines=['CEM RAW COMPARISON',str(aname)+' -> '+str(bname),
           'Latest retained attempt per request; changed bytes have no assigned flag meaning.']
    av=set(a.get('vins',{}).values());bv=set(b.get('vins',{}).values())
    if av and bv and av!=bv:
        return '\n'.join(lines+['VIN mismatch: comparison refused.'])+'\n'
    if not av or not bv:lines.append('Vehicle match not verified: VIN missing from one or both reports.')
    if a.get('source') != b.get('source'):
        return '\n'.join(lines+['Source mismatch: comparison refused.'])+'\n'
    for req,label in LABELS.items():
        ra,rb=latest(a,req),latest(b,req)
        lines += [str(aname)+': '+context(ra or {}), str(bname)+': '+context(rb or {})]
        va,vb=verified_raw(ra or {}),verified_raw(rb or {})
        lines+=['',label+': '+str(va or 'unknown')+' -> '+str(vb or 'unknown')]
        if not va or not vb:
            lines.append('Not comparable; a latest attempt is missing or unverified.');continue
        if va==vb:lines.append('Unchanged raw block.')
        else:
            # Exclude positive service and two-byte identifier.
            aa,bb=bytes.fromhex(va)[3:],bytes.fromhex(vb)[3:]
            for i,(x,y) in enumerate(zip(aa,bb)):
                if x!=y:lines.append('Data byte %d: %02X -> %02X (XOR %02X; meaning unverified)'%(i+1,x,y,x^y))
                if x!=y:lines.append('  Changed bits: '+', '.join('B%d.bit%d %d->%d'%(i+1,bit,(x>>bit)&1,(y>>bit)&1) for bit in range(8) if (x^y)&(1<<bit)))
    lines += ['', body_comparison(a,b), '', key_evidence(a, 'BASELINE'), '', key_evidence(b, 'FOLLOW-UP')]
    return '\n'.join(lines)+'\n'


def key_evidence(data, label='CURRENT REPORT'):
    """Inventory observations; never infer security flags from correlated bits."""
    lines=['KEY EVIDENCE / '+label,
           'Offline analysis only. One original key is sufficient for these observations.',
           'No key enrollment, security-code retrieval, or individual flag decoding.']
    groups={}; invalid=0
    for row in data.get('body_checks', []):
        if not isinstance(row,dict) or row.get('request')!='A66C4101':continue
        raw=verified_raw(row)
        if not raw:invalid+=1;continue
        groups.setdefault(raw,[]).append(row)
    lines.append('Verified key-block patterns: %d | Unverified attempts: %d'%(len(groups),invalid))
    for raw, rows in groups.items():
        lines.append('%s | %d capture(s)'%(raw,len(rows)))
        for row in rows:lines.append('  '+context(row))
    if not groups:
        lines.append('Missing: a complete key-status block. Use Read key-status block and export JSON.')
    else:
        values=[bytes.fromhex(raw)[3:] for raw in groups]
        changed=[]
        for byte in range(4):
            for bit in range(8):
                if len({(v[byte]>>bit)&1 for v in values})>1:
                    changed.append('B%d.bit%d'%(byte+1,bit))
        lines.append('Variable bits within this report: '+(', '.join(changed) or 'none observed'))
        lines.append('B1 is the first data byte after E6 6C 41; bit0 is the least significant bit.')
    lines += [
        'MISSING EVIDENCE: exact parameter-to-bit mapping and matching VIDA labels.',
        'Engine off/on changes several conditions together; a changed bit is not proof of start permission.',
        'Stable bits are not proof of key number, key count, or encryption type.',
        'NEW REFERENCE: supplied cumulative VIDA snapshots repeat the same 6C41 request for the five selected fields.',
        'Screenshots report TP status No, start not approved, key number 4, stored key count 4, and Main key.',
        'These are historical engine-off/position-II observations, not live decoded values from this report.',
        'NEXT EVIDENCE: VIDA conversion definitions (byte/bit offsets, masks, shifts, lookup values).',
        'A second original-key state can test candidates only when the displayed labels and raw replies are reliably paired.',
        'More unchanged engine-off captures cannot uniquely identify those mappings; no repeat needed now.',
        'Reported door/hatch/blower conditions are context only, with no assigned key-bit relationship.',
        'See KEY_EVIDENCE_GUIDE.md for the observation worksheet and remaining limits.'
    ]
    return '\n'.join(lines)


def body_comparison(a,b):
    def latest_targets(data):
        result={}
        for row in data.get('body_checks',[]):
            if isinstance(row,dict) and row.get('request')=='AE1B':result[row.get('target')]=row
        return result
    aa,bb=latest_targets(a),latest_targets(b)
    lines=['BODY FAULT COMPARISON (latest attempt per target)',
           'Reported code changes do not establish a repair or active/history status.']
    for target in sorted(set(aa)|set(bb), key=str):
        ra,rb=aa.get(target),bb.get(target)
        lines.append('Target '+str(target))
        lines.append('Baseline: '+context(ra or {}))
        lines.append('Follow-up: '+context(rb or {}))
        if ra is None or rb is None:
            lines.append('Not comparable: target not captured in both reports.');continue
        da,db=decode(ra),decode(rb)
        if da['codes'] is None or db['codes'] is None:
            lines.append('Not comparable: latest reply unknown or incomplete; no absence inferred.');continue
        ca={c['code']:c for c in da['codes']};cb={c['code']:c for c in db['codes']}
        for title,codes in [('Present in both',set(ca)&set(cb)),('Newly returned',set(cb)-set(ca)),('No longer returned',set(ca)-set(cb))]:
            lines.append(title+': '+(', '.join(sorted(codes)) or 'none'))
        for code in sorted(set(ca)&set(cb)):
            x,y=ca[code]['raw_status_counters'],cb[code]['raw_status_counters']
            lines.append('%s raw status/counters: %s -> %s (%s; meaning undecoded)'%(code,x,y,'unchanged' if x==y else 'changed'))
    if not aa and not bb:lines.append('No body fault captures in either report.')
    return '\n'.join(lines)
