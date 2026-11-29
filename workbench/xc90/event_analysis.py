"""Offline event windows over original, unsmoothed samples. No vehicle I/O."""
import hashlib, json, math, re
from collections import deque, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
from .definition_engine import replay
from .knowledge import connect
from .obd import PIDS

MAX_SAMPLES=100000
MAX_BYTES=32*1024*1024
PRESETS={
    'Engine': ['Engine speed','Coolant temperature','Calculated engine load','Mass air flow'],
    'Electrical': ['adapter supply','Control-module voltage'],
    'Fuel': ['Short-term fuel trim, bank 1','Long-term fuel trim, bank 1','Short-term fuel trim, bank 2','Long-term fuel trim, bank 2','Fuel pressure (gauge)'],
    'Temperatures': ['Coolant temperature','Intake air temperature','Ambient air temperature','Catalyst temperature, bank 1 sensor 1'],
    'Transmission context': ['Engine speed','Vehicle speed','Coolant temperature','Transmission oil temperature'],
}

def normalize(rows):
    if not isinstance(rows,list) or len(rows)>MAX_SAMPLES: raise ValueError('Invalid or oversized samples')
    out=[]
    for r in rows:
        if not isinstance(r,dict): raise ValueError('Malformed sample')
        name=r.get('name',r.get('measurement')); unit=r.get('unit'); value=r.get('value'); addr=r.get('address','')
        if name=='adapter supply' and unit=='V': addr='adapter'
        else:
            try: pid=int(r.get('pid',''),16)
            except (ValueError,TypeError): continue
            if pid not in PIDS or (name,unit)!=PIDS[pid][:2]: continue
            if not isinstance(addr,str) or (addr and not re.fullmatch(r'[0-9A-Fa-f]{3,8}',addr)): continue
            addr=addr.upper() or 'unknown responder'
        if type(value) not in (int,float) or not math.isfinite(value): continue
        t=datetime.fromisoformat(r['time_utc']);
        if t.tzinfo is None: raise ValueError('Sample timestamp must include timezone')
        out.append(dict(t=t.timestamp(),time_utc=t.isoformat(),name=name,unit=unit,address=addr,value=value))
    return sorted(out,key=lambda r:r['t'])

def key(r): return (r['name'],r['unit'],r['address'])
def series(rows):
    out=defaultdict(list)
    for r in rows: out[key(r)].append(r)
    return dict(out)

def load_profile(profile):
    d=replay(profile); return {'label':profile,'sha256':d['source_sha256'],'samples':normalize(d['samples']),'warning':'Bundled recording; ECU responder not retained for standard PIDs.'}

def load_export(path):
    p=Path(path)
    if p.stat().st_size>MAX_BYTES: raise ValueError('Saved report exceeds 32 MiB')
    raw=p.read_bytes();d=json.loads(raw)
    if not isinstance(d,dict) or d.get('application')!='XC90 Workbench': raise ValueError('Select a Workbench JSON export')
    samples=d.get('samples',[]); volt=d.get('adapter_voltage_samples',[])
    if not isinstance(samples,list) or not isinstance(volt,list): raise ValueError('Invalid sample lists')
    rows=normalize(samples+volt)
    dropped=any(d.get(k,0) for k in ('dropped_older_samples','dropped_older_voltage_samples','dropped_older_gaps'))
    return {'label':p.name,'sha256':hashlib.sha256(raw).hexdigest(),'samples':rows,'warning':'Export reports dropped historical samples/gaps.' if dropped else 'Saved report; gaps may still exist. No current vehicle status.'}

class Rule:
    def __init__(self,signal,direction,threshold,clear,dwell=0,max_gap=5,before=30,after=60):
        if not isinstance(signal,tuple) or len(signal)!=3 or direction not in ('below','above'): raise ValueError('Invalid signal or direction')
        vals=(threshold,clear,dwell,max_gap,before,after)
        if any(type(v) not in (float,int) or not math.isfinite(v) for v in vals): raise ValueError('Finite numeric settings required')
        if (direction=='below' and clear<=threshold) or (direction=='above' and clear>=threshold): raise ValueError('Clear threshold must be on opposite side of trigger')
        if not 0<=dwell<=600 or not 0<max_gap<=600 or not 0<=before<=600 or not 0<=after<=600: raise ValueError('Invalid duration (0–600 seconds; gap positive)')
        self.signal,self.direction,self.threshold,self.clear,self.dwell,self.max_gap,self.before,self.after=signal,direction,threshold,clear,dwell,max_gap,before,after
    def triggered(self,v): return v<self.threshold if self.direction=='below' else v>self.threshold
    def cleared(self,v): return v>=self.clear if self.direction=='below' else v<=self.clear

