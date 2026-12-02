"""Offline navigation, module research and read-only CAN log inventory."""
import re, json, sqlite3
from pathlib import Path
from decimal import Decimal
from collections import defaultdict
from contextlib import closing
from .knowledge import connect, open_review, has_table
from .network_explorer import MODULES

TOPICS={'ECM':'engine','TCM':'transmission','BCM':'brake','DEM':'differential','SAS':'steering','CEM':'central electronic','CCM':'blower','REM':'rear electronic','UEM':'siren','DIM':'instrument','PDM':'passenger door','DDM':'driver door','PSM':'seat','SRS':'restraint','IAM':'audio','AUD':'loudspeaker','ICM':'infotainment','MMM':'multimedia'}
PROFILE={'format':'xc90-offline-profile-1','name':'2007 Volvo XC90 3.2 AWD','platform':'P2','engine':'B6324S','transmission':'TF-80SC','model_year':2007,'modules':[{'name':n,'label':l,'conceptual_group':g,'reference_addresses':a.split()} for n,l,g,a in MODULES],'usage':'Offline reference only; not an executable transport profile or factory wiring diagram.'}

def export_profile(path):
    with open(path,'x',encoding='utf-8') as f:json.dump(PROFILE,f,indent=2)

def module_matches(rows,module):
    if module not in TOPICS:raise ValueError('Unknown module')
    return [r for r in rows if module in r['modules']]

