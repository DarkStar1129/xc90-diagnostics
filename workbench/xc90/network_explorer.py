"""Historical module network explorer: evidence, not a live topology scan."""
import json
import sqlite3
from contextlib import closing
from .knowledge import connect,seed
# Conceptual display groups. Unknown/mixed wiring kept separate; not a factory diagram.
MODULES=(('ECM','Engine control','Powertrain','10'),('TCM','Transmission','Powertrain','18'),('BCM','Brake control','Powertrain','01'),('DEM','AWD / Haldex','Powertrain','1A'),('SAS','Steering angle','Powertrain','32'),('CEM','Central electronics','Gateway','40 50'),('CCM','Climate control','Body / cabin','29'),('REM','Rear electronics','Body / cabin','46'),('UEM','Upper electronics','Body / cabin','47'),('DIM','Instrument cluster','Body / cabin','51'),('PDM','Passenger door','Body / cabin','45'),('DDM','Driver door','Body / cabin',''),('PSM','Power seat','Body / cabin','2E'),('SRS','Restraints','Other / unverified grouping','58'),('IAM','Integrated audio','Other / unverified grouping','75'),('AUD','Audio','Other / unverified grouping',''),('ICM','Infotainment control','Other / unverified grouping','54'),('MMM','Multimedia','Other / unverified grouping','66'))

def snapshots(path):
    with closing(connect(path)) as db:
        seed(db)
        return [json.loads(r[0]) for r in db.execute('SELECT evidence FROM sessions ORDER BY started,digest')]

def module_rows(data):
    result=[]
    for name,label,group,addresses in MODULES:
        params=[p for p in data.get('parameters',[]) if p['module']==name]
        targets=set(addresses.split())|{p['ecu'] for p in params}
        identities={t:data.get('identities',{}).get(t,[]) for t in sorted(targets) if data.get('identities',{}).get(t)}
        faults=[name+'-'+str(d[1]) for d in data.get('dtcs',[]) if len(d)>=2 and d[0]==name]
        # Positive ordinary observations and identification are not claims of current availability.
        state='Fault reported' if faults else 'Identity observed' if identities else 'Parameter replies observed' if params else 'Not established'
        warnings=[(p,n) for p,n in data.get('mismatches',{}).items() if any(p in parts for parts in identities.values())]
        result.append(dict(module=name,label=label,group=group,targets=sorted(targets),identities=identities,parameters=params,faults=faults,state=state,warnings=warnings))
    return result

def detail(row):
    lines=[row['module']+' — '+row['label'],row['state']+' in selected historical snapshot','Conceptual grouping: '+row['group'],'Reference/observed logical targets: '+(', '.join(row['targets']) or 'Not established'),'Diagnostic identities: '+(str(row['identities']) if row['identities'] else 'Not available in this snapshot'),'Fault codes reported: '+(', '.join(row['faults']) or 'None in selected evidence; not proof of no fault'),'Variant warnings: '+(str(row['warnings']) if row['warnings'] else 'None associated with this identity in selected evidence'),'%d observed parameter keys'%len(row['parameters']),'']
    lines.extend('%s / %s | %s replies | source lines %s–%s'%(p['ecu'],p['request'],p['count'],p['first_line'],p['last_line']) for p in row['parameters'])
    return '\n'.join(lines)

