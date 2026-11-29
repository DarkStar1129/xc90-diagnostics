"""Offline measurement catalog and captured-sample comparisons; no transport imports."""
import hashlib
import json
import math
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from statistics import mean
from .knowledge import connect, seed
from .vida_db import SCHEMA, match, norm_id
from .definition_engine import PROFILES, replay, decode

FAVORITES = 'CREATE TABLE IF NOT EXISTS workspace_favorites (key TEXT PRIMARY KEY)'
PRESETS = {
    'All': (),
    'Engine / charging': ('ECM',),
    'Transmission': ('TCM',),
    'AWD': ('DEM',),
    'HVAC': ('CCM',),
    'Chassis': ('BCM','SAS','SRS'),
    'Body / electrical': ('CEM','REM','UEM','PDM','PSM','DIM','IAM','AUD'),
}

def definition_key(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=True).encode()).hexdigest()

def catalog(path):
    """Keep distinct/conflicting definition rows separate; never match by name alone."""
    rows={}; covered=set()
    with closing(connect(path)) as db:
        seed(db); db.execute(SCHEMA); db.execute(FAVORITES)
        favorites={r[0] for r in db.execute('SELECT key FROM workspace_favorites')}
        for digest,raw in db.execute('SELECT digest,datasets FROM vida_db_imports ORDER BY digest'):
            data=json.loads(raw)
            variants={v['variant_id']:v for v in data.get('variants',[])}
            matches=defaultdict(set); scopes=defaultdict(set); module_by_variant=defaultdict(set); samples=defaultdict(list)
            for m in match(db,data):
                if m['state']!='identity/address candidate': continue
                for d in m['definitions']:
                    key=definition_key(d)
                    matches[key].add(m['digest']); scopes[key].add((m['module'],m['target'],m['request']))
                    covered.add((m['module'],m['target'],m['request']))
                    module_by_variant[d['variant_id']].add(m['module'])
                    ev=db.execute('SELECT evidence FROM observations WHERE digest=? AND module=? AND target=? AND request=?',(m['digest'],m['module'],m['target'],m['request'])).fetchone()
                    if ev:
                        evidence=json.loads(ev[0]); sample=evidence.get('most_common','')
                        try:
                            val=decode(d,m['request'],sample)
                            text='%.8g %s | %s'%(val['value'],d['unit'],val['warning'])
                        except (ValueError,TypeError,OverflowError): text='Held: unsupported or incomplete sample'
                        samples[key].append((m['digest'],m['request'],text))
            for d in data.get('parameters',[]):
                key=definition_key(d); v=variants.get(d['variant_id'],{})
                row=rows.setdefault(key,dict(key=key,name=d['name'],unit=d['unit'],identifier=d['identifier'],variant=d['variant_id'],part=v.get('diagnum',''),ecu_name=v.get('ecu_name',''),definition=d,modules=set(),scopes=set(),snapshots=set(),imports=set(),sample_previews=set()))
                row['scopes'].update(scopes[key]); row['modules'].update(module_by_variant[d['variant_id']]); row['snapshots'].update(matches[key]); row['imports'].add(digest); row['sample_previews'].update(samples[key])
        for module,target,request,n in db.execute('SELECT module,target,request,COUNT(*) FROM observations GROUP BY module,target,request'):
            if (module,target,request) in covered: continue
            key='raw:'+':'.join((module,target,request))
            rows[key]=dict(key=key,name='Observed request (unresolved)',unit='',identifier=request,variant='',part='',ecu_name='',definition={},modules={module},scopes={(module,target,request)},snapshots=set(),imports=set(),observed_count=n,sample_previews=set())
    result=[]
    for r in rows.values():
        r['favorite']=r['key'] in favorites
        r['state']='Database matched' if r['snapshots'] else ('Metadata only' if r['definition'] else 'Observed / unresolved')
        r['matched_count']=len(r['snapshots']); r['module']=', '.join(sorted(r['modules'])) or 'Unassigned'
        for key in ('snapshots','imports','scopes','modules','sample_previews'): r[key]=sorted(r[key])
        result.append(r)
    return sorted(result,key=lambda r:(not r['favorite'],r['module'],r['name'].casefold(),r['key']))

def set_favorite(path,key,enabled):
    if not key or len(key)>200: raise ValueError('Invalid favorite key')
    with closing(connect(path)) as db, db:
        db.execute(FAVORITES)
        if enabled: db.execute('INSERT OR IGNORE INTO workspace_favorites VALUES (?)',(key,))
        else: db.execute('DELETE FROM workspace_favorites WHERE key=?',(key,))

def filter_rows(rows,query='',preset='All',favorites=False):
    words=query.casefold().split(); modules=PRESETS[preset]
    return [r for r in rows if (not favorites or r['favorite']) and (not modules or set(modules).intersection(r['modules'])) and all(w in ' '.join(str(r[k]) for k in ('name','unit','identifier','variant','part','ecu_name','module','state','scopes')).casefold() for w in words)]

def series(profile):
    """Exact name/unit grouping of original recorded measurements; no interpolation."""
    result=defaultdict(list)
    for r in replay(profile)['samples']:
        v=r['value']; name=r.get('name',r.get('measurement'))
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v): continue
        t=datetime.fromisoformat(r['time_utc'])
        if t.tzinfo is None: raise ValueError('Recorded sample lacks timezone')
        result[(name,r['unit'])].append((t,v))
    return {k:sorted(v,key=lambda a:a[0]) for k,v in result.items()}

def stats(values):
    if not values: return None
    nums=[v for _,v in values]
    return dict(count=len(nums),minimum=min(nums),maximum=max(nums),average=mean(nums),last=nums[-1],first=nums[0],last_time=values[-1][0].isoformat())

def comparison(a,b):
    x,y=series(a),series(b); result=[]
    for key in sorted(set(x)|set(y)):
        sa,sb=stats(x.get(key,[])),stats(y.get(key,[]))
        result.append(dict(name=key[0],unit=key[1],a=sa,b=sb,delta=sb['last']-sa['last'] if sa and sb else None))
    return result
