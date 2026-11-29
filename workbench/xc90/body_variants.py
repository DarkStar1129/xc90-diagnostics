"""Read-only body-module candidate review from VIDA SQL exports and optional capture ZIPs.
Exact part/ID matches are candidates, never automatic selection or live permission.
"""
import argparse,csv,hashlib,io,json,re,zipfile
from collections import defaultdict
from pathlib import Path

BODY_NAMES={'central electronic module (d2)':'CEM','central electronic module (ggd)':'CEM','central electronic module (p1/p2 ggd)':'CEM','climate control unit':'CCM','combined instrument':'DIM','rear electronic module':'REM','upper electronic module':'UEM','driver door module':'DDM','passenger door module':'PDM','power seat module':'PSM','power seat module, left':'PSM','power seat module, right':'PSM','audio module':'AUD','integrated audio module (iam)':'IAM','airbag':'SRS','airbag (ggd)':'SRS','multimedia module':'MMM'}

def part(x):return re.sub(r'\s+','',str(x)).upper()
def candidates(data,lookups=()):
    catalog={r['variant_id']:r for r in data.get('variants',[]) if r.get('ecu_name','').casefold() in BODY_NAMES}
    configs=defaultdict(set)
    for c in data.get('body_configs',[]):
        if c.get('comm_address'):configs[c['variant_id']].add(c['comm_address'])
    evidence=defaultdict(set); problems=[]
    for e in data.get('ecu_info',[]):
        diag=part(e.get('diagnum',''));vid=e.get('variant_id','').strip();ecu=e.get('ecu','');workshop=e.get('workshop_id','')
        if not diag:continue
        hits=[v for v,r in catalog.items() if part(r['diagnum'])==diag]
        if vid and vid in hits:evidence[vid].add('History exact part + variant; ECU %s workshop %s (vehicle unverified)'%(ecu,workshop))
        elif vid and vid not in hits and (hits or ecu.upper() in set(BODY_NAMES.values())):problems.append('History conflict: %s diag %s variant %s workshop %s'%(ecu,e.get('diagnum'),vid,workshop))
        elif not vid:
            for v in hits:evidence[v].add('History exact part only; ECU %s workshop %s (vehicle unverified)'%(ecu,workshop))
    for diag,vid in lookups:
        vid=str(vid)
        if vid in catalog:
            if part(diag)==part(catalog[vid]['diagnum']):evidence[vid].add('VIDA logged exact lookup; module name from catalog, vehicle/session association unverified')
            else:problems.append('Logged lookup conflict: diag %s variant %s'%(diag,vid))
    rows=[]
    for vid,r in catalog.items():
        rows.append(dict(module=BODY_NAMES[r['ecu_name'].casefold()],variant_id=vid,diagnum=r['diagnum'],ecu_name=r['ecu_name'],addresses=', '.join(sorted(configs[vid])),state='Exact evidence candidate' if evidence[vid] else 'Catalog only',evidence=' | '.join(sorted(evidence[vid]))))
    return sorted(rows,key=lambda r:(r['state']!='Exact evidence candidate',r['module'],r['variant_id'])),sorted(set(problems))