def open_network(parent,path):
    import tkinter as tk
    from tkinter import ttk,messagebox
    try: data=snapshots(path)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as e:messagebox.showerror('Network explorer',str(e));return
    win=tk.Toplevel(parent);win.title('XC90 Network explorer — historical only');win.geometry('960x650')
    ttk.Label(win,text='HISTORICAL EVIDENCE ONLY — conceptual module groups, not a factory wiring diagram or current scan.').pack(anchor='w',padx=10,pady=8)
    labels=['%s | %s'%(d.get('source','Unknown'),d.get('session_sha256','')[:10]) for d in data]
    combo=ttk.Combobox(win,values=labels,state='readonly');combo.pack(fill='x',padx=10);combo.current(len(labels)-1)
    note=tk.StringVar();ttk.Label(win,textvariable=note,wraplength=910).pack(anchor='w',padx=10,pady=4)
    body=ttk.Panedwindow(win,orient='horizontal');body.pack(fill='both',expand=True,padx=10,pady=5)
    left=ttk.Frame(body);right=ttk.Frame(body);body.add(left,weight=3);body.add(right,weight=2)
    canvas=tk.Canvas(left,width=510,height=440,bg='#17212b',highlightthickness=0);canvas.pack(fill='both',expand=True)
    txt=tk.Text(right,wrap='word',width=40);scroll=ttk.Scrollbar(right,command=txt.yview);txt.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');txt.pack(fill='both',expand=True)
    chosen=['CEM']; colors={'Fault reported':'#b66a29','Identity observed':'#387c95','Parameter replies observed':'#387c95','Not established':'#56616b'}
    def draw(*_):
        d=data[combo.current()];rows=module_rows(d);note.set(('PARTIAL / HEADERLESS — ' if d.get('partial') else '')+str(d.get('conditions','Conditions unavailable')))
        canvas.delete('all');w=max(canvas.winfo_width(),510);h=max(canvas.winfo_height(),440)
        groups=('Powertrain','Gateway','Body / cabin','Other / unverified grouping'); y=12
        for group in groups:
            subset=[r for r in rows if r['group']==group];canvas.create_text(12,y,anchor='nw',text=group,fill='#cbd5e1',font=('TkDefaultFont',10,'bold'));y+=25
            if group in ('Powertrain','Body / cabin'):
                canvas.create_line(12,y-5,w-12,y-5,fill='#3a9cb0',width=3)
            cols=5 if group=='Powertrain' else 4
            for i,r in enumerate(subset):
                x=12+(i%cols)*(w-24)/cols; yy=y+(i//cols)*44;tag='mod_'+r['module'];width=(w-24)/cols-7
                if group in ('Powertrain','Body / cabin') and i<cols:canvas.create_line(x+width/2,y-5,x+width/2,yy,fill='#3a9cb0',width=2)
                canvas.create_rectangle(x,yy,x+width,yy+34,fill=colors[r['state']],outline='#ffffff' if chosen[0]==r['module'] else '#17212b',width=2,tags=(tag,));canvas.create_text(x+width/2,yy+17,text=r['module'],fill='white',font=('TkDefaultFont',11,'bold'),tags=(tag,))
                canvas.tag_bind(tag,'<Button-1>',lambda e,m=r['module']:select(m))
            y+=((len(subset)+cols-1)//cols)*44+12
        canvas.create_text(12,y,anchor='nw',text='Orange: fault reported   Blue: observed   Gray: not established',fill='#cbd5e1',width=w-24)
        r=next(r for r in rows if r['module']==chosen[0]);txt.configure(state='normal');txt.delete('1.0','end');txt.insert('1.0',detail(r));txt.configure(state='disabled')
    def select(m):chosen[0]=m;draw()
    def investigate():
        from .investigation import open_investigation
        open_investigation(win,path,chosen[0])
    def measurements():
        from .workspace_ui import open_workspace
        open_workspace(win,path,chosen[0])
    def sql_identity():
        from .sql_intelligence import open_intelligence
        open_intelligence(win,path,chosen[0])
    def documents(private=False):
        from .integrated import TOPICS
        from .service_catalog import open_catalog
        from .service_library import open_library
        (open_library if private else open_catalog)(win,path,TOPICS[chosen[0]])
    bar=ttk.Frame(win);bar.pack(fill='x',padx=10,pady=6)
    for label,fn in [('SQL identities',sql_identity),('SQL fault history',investigate),('Module measurements',measurements),('Search service catalog',documents),('Search private library',lambda:documents(True))]:
        ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
    ttk.Label(win,text='Measurements use module association; service searches are editable topic hints, not verified applicability.').pack(anchor='w',padx=10)
    combo.bind('<<ComboboxSelected>>',draw);canvas.bind('<Configure>',draw);draw()
    return win