class Detector:
    """Incremental bounded buffer. Gap resets dwell; no interpolation or inferred samples."""
    def __init__(self,rule):
        self.rule=rule;self.buffer=deque();self.pending=[];self.events=[];self.last=None;self.first=None;self.last_signal=None;self.since=None;self.active=False;self.count=0;self.retained=0
    def feed(self,r):
        t=r['t']; q=self.rule
        if self.last is not None and t<self.last: raise ValueError('Samples must arrive in time order')
        self.count+=1
        if self.count>MAX_SAMPLES: raise ValueError('Sample limit exceeded')
        if self.first is None: self.first=t
        self.last=t
        self.buffer.append(r)
        while self.buffer and self.buffer[0]['t']<t-q.before: self.buffer.popleft()
        for e in self.pending[:]:
            if t>e['end']:
                self.pending.remove(e);self.events.append(e)
            else:
                self.retained+=1
                if self.retained>500000: raise ValueError('Event sample retention limit; narrow the rule')
                e['samples'].append(r)
        if key(r)!=q.signal: return
        if self.last_signal is not None and t-self.last_signal>q.max_gap: self.since=None # retain active latch until observed clear
        self.last_signal=t
        if self.active:
            if q.cleared(r['value']): self.active=False;self.since=None
            return
        if not q.triggered(r['value']): self.since=None;return
        if self.since is None:self.since=t
        if t-self.since>=q.dwell:
            self.active=True;self.mark(t,'threshold',r['value'])
    def mark(self,t,kind,value=None):
        if len(self.pending)+len(self.events)>=100: raise ValueError('More than 100 events; narrow the recording or rule')
        if self.last is None or t!=self.last: raise ValueError('Mark must coincide with current sample')
        q=self.rule; self.retained+=len(self.buffer)
        if self.retained>500000: raise ValueError('Event sample retention limit; narrow the rule')
        self.pending.append(dict(kind=kind,trigger=t,trigger_value=value,start=t-q.before,end=t+q.after,pre_truncated=self.first>t-q.before,samples=list(self.buffer)))
    def finish(self):
        for e in self.events+self.pending:
            e['post_truncated']=self.last<e['end'];e['sample_count']=len(e['samples'])
        return sorted(self.events+self.pending,key=lambda e:e['trigger'])

def scan(rows,rule,manual_time=None):
    d=Detector(rule)
    for r in rows:
        d.feed(r)
        if manual_time is not None and r['t']>=manual_time:
            d.mark(r['t'],'manual');manual_time=None
    return d.finish()

def export_events(path,profile,rule,events):
    data=dict(format='xc90-offline-events-1',source_label=profile['label'],source_sha256=profile['sha256'],source_warning=profile['warning'],rule=vars(rule),events=events,warning='Historical samples only; boundaries reflect available sample timestamps; no diagnostic verdict.')
    with Path(path).open('x',encoding='utf-8') as f:json.dump(data,f,indent=2,allow_nan=False)

TABLE='CREATE TABLE IF NOT EXISTS event_presets (name TEXT PRIMARY KEY, signals TEXT NOT NULL)'
def presets(path):
    with closing(connect(path)) as db,db:
        db.execute(TABLE);return {**PRESETS,**{k:json.loads(v) for k,v in db.execute('SELECT name,signals FROM event_presets')}}
def save_preset(path,name,signals):
    if not name.strip() or len(name)>60 or name in PRESETS or not 1<=len(signals)<=32:raise ValueError('Choose a new preset name and 1–32 measurements')
    allowed={x[0] for x in PIDS.values()}|{'adapter supply'}
    if not set(signals)<=allowed:raise ValueError('Unknown measurement')
    with closing(connect(path)) as db,db:
        db.execute(TABLE);db.execute('INSERT OR REPLACE INTO event_presets VALUES (?,?)',(name,json.dumps(list(dict.fromkeys(signals)))))
