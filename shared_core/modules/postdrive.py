"""Offline Workbench recording comparison. No hardware, write commands or SQL access."""
import argparse, hashlib, json, math, re, statistics
from datetime import datetime
from pathlib import Path

MAX=32*1024*1024
SCOPES={'10':('ECM',('0C','2E')),'18':('TCM',('20',)),'01':('BCM',('20',)),'1A':('DEM',('20',)),'32':('Target 32',('20',))}
PIDS={'05':('Coolant temperature','C'),'0C':('Engine speed','rpm'),'0D':('Vehicle speed','km/h'),'0F':('Intake air temperature','C'),'42':('ECM supply','V'),'30':('Warm-up cycles since clear','count'),'31':('Distance since clear','km')}
IDENTITIES={'10':{'F110':'30788964AA','F188':'31342618AA'},'18':{'F110':'30774456AB','F188':'31216194AB'}}

def stamp(s):
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None:raise ValueError('Timezone required')
    return t

def bounded(path):
    with Path(path).open('rb') as f:b=f.read(MAX+1)
    if not b or len(b)>MAX:raise ValueError('Empty or oversized report')
    return b

def number(v):return type(v) in (float,int) and math.isfinite(v)

def series(values):
    return dict(count=len(values),minimum=min(values),maximum=max(values),median=statistics.median(values),last=values[-1]) if values else None

def in_time(r,start,end):
    try:return start<=stamp(r['time_utc'])<=end and r.get('source')=='hardware'
    except (ValueError,KeyError,TypeError,AttributeError):return False

def wire(r,target,request):
    if r.get('response_id')!='18DAF1'+target or ''.join(r.get('request','').split()).upper()!=request:return None
    try:return bytes.fromhex(r.get('response',''))
    except (ValueError,TypeError):return None

def identity(ops,target,start,end):
    expected=IDENTITIES[target];seen={k:set() for k in expected}
    for op in ops:
        if op.get('target')!=target or op.get('operation')!='Identification' or op.get('status')!='read complete' or not in_time(op,start,end):continue
        for r in op.get('responses',[]):
            for did in expected:
                b=wire(r,target,'22'+did)
                if r.get('status')=='decoded' and b and len(b)==27 and b[:3]==bytes.fromhex('62'+did):
                    try:seen[did].add(''.join(b[3:].rstrip(b'\0').decode('ascii').split()).upper())
                    except UnicodeError:seen[did].add('invalid')
    return all(seen[k]=={v} for k,v in expected.items())

def parse_fault(b,mask):
    if b is None or len(b)<3 or b[:2]!=b'\x59\x02' or (len(b)-3)%4 or b[2]&int(mask,16)!=int(mask,16):return None
    codes={}
    for i in range(3,len(b),4):
        a,c,d,s=b[i:i+4];code='%s%d%X%02X%02X'%('PCBU'[a>>6],(a>>4)&3,a&15,c,d)
        if code in codes or not s&int(mask,16):return None
        codes[code]='%02X'%s
    return codes

