"""Offline evidence for service operations. No transport, SQL writes or ECU commands."""
import hashlib, json, re
from pathlib import Path
from datetime import datetime

OPERATIONS=('Engine DTC clear','Volvo module DTC clear','Service reminder reset')
MAX_RECORDING=32*1024*1024

def stamp(s):
    if not isinstance(s,str):raise ValueError('Timestamp required')
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None:raise ValueError('Timestamp needs UTC offset')
    return t

def procedure_candidates(data,operation):
    if operation not in OPERATIONS:raise ValueError('Unknown operation')
    terms=('resetting the service reminder',) if operation==OPERATIONS[2] else ('erasing diagnostic trouble codes',)
    profiles={r['profile_id']:r for r in data.get('profile_descriptions',[])}
    grouped={}
    for r in data.get('document_applicability',[]):grouped.setdefault(r['document_id'],[]).append(r)
    return [dict(reference=r['vcc_number'],title=r['title'],profiles=[dict(a,description=profiles.get(a['profile_id'],{}).get('full_title','Unresolved')) for a in grouped.get(r['document_id'],[])]) for r in data.get('document_catalog',[]) if any(t in r['title'].casefold() for t in terms)]

def load_recording(path):
    with Path(path).open('rb') as f:raw=f.read(MAX_RECORDING+1)
    if len(raw)>MAX_RECORDING:raise ValueError('Recording exceeds 32 MiB')
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get('application')!='XC90 Workbench' or d.get('source')!='hardware':raise ValueError('Hardware-labeled Workbench export required; simulation not accepted')
    start,end=stamp(d.get('started_utc')),stamp(d.get('exported_utc'))
    if start>end:raise ValueError('Recording time range reversed')
    vins=d.get('vins',{})
    if not isinstance(vins,dict):raise ValueError('Malformed VIN map')
    vinset={v.strip().upper() for v in vins.values() if isinstance(v,str) and re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',v.strip().upper())}
    identity=hashlib.sha256(next(iter(vinset)).encode()).hexdigest() if len(vinset)==1 else None
    codes={}
    if not isinstance(d.get('codes'),dict):raise ValueError('Missing fault response map')
    for k,r in d['codes'].items():
        if not isinstance(r,dict) or r.get('status')!='response received':continue
        a,kind=r.get('address'),r.get('kind');c=r.get('codes');t=stamp(r.get('time_utc'))
        if not isinstance(a,str) or not re.fullmatch(r'[0-9A-Fa-f]{3,8}',a) or kind not in ('stored','pending','permanent') or k!=a+'/'+kind:continue
        if not start<=t<=end or not isinstance(c,list) or any(not isinstance(x,str) or not re.fullmatch(r'[PCBU][0-9A-F]{4}',x) for x in c):continue
        codes[k]=sorted(set(c))
    return {'sha256':hashlib.sha256(raw).hexdigest(),'started':start.isoformat(),'ended':end.isoformat(),'vehicle_fingerprint':identity,'codes':codes,'readiness':d.get('monitors',{}) if isinstance(d.get('monitors'),dict) else {},'note':'Saved hardware-labeled export; not cryptographic proof of origin.'}

def compare_recordings(before,after):
    a,b=load_recording(before),load_recording(after)
    if a['sha256']==b['sha256'] or stamp(a['ended'])>=stamp(b['started']):raise ValueError('Use distinct nonoverlapping before and after recordings in chronological order')
    if not a['vehicle_fingerprint'] or a['vehicle_fingerprint']!=b['vehicle_fingerprint']:raise ValueError('Unique matching recorded VIN required')
    common=sorted(set(a['codes']) & set(b['codes']))
    if not common:raise ValueError('No comparable successful generic fault responses')
    return {'format':'xc90-service-evidence-1','before':a,'after':b,'comparisons':[{'responder_kind':k,'before':a['codes'][k],'after':b['codes'][k],'not_observed_after':sorted(set(a['codes'][k])-set(b['codes'][k])),'newly_observed':sorted(set(b['codes'][k])-set(a['codes'][k]))} for k in common],'missing_after':sorted(set(a['codes'])-set(b['codes'])),'note':'Generic OBD only. Matching VIN and chronological reports do not prove a clear/reset occurred, readiness completion, or repair success.'}

def write_report(path,report):
    with Path(path).open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,allow_nan=False)
