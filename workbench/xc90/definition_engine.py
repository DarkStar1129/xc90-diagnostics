"""Bounded, offline-only interpretation of CarCom definitions.
No transport imports or commands; never grants live approval.
"""
import ast
import json
import math
import operator
import re
import struct
from collections import Counter
from contextlib import closing
from pathlib import Path

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.BitAnd:operator.and_}

def scale(formula,x):
    formula=formula.strip()
    if not formula or len(formula)>160: raise ValueError('missing or oversized formula')
    # CarCom mixed mask/arithmetic order is not established: refuse rather than infer precedence.
    if '&' in formula and re.search(r'[+*/-]',formula): raise ValueError('mixed mask/arithmetic precedence unverified')
    try: tree=ast.parse(formula,mode='eval')
    except SyntaxError as exc: raise ValueError('unsupported formula syntax') from exc
    if sum(1 for _ in ast.walk(tree))>40: raise ValueError('formula complexity limit')
    def bounded(v):
        if type(v) not in (int,float) or abs(v)>1e15 or not math.isfinite(v): raise ValueError('non-finite or oversized arithmetic')
        return v
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): return bounded(n.value)
        if isinstance(n,ast.Name) and n.id=='x': return bounded(x)
        if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.UAdd,ast.USub): return bounded(visit(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1))
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.BitAnd) and (type(a) is not int or type(b) is not int): raise ValueError('mask requires integers')
            try: return bounded(OPS[type(n.op)](a,b))
            except (ArithmeticError,TypeError) as exc: raise ValueError('invalid arithmetic') from exc
        raise ValueError('unsupported formula node')
    return visit(tree.body)

def decode(definition,request,response):
    from .vida_db import norm_id,request_id
    if not re.fullmatch(r'22[0-9A-F]{4}',request) or norm_id(definition['identifier'])!=request_id(request): raise ValueError('only matched service 22 research supported')
    if not re.fullmatch(r'[0-9A-Fa-f]{8,2048}',response) or len(response)%2 or response[:6].upper()!='62'+request[2:]: raise ValueError('missing or wrong positive response header')
    data=bytes.fromhex(response[6:]); offset=int(definition['bit_offset']); bits=int(definition['bits']); typ=definition['datatype'].strip().lower()
    if offset<0 or bits<1 or bits>64 or offset+bits>len(data)*8: raise ValueError('field outside captured payload or unsupported width')
    # Byte-aligned big-endian is supported provisionally; sub-byte MSB0 is a hypothesis.
    if typ not in ('unsigned','signed','4-byte float'): raise ValueError('unsupported datatype')
    packed=bool(offset%8 or bits%8)
    if typ=='4-byte float':
        if offset%8 or bits!=32: raise ValueError('unsupported float layout')
        raw=struct.unpack('>f',data[offset//8:offset//8+4])[0]
        if not math.isfinite(raw): raise ValueError('non-finite float')
    else:
        raw=(int.from_bytes(data,'big')>>(len(data)*8-offset-bits))&((1<<bits)-1)
        if typ=='signed' and raw&(1<<(bits-1)): raw-=1<<bits
    formula=definition['scaling']
    if packed and '&' in formula: raise ValueError('packed mask layout not established')
    value=scale(formula,raw)
    warning='provisional MSB0 packed layout' if packed else 'provisional big-endian layout'
    try:
        low,high=float(definition['minrange']),float(definition['maxrange'])
        if math.isfinite(low) and math.isfinite(high) and low<high and not low<=value<=high: warning+='; outside database range'
    except (ValueError,TypeError): pass
    return {'raw':raw,'value':value,'warning':warning}

def freeze_warning(row):
    # Narrow plausibility check, never alters source records.
    name=row['name'].lower(); value=row['value'].strip()
    if 'distance' not in name and 'odometer' not in name: return ''
    m=re.fullmatch(r'([0-9][0-9 ,]*(?:\.\d+)?)\s*(km|mi|miles)',value,re.I)
    if m and float(m[1].replace(',','').replace(' ',''))>2000000: return ' [review: implausibly large distance; source retained]'
    return ''

def audit(path, *, cancel=None):
    from .catalog_intelligence import check_cancel
    check_cancel(cancel)
    from .knowledge import open_review,has_table
    from .vida_db import match
    from pathlib import Path
    lines=['OFFLINE DEFINITION AUDIT — NOT LIVE DATA OR DECODER APPROVAL', 'Byte-aligned fields assume big-endian; sub-byte fields assume MSB0. Unverified layouts remain provisional.','First/common/last responses are examples, not the entire time series. No new live operations.','']
    if not Path(path).exists():return '\n'.join(lines+['Import your VIDA research ZIP first.'])
    with closing(open_review(path)) as db:
        if not has_table(db,'vida_db_imports'):return '\n'.join(lines+['Import your VIDA research ZIP first.'])
        imports=db.execute('SELECT digest,datasets FROM vida_db_imports ORDER BY rowid').fetchall()
        if not imports: return '\n'.join(lines+['Import your VIDA research ZIP first.'])
        for digest,raw in imports:
            check_cancel(cancel)
            datasets=json.loads(raw); counts=Counter(); detail=[]
            for m in match(db,datasets,cancel=cancel):
                check_cancel(cancel)
                if m['state']!='identity/address candidate': counts[m['state']]+=1;continue
                row=db.execute('SELECT evidence FROM observations WHERE digest=? AND module=? AND target=? AND request=?',(m['digest'],m['module'],m['target'],m['request'])).fetchone()
                if not row: continue
                ev=json.loads(row[0]); counts['matched observation']+=1
                detail.append('%s %s %s | snapshot %s'%(m['module'],m['target'],m['request'],m['digest'][:12]))
                for d in m['definitions']:
                    check_cancel(cancel)
                    values=[]
                    for sample in ('first_response','most_common','last_response'):
                        try:
                            v=decode(d,m['request'],ev[sample]); counts['decoded sample']+=1
                            values.append('%s=%.8g %s (%s)'%(sample,v['value'],d['unit'],v['warning']))
                        except (ValueError,TypeError,OverflowError) as exc: counts['held sample']+=1; values.append('%s held: %s'%(sample,exc))
                    detail.append('  %s [variant %s block %s] %s'%(d['name'],d['variant_id'],d['block_id'],' | '.join(values)))
            lines+=['Import '+digest, str(dict(counts)),*detail,'']
    return '\n'.join(lines)

PROFILES=('nov27_cold','nov28_off','nov28_idle')
def replay(profile):
    if profile not in PROFILES: raise ValueError('Unknown replay profile')
    d=json.loads(Path(__file__).with_name('replay_'+profile+'.json').read_text(encoding='utf-8'))
    return d

def replay_text(profile):
    d=replay(profile)
    return 'RECORDED MEASUREMENT REPLAY — OFFLINE, NOT CURRENT VALUES\nSource: '+d['source_file']+'\nSHA-256: '+d['source_sha256']+'\n'+'\n'.join('%s | %s | %s %s'%(r['time_utc'],r.get('name',r.get('measurement')),r['value'],r['unit']) for r in d['samples'])+'\n'
