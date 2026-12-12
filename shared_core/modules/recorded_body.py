"""Passive REM/DIM decoder for saved VIDA semantic VehComm records only.
No transport imports, raw-frame generation, or service-counter inference.
"""
import argparse, hashlib, json, re
from pathlib import Path

LIMIT=32*1024*1024
LINE=re.compile(r'^(\d\d:\d\d:\d\d,\d{3})\s+\[DiagConnection\s*\]\[([^]]+)\]\[VehCom\]\s*(.*)$')
REQ=re.compile(r"VehComm request: Ecu '([0-9A-Fa-f]+)', Message '([0-9A-Fa-f]+)'\s*$")
RESP=re.compile(r"VehComm response: '([0-9A-Fa-f]+)'\s*$")
IDENT={'46':bytes.fromhex('31343423204141'),'51':bytes.fromhex('30786406204141')}
# Values from variant 3281 enum rows, operator 1, common to all three slots.
CAUSE={0:'No alarm cause saved',16:'Front door right',32:'Front door left',48:'Rear door right',64:'Rear door left',80:'Hood',96:'Trunk',112:'Ignition lock',128:'Mass movement sensor, rear',144:'Inclination sensor',160:'Siren voltage drop',176:'Glass break sensor activated',240:'Mass movement sensor, front'}
# Exact REOFF layouts from variant 1267; not BLOFF SRI fields.
DIM={'A50101':(1,'Fuel level','L',lambda x:x/2,0,80), 'A50201':(1,'Coolant temperature','°C',lambda x:x-60,-60,195), 'A50301':(2,'Engine speed','rpm',lambda x:x,0,8000), 'A50401':(2,'Vehicle speed (database unit unspecified)','',lambda x:x,0,511), 'A50C01':(3,'Total distance','km',lambda x:x,0,1609340)}

def sec(s):
    h,m,v=s.replace(',','.').split(':');return int(h)*3600+int(m)*60+float(v)

def decode(raw):
    if len(raw)>LIMIT:raise ValueError('Log exceeds 32 MiB')
    text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
    sessions=[];current=None;pending={};identity={};clock={}
    for n,line in enumerate(text.splitlines(),1):
        if line.startswith('Starting new logsession:'):
            current={'session':line.split(':',1)[1].strip(),'dim':{},'alarm_history':[],'held':0};sessions.append(current);pending.clear();identity.clear();clock.clear();continue
        if current is None:continue
        m=LINE.match(line)
        if not m:continue
        t,thread,msg=m.groups();q=REQ.fullmatch(msg)
        if q:
            pending[thread]=(q[1].upper(),q[2].upper(),t);continue
        q=RESP.fullmatch(msg)
        if not q or thread not in pending:continue
        ecu,req,start=pending.pop(thread)
        if ecu not in IDENT:continue
        try:b=bytes.fromhex(q[1])
        except ValueError:continue
        if req=='B9F0':
            # Exact recorded two-part response layout; diagnostic part is last 7 bytes.
            ok=len(b)==17 and b[:2]==b'\xf9\xf0' and b[-7:]==IDENT[ecu]
            if ecu in identity and identity[ecu] is False:continue
            identity[ecu]=ok
            if not ok:
                if ecu=='51':current['dim'].clear()
                else:current['alarm_history'].clear();clock.clear()
            continue
        if not (ecu=='51' and req in DIM or ecu=='46' and req in ('A6D0D101','A66C0A01')):continue
        if identity.get(ecu) is not True or not 0<=sec(t)-sec(start)<=5:
            current['held']+=1;continue
        if ecu=='51':
            width,name,unit,scale,lo,hi=DIM[req]
            if len(b)!=width+2 or b[:2]!=bytes.fromhex('E5'+req[2:4]):current['held']+=1;continue
            v=int.from_bytes(b[2:],'big');val=scale(v)
            if not lo<=val<=hi:current['held']+=1;continue
            r={'name':name,'unit':unit,'value':val,'raw':v,'time':t,'line':n,'variant':1267,'family':'REOFF'}
            if req=='A50C01':r['miles']=round(val/1.609344)
            current['dim'][req]=r
        elif req=='A6D0D101':
            clock.pop(thread,None)
            if len(b)==7 and b[:3]==bytes.fromhex('E6D0D1'):clock[thread]=(int.from_bytes(b[3:],'big'),t,n)
            else:current['held']+=1
        else:
            prior=clock.pop(thread,None)
            if prior is None or not 0<=sec(t)-sec(prior[1])<=5 or len(b)!=18 or b[:3]!=bytes.fromhex('E66C0A'):
                current['held']+=1;continue
            events=[]
            for i in range(3):
                offset=3+i*5;v=int.from_bytes(b[offset:offset+4],'big');cause=b[offset+4]
                events.append({'slot':i+1,'raw_ticks':v,'raw_cause':cause,'cause':CAUSE.get(cause,'Unknown cause'),'module_days':round(v/864000,2),'relative_days':round((prior[0]-v)/864000,2) if 0<v<=prior[0] and cause!=0 else None})
            if len(current['alarm_history'])>=1000:raise ValueError('Too many alarm history observations')
            current['alarm_history'].append({'time':t,'line':n,'global_raw_ticks':prior[0],'global_module_days':round(prior[0]/864000,2),'slots':events})
    return {'format':'xc90-recorded-body-1','source_sha256':hashlib.sha256(raw).hexdigest(),'sessions':[s for s in sessions if s['dim'] or s['alarm_history'] or s['held']], 'note':'Provisional recorded VIDA semantic responses; same-log-session diagnostic identity required. Not independent raw CAN assembly or live validation. REM times are days on module clock, never calendar dates. SRI counters not decoded.'}

def load(path):
    p=Path(path)
    if p.suffix.lower()=='.zip':
        if __package__:from .capture_archive import vehicle_log
        else:from capture_archive import vehicle_log
        raw,_,partial=vehicle_log(p)
        if partial:raise ValueError('Partial or unstable vehicle log; select complete standalone log')
    else:
        with p.open('rb') as f:raw=f.read(LIMIT+1)
    return decode(raw)

def latest_mileage(report):
    if not report['sessions']:raise ValueError('No supported observations')
    # Do not silently use older sessions if latest one has no reading.
    s=report['sessions'][-1];r=s['dim'].get('A50C01')
    if not r:raise ValueError('No supported odometer reading in latest reported session')
    return s['session'],r

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('--output',required=True);a=p.parse_args()
    r=load(a.source)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False)
    print('Recorded body report: %d sessions; private evidence, no vehicle commands.'%len(r['sessions']))
if __name__=='__main__':main()