def summarize(raw):
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get('application')!='XC90 Workbench' or d.get('source')!='hardware':raise ValueError('Hardware-labeled Workbench JSON required')
    start,end=stamp(d['started_utc']),stamp(d['exported_utc'])
    if end<start:raise ValueError('Invalid session chronology')
    vin=d.get('vins',{}).get('18DAF110','')
    if not isinstance(vin,str) or not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',vin):raise ValueError('Recorded ECM VIN required for same-vehicle comparison')
    ops=d.get('volvo_diagnostics',[]); measurements={}
    for pid,(name,unit) in PIDS.items():
        # Older exports use 'km' and blank/count units; retain actual unit rather than guess.
        rows=[r for r in d.get('samples',[]) if r.get('pid')==pid and r.get('address')=='18DAF110' and in_time(r,start,end) and number(r.get('value'))]
        if rows and len({r.get('unit') for r in rows})==1:measurements[pid]=dict(name=name,unit=rows[-1].get('unit'),**series([r['value'] for r in rows]))
    volts=[r['value'] for r in d.get('adapter_voltage_samples',[]) if in_time(r,start,end) and r.get('unit')=='V' and r.get('status')=='sampled' and number(r.get('value'))]
    scopes={}
    for target,(module,masks) in SCOPES.items():
        for mask in masks:
            obs=[]
            for op in ops:
                if op.get('target')!=target or not in_time(op,start,end):continue
                expected_op = ('ECM fault codes' if mask=='0C' else 'ECM broader faults') if target=='10' else module+' fault codes'
                matching=[r for r in op.get('responses',[]) if ''.join(r.get('request','').split()).upper()=='1902'+mask]
                if not matching and op.get('operation')==expected_op:obs.append(dict(time=op['time_utc'],codes=None))
                for r in matching:
                    codes=parse_fault(wire(r,target,'1902'+mask),mask) if op.get('status')=='read complete' and r.get('status')=='decoded' and start<=stamp(r.get('time_utc',op['time_utc']))<=end else None
                    obs.append(dict(time=r.get('time_utc',op['time_utc']),codes=codes))
            if obs:
                obs.sort(key=lambda r:stamp(r['time']));scopes[module+'/'+mask]=dict(last=obs[-1]['codes'],observations=len(obs),recognized=sum(r['codes'] is not None for r in obs))
    ids={t:identity(ops,t,start,end) for t in IDENTITIES};temps=[];tcmvolts=[]
    if ids['18']:
        for op in ops:
            if op.get('target')!='18' or op.get('status')!='read complete' or not in_time(op,start,end):continue
            for r in op.get('responses',[]):
                if r.get('status')!='raw reply captured':continue
                for req,values,scale,limit in (('22D904',temps,1,200),('22D900',tcmvolts,.001,20)):
                    b=wire(r,'18',req)
                    if b and len(b)==5 and b[:3]==bytes.fromhex('62'+req[2:]):
                        v=int.from_bytes(b[3:],'big')*scale
                        if 0<=v<=limit:values.append(round(v,3))
    blockers=[]
    if not ids['10']:blockers.append('ECM diagnostic/software identity not matched')
    for k in ('0C','0D'):
        if k not in measurements or measurements[k]['unit']!=PIDS[k][1] or measurements[k]['minimum']!=0 or measurements[k]['maximum']!=0:blockers.append('Stopped/stationary observation not established: '+k)
    for label,v in (('adapter',series(volts)),('ECM',measurements.get('42'))):
        if v is None or (label=='ECM' and v.get('unit')!='V') or v['minimum']<12.2 or v['maximum']>14.8:blockers.append(label+' voltage missing or outside 12.2–14.8 V')
    if any(scopes.get('ECM/'+m,{}).get('last') is None for m in ('0C','2E')):blockers.append('Missing comparable ECM fault reads')
    if not any(scopes.get('ECM/'+m,{}).get('last') for m in ('0C','2E')):blockers.append('No ECM fault observed in supported masks')
    return dict(sha256=hashlib.sha256(raw).hexdigest(),vehicle_tag=hashlib.sha256(vin.encode('ascii')).hexdigest(),started=start.isoformat(),ended=end.isoformat(),version=str(d.get('version',''))[:30],measurements=measurements,adapter_voltage=series(volts),tcm_temperature_c=series(temps),tcm_supply_v=series(tcmvolts),identity_matches=ids,fault_scopes=scopes,recorded_preflight_blockers=blockers,live_authorized=False)

def compare(paths):
    if not 1<=len(paths)<=8:raise ValueError('Select one to eight distinct reports')
    rows=sorted([summarize(bounded(p)) for p in paths],key=lambda r:stamp(r['started']))
    if len({r['vehicle_tag'] for r in rows})!=1:raise ValueError('Recorded VINs differ')
    if len({r['sha256'] for r in rows})!=len(rows) or any(stamp(b['started'])<=stamp(a['ended']) for a,b in zip(rows,rows[1:])):raise ValueError('Duplicate or overlapping sessions; choose distinct recordings')
    history=[]
    for scope in sorted({s for r in rows for s in r['fault_scopes']}):
        states=[r['fault_scopes'].get(scope,{}).get('last') for r in rows]
        for code in sorted({c for s in states if s is not None for c in s}):
            timeline=['unknown' if s is None else 'present' if code in s else 'not observed' for s in states]
            seen=False;absent=False;returned=False
            for state in timeline:
                if state=='present':
                    if seen and absent:returned=True
                    seen=True;absent=False
                elif state=='not observed' and seen:absent=True
            history.append(dict(scope=scope,code=code,states=timeline,status_hex=[s.get(code) if s is not None else None for s in states],reappearance_observed=returned))
    for r in rows:r.pop('vehicle_tag')
    return dict(format='xc90-postdrive-1',sessions=rows,fault_history=history,note='Private recorded observations; same recorded VIN is not authentication. Last attempt per exact status mask; unknown is not absent. TCM positive-range values are provisional. Recorded voltage/state are not live authorization; No service operation is available. No charging performance judgment from stopped engine.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('reports',nargs='+');p.add_argument('--output',required=True);a=p.parse_args()
    try:
        r=compare(a.reports)
        with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False)
        print('Private comparison saved; %d sessions, %d fault histories.'%(len(r['sessions']),len(r['fault_history'])))
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