def preference(path,value=None):
    if value is None:
        if not Path(path).exists():return 'Light'
        with closing(open_review(path)) as db:
            if not has_table(db,'integrated_settings'):return 'Light'
            row=db.execute('SELECT value FROM integrated_settings WHERE key=?',('theme',)).fetchone()
            return row[0] if row and row[0] in ('Light','Dark') else 'Light'
    if value not in ('Light','Dark'):raise ValueError('Unknown theme')
    with closing(connect(path)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS integrated_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        if value is not None:
            if value not in ('Light','Dark'):raise ValueError('Unknown theme')
            db.execute('INSERT OR REPLACE INTO integrated_settings VALUES (?,?)',('theme',value))
        row=db.execute('SELECT value FROM integrated_settings WHERE key=?',('theme',)).fetchone()
        return row[0] if row and row[0] in ('Light','Dark') else 'Light'

# Classic candump -L records only. No transmission, no conversion to replay requests.
LINE=re.compile(r'^\((\d{1,12}(?:\.\d{1,9})?)\)\s+([A-Za-z0-9_.:-]{1,32})\s+([0-9A-Fa-f]{3}|[0-9A-Fa-f]{8})#([0-9A-Fa-f]{0,16})$')
def can_inventory(path):
    p=Path(path)
    if p.stat().st_size>32*1024*1024:raise ValueError('CAN log exceeds 32 MiB')
    groups=defaultdict(lambda:[0,None,None,0]);rejected=0;total=0;previous={};backwards=0
    with p.open(encoding='utf-8-sig',errors='replace') as f:
        for line in f:
            if not line.strip():continue
            m=LINE.fullmatch(line.strip());total+=1
            if total>500000:raise ValueError('CAN log exceeds 500,000 records')
            if not m:rejected+=1;continue
            stamp,iface,cid,payload=m.groups();n=int(cid,16)
            if len(payload)%2 or n>(0x7ff if len(cid)==3 else 0x1fffffff):rejected+=1;continue
            t=Decimal(stamp);key=(iface,cid.upper());r=groups[key]
            if len(groups)>8192:raise ValueError('Too many CAN identifiers')
            if iface in previous and t<previous[iface]:backwards+=1
            previous[iface]=t;r[0]+=1;r[1]=t if r[1] is None else min(r[1],t);r[2]=t if r[2] is None else max(r[2],t);r[3]+=len(payload)//2
    return {'records':total,'rejected':rejected,'clock_reversals':backwards,'identifiers':[{'interface':k[0],'id':k[1],'frames':v[0],'first':str(v[1]),'last':str(v[2]),'bytes':v[3]} for k,v in sorted(groups.items())]}

def apply_theme(root,name):
    import tkinter as tk
    from tkinter import ttk
    dark=name=='Dark';bg='#202832' if dark else '#f3f5f7';fg='#e7edf4' if dark else '#182838';field='#111923' if dark else '#ffffff';accent='#315a75' if dark else '#cde4f5'
    s=ttk.Style(root)
    if 'clam' in s.theme_names():s.theme_use('clam')
    s.configure('.',background=bg,foreground=fg,fieldbackground=field)
    for key in ('TFrame','TLabel','TCheckbutton','TRadiobutton','TNotebook','TLabelframe','TLabelframe.Label','TButton','TNotebook.Tab','Treeview.Heading'):
        s.configure(key,background=bg,foreground=fg)
    s.configure('Treeview',background=field,fieldbackground=field,foreground=fg)
    s.configure('TEntry',fieldbackground=field,foreground=fg);s.configure('TCombobox',fieldbackground=field,foreground=fg)
    s.map('TCombobox',fieldbackground=[('readonly',field)],foreground=[('readonly',fg)])
    s.map('Treeview',background=[('selected',accent)],foreground=[('selected',fg)])
    s.map('TButton',background=[('active',accent)],foreground=[('disabled','#82909e')]);s.map('TNotebook.Tab',background=[('selected',accent)])
    for cls in ('Text','Listbox','Entry'):
        root.option_add('*'+cls+'.background',field);root.option_add('*'+cls+'.foreground',fg);root.option_add('*'+cls+'.selectBackground',accent);root.option_add('*'+cls+'.selectForeground',fg);root.option_add('*'+cls+'.insertBackground',fg)
    def walk(w):
        if isinstance(w,(tk.Text,tk.Listbox,tk.Entry)):
            try:w.configure(background=field,foreground=fg,selectbackground=accent,selectforeground=fg)
            except tk.TclError:pass
        if isinstance(w,(tk.Tk,tk.Toplevel)):w.configure(background=bg)
        for c in w.winfo_children():walk(c)
    walk(root)

def open_can(root):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from .workspace_ui import table
    win=tk.Toplevel(root);win.title('Offline CAN inventory');win.geometry('850x530')
    ttk.Label(win,text='Classic candump -L text only. No payloads displayed, no signal inference or vehicle I/O.').pack(anchor='w',padx=8,pady=8)
    status=tk.StringVar(value='Choose a saved capture');ttk.Label(win,textvariable=status).pack(anchor='w',padx=8)
    tree=table(win,('Interface','CAN ID','Frames','First timestamp','Last timestamp','Bytes'),(90,100,90,170,170,90))
    def load():
        p=filedialog.askopenfilename(parent=win)
        if not p:return
        try:r=can_inventory(p)
        except (OSError,ValueError) as e:messagebox.showerror('Capture refused',str(e),parent=win);return
        tree.delete(*tree.get_children());status.set('%d records; %d unsupported/malformed; %d clock reversals'%(r['records'],r['rejected'],r['clock_reversals']))
        for x in r['identifiers']:tree.insert('','end',values=tuple(x[k] for k in ('interface','id','frames','first','last','bytes')))
    ttk.Button(win,text='Open saved candump log',command=load).pack(anchor='w',padx=8,pady=8);return win

def open_hub(app,path):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from . import maintenance,reliability
    from .workspace_ui import table
    root=app.root;win=tk.Toplevel(root);win.title('XC90 | Integrated workspace');win.geometry('940x630');win.minsize(760,500)
    ttk.Label(win,text='XC90  /  INTEGRATED WORKSPACE',font=('Segoe UI',17,'bold')).pack(anchor='w',padx=12,pady=(12,2))
    ttk.Label(win,text='Offline research • 2007 XC90 3.2 AWD • existing live diagnostics remain separate').pack(anchor='w',padx=12)
    def guard(fn):
        def go():
            if app.connected or app.busy or app.closing:messagebox.showinfo('Disconnect first','Finish the active diagnostic session first.',parent=win);return
            try:fn()
            except (OSError,ValueError,sqlite3.Error) as e:messagebox.showerror('Workspace',str(e),parent=win)
        return go
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=12,pady=10)
    nav=ttk.Frame(tabs,padding=10);repair=ttk.Frame(tabs,padding=10);tabs.add(nav,text='Diagnostic resources');tabs.add(repair,text='Repair dashboard')
    actions=[('Network explorer',app.network_open),('Measurement library',app.workspace_open),('Fault investigation',app.investigation_open),('Service catalog',app.service_open),('Private service library',app.service_library_open),('Recorded dashboards',app.events_open),('Transport laboratory',app.simulation_open),('Maintenance center',app.maintenance_open),('Reliability / analytics',app.reliability_open),('Import SQL archive',app.vida_db_open),('CAN capture inventory',lambda:open_can(win))]
    def profile():
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json',initialfile='xc90-reference-profile.json')
        if p:export_profile(p)
    from .transport_health import open_review
    actions.append(('Transport / unified sessions',lambda:open_review(win)))
    from .sql_intelligence import open_intelligence
    actions.append(('Volvo SQL intelligence',lambda:open_intelligence(win,path)))
    from .manufacturer import open_dashboards
    actions.append(('Manufacturer dashboards / validation',lambda:open_dashboards(win,path)))
    from .validation_lab import open_lab
    actions.append(('Definition / service validation lab',lambda:open_lab(win,path)))
    from .service_operations import open_service
    actions.append(('Service functions / maintenance reset log',lambda:open_service(win,path)))
    from .recorded_body_ui import open_body
    actions.append(('Recorded REM / DIM',lambda:open_body(win)))
    from .postdrive_ui import open_postdrive
    actions.append(('Post-drive / service readiness',lambda:open_postdrive(win,path)))
    actions.append(('Export offline reference profile',profile))
    for i,(label,fn) in enumerate(actions):ttk.Button(nav,text=label,command=guard(fn)).grid(row=i//3,column=i%3,sticky='ew',padx=5,pady=8)
    for i in range(3):nav.columnconfigure(i,weight=1)
    tree=table(repair,('Job','System','Status','Evidence','Recordings','Parts'),(240,100,100,75,80,70));info=tk.StringVar();ttk.Label(repair,textvariable=info,wraplength=850).pack(anchor='w')
    def refresh():
        tree.delete(*tree.get_children());parts=reliability.parts(path)
        for j in maintenance.jobs(path):tree.insert('','end',iid=str(j['id']),values=(j['title'],j['system'],j['status'],len(maintenance.links(path,j['id'])),len(reliability.associations(path,j['id'])),sum(p['job_id']==j['id'] for p in parts)))
        info.set('Counts are manually linked evidence, not proof of repair success.')
    def details(*_):
        if not tree.selection():return
        i=int(tree.selection()[0]);j=next((j for j in maintenance.jobs(path) if j['id']==i),None)
        if j:info.set(j['title']+' | '+str(j['notes'])[:600])
    tree.bind('<<TreeviewSelect>>',details);bar=ttk.Frame(repair);bar.pack(fill='x');ttk.Button(bar,text='Refresh',command=guard(refresh)).pack(side='left');ttk.Button(bar,text='Edit maintenance',command=guard(app.maintenance_open)).pack(side='left');ttk.Button(bar,text='Repair comparisons / parts',command=guard(app.reliability_open)).pack(side='left');refresh();return win
