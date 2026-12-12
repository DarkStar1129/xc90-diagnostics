"""Claude scratch: Collector launch-equivalence matrix. usage: matrix.py old|new <collector dir> <fixtures dir> <out.json>"""
import sys, os, json, datetime as real_dt
mode,cdir,fx,out=sys.argv[1:5]
sys.path.insert(0,cdir);os.chdir(cdir)
import research_center as rc
from unittest import mock
FIXED=real_dt.datetime(2026,12,11,20,0,0)
class Clock(real_dt.datetime):
    @classmethod
    def now(cls,tz=None):return FIXED
rc.datetime.datetime=Clock
if mode=='new':
    import task_controller as tcm
    import task_groups as groups
from pathlib import Path
F=Path(fx);file1=str(F/'evidence one.zip');file2=str(F/'evidence two.json');d=str(F/'a folder');newout=str(F/'new dir with space'/'out put.json');existing=file2
TEXT_VALID={'term':'blower','profile':'','ids':'2015,1323','workshop':'12345','before_id':'1','after_id':'2','vcc':'VCC-123456','graphic':'','interval':'30','minutes':'10','session':'1','readout':'1','sql_readout':''}
def valid(task):
    fields=rc.TASKS[task][1];v={}
    for k,(label,kind,default) in fields.items():
        if kind=='file':v[k]=file1 if k=='source' else file2
        elif kind=='dir':v[k]=d
        elif kind=='multi':v[k]=file1+'|'+file2
        elif kind=='save':v[k]=newout
        elif kind=='bool':v[k]=default
        else:v[k]=TEXT_VALID.get(k,default)
    return v
cases=[]
for t in rc.TASKS:
    fields=rc.TASKS[t][1]
    cases.append((t,'defaults','nt',{k:s[2] for k,s in fields.items()}))
    cases.append((t,'valid spaces','nt',valid(t)))
    files=[k for k,s in fields.items() if s[1] in ('file','multi')]
    if files:
        v=valid(t);v[files[0]]=str(F/'missing file.zip');cases.append((t,'nonexistent path','nt',v))
    if 'output' in fields:
        v=valid(t);v['output']=existing;cases.append((t,'existing output','nt',v))
    if t in ('Live capture','VIDA SQL research','Service documents','Service title search','Extract referenced illustrations','Environment health'):
        cases.append((t,'posix refusal','posix',valid(t)))
S='VIDA SQL research'
for name,patch in [('powershell no consent',dict(backend='powershell',bypass=False)),('powershell consent',dict(backend='powershell',bypass=True)),('sqlcmd with bypass ticked',dict(backend='sqlcmd',bypass=True)),('remote server',dict(server='10.0.0.5')),('bad ids',dict(ids='abc'))]:
    v=valid(S);v.update(patch);cases.append((S,name,'nt',v))
for t,name,patch in [('Live capture','interval low',dict(interval='5')),('Live capture','minutes high',dict(minutes='999')),('Live capture','non-numeric',dict(interval='x')),
    ('Service documents','bad vcc',dict(vcc='ABC')),('Service documents','13 refs',dict(vcc=','.join('VCC-%d'%i for i in range(13)))),('Service documents','bad profile',dict(profile='xyz')),('Service documents','good profile',dict(profile='0123456789abcdef')),
    ('VIDA readout comparison','non-numeric id',dict(before_id='a')),('Guided measurement worksheet','bad workshop',dict(workshop='')),('Guided measurement worksheet','bad module',dict(module='XXX')),
    ('Service operation plan','bad operation',dict(operation='Immobilizer')),('Volvo fault coverage','session 0',dict(session='0')),('SQL-backed diagnostic intelligence','bad sql readout',dict(sql_readout='-1')),('SQL-backed diagnostic intelligence','sql readout',dict(sql_readout='42')),
    ('Service title search','empty term',dict(term='')),('Environment health','default output name',dict(output='')),('Sharing summary','default output name',dict(output='')),('Coverage review','17 archives',dict(archives='|'.join([file1]*17))),('Build unified session','5 recordings',dict(recordings='|'.join([file2]*5)))]:
    if t in rc.TASKS:
        v=valid(t);v.update(patch);cases.append((t,name,'nt',v))
def old(t,values,osn):
    if t=='VIDA SQL research':rc.validate_sql_launch(values)
    cmd=rc.build_args(t,values)
    if t in ('Live capture','VIDA SQL research','Service documents','Service title search','Extract referenced illustrations','Environment health') and osn!='nt':raise ValueError('This operation requires the Windows diagnostic machine')
    conf=[]
    if t in ('VIDA SQL research','Service documents','Service title search','Extract referenced illustrations'):conf.append('sql_private')
    if '--allow-bundled-script' in cmd:conf.append('powershell_bypass')
    parent=str(Path(cmd[cmd.index('--output')+1]).parent) if 'output' in rc.TASKS[t][1] and '--output' in cmd else None
    return cmd,conf,parent
def new(t,values,osn):
    p=tcm.plan_launch(t,values,osn);return list(p.command),list(p.confirmations),p.output_parent
res=[]
for t,name,osn,values in cases:
    try:
        cmd,conf,parent=(old if mode=='old' else new)(t,values,osn)
        cmd=[c.replace(cdir,'<ROOT>') for c in cmd]
        res.append(dict(task=t,case=name,os=osn,ok=True,cmd=cmd,conf=conf,parent=parent))
    except Exception as e:
        res.append(dict(task=t,case=name,os=osn,ok=False,error=type(e).__name__+': '+str(e).replace(cdir,'<ROOT>')))
# outcomes / extensions / selection
if mode=='new':
    ext={t:tcm.save_extension(t) for t in rc.TASKS}
    outc=[tcm.outcome(k,v).__dict__ for k,v in [('done',0),('done',2),('done',1),('done',-9),('error','boom')]]
    sel={g:list(groups.tasks_for(g,rc.TASKS)) for g in groups.names()}
else:
    ext=None;outc=None;sel=None
json.dump(dict(cases=res,ext=ext,outcome=outc,sel=sel),open(out,'w'),indent=1)
print(mode,len(res),'cases',sum(r['ok'] for r in res),'built',sum(not r['ok'] for r in res),'refused')
