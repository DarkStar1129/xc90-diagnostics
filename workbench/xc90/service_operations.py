"""Local service operation audit and simulated operations; never calls a vehicle transport."""
import datetime as dt, json, sqlite3
from contextlib import closing
from . import maintenance
from .knowledge import review_tables
from .service_evidence import OPERATIONS, compare_recordings, write_report

SCHEMA='''CREATE TABLE IF NOT EXISTS service_operation_log (
 id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id),
 operation TEXT NOT NULL, mode TEXT NOT NULL, recorded_utc TEXT NOT NULL,
 evidence TEXT NOT NULL);'''

def db_open(path):
    db=maintenance.db_open(path)
    try:db.executescript(SCHEMA);return db
    except Exception:db.close();raise

def simulate(operation,confirmed=False):
    if operation not in (OPERATIONS[0],OPERATIONS[2]):raise ValueError('No simulator for this operation')
    if confirmed is not True:raise ValueError('Explicit simulation confirmation required')
    if operation==OPERATIONS[0]:
        before={'stored':['P0300'],'pending':['P0300'],'permanent':['P0300'],'readiness':'complete'}
        after={'stored':[],'pending':[],'permanent':['P0300'],'readiness':'not complete'}
    else:
        before={'reminder':'due','elapsed_miles':7500,'elapsed_days':365};after={'reminder':'not due','elapsed_miles':0,'elapsed_days':0}
    return {'mode':'SIMULATION ONLY','operation':operation,'before':before,'after':after,'note':'Synthetic demonstration, not a Volvo ECU model, actual interval, or live command.'}

def record_external(path,job_id,operation,method,before,after,notes,confirmed=False,comparison=None,next_due_date='',next_due_miles=''):
    if operation not in OPERATIONS:raise ValueError('Unknown operation')
    if confirmed is not True:raise ValueError('Confirm this is a user-reported external operation, not a Workbench reset')
    if method not in ('VIDA','Instrument cluster','Qualified technician','Other supported tool'):raise ValueError('Select actual external method')
    if method=='Instrument cluster' and operation!=OPERATIONS[2]:raise ValueError('Instrument cluster method only for reminder reset')
    for v in (before,after,notes):
        if not isinstance(v,str) or len(v)>4000:raise ValueError('Observation exceeds 4000 characters')
    if not before.strip() or not after.strip():raise ValueError('Explicit before and after observations required; state unknown if unavailable')
    if comparison is not None and (operation!=OPERATIONS[0] or comparison.get('format')!='xc90-service-evidence-1'):raise ValueError('Generic DTC comparison only')
    due_date=maintenance.date_value(next_due_date);due_miles=maintenance.miles(next_due_miles)
    if (due_date or due_miles is not None) and operation!=OPERATIONS[2]:raise ValueError('Next reminder only for service reminder workflow')
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    evidence={'method':method,'before':before,'after':after,'notes':notes,'comparison':comparison,'next_job_id':None,'note':'User-reported external operation; Workbench did not execute or independently verify it.'}
    with closing(db_open(path)) as db,db:
        job=db.execute('SELECT title,system,status,service_date,mileage FROM maintenance_jobs WHERE id=?',(job_id,)).fetchone()
        if not job:raise ValueError('Select an existing maintenance job')
        if operation==OPERATIONS[2] and (job[2]!='Completed' or not job[3]):raise ValueError('Complete and date the actual maintenance job first; a reminder reset is not maintenance')
        if due_date or due_miles is not None:
            if due_date and due_date<=job[3]:raise ValueError('Next service date must follow completed service date')
            if due_miles is not None and (job[4] is None or due_miles<=job[4]):raise ValueError('Next mileage must exceed known completed service mileage')
            # One next-service job per completed maintenance job, even if another reset is logged.
            if any(json.loads(r[0]).get('next_job_id') is not None for r in db.execute('SELECT evidence FROM service_operation_log WHERE job_id=?',(job_id,))):raise ValueError('Next service already scheduled from this job; edit the existing planned job')
            evidence['next_job_id']=db.execute('INSERT INTO maintenance_jobs(title,system,status,service_date,mileage,cost_cents,due_date,due_mileage,parts,notes,updated) VALUES (?,?,?,?,?,?,?,?,?,?,?)',('Next service: '+job[0][:186],job[1],'Planned',None,None,None,due_date,due_miles,'','User-selected schedule; linked to completed job '+str(job_id)+'. Not a factory interval.',now)).lastrowid
        return db.execute('INSERT INTO service_operation_log(job_id,operation,mode,recorded_utc,evidence) VALUES (?,?,?,?,?)',(job_id,operation,'External / user reported',now,json.dumps(evidence,allow_nan=False))).lastrowid

def history(path):
    with review_tables(path,"service_operation_log") as db:
        if db is None:return []
        return [dict(id=i,job_id=j,operation=o,mode=m,recorded_utc=t,evidence=json.loads(e)) for i,j,o,m,t,e in db.execute('SELECT id,job_id,operation,mode,recorded_utc,evidence FROM service_operation_log ORDER BY id DESC')]

def open_service(root,path):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from .service_evidence import procedure_candidates
    from .investigation import load_imports
    from .maintenance_ui import open_center as open_maintenance
    win=tk.Toplevel(root);win.title('XC90 | Service functions (offline)');win.geometry('950x720');win.minsize(730,580)
    ttk.Label(win,text='No ECU writes: simulate DTC/SRI operations or log an externally performed service operation.',wraplength=900).pack(anchor='w',padx=8,pady=6)
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=8,pady=6)
    form=ttk.Frame(tabs,padding=8);lab=ttk.Frame(tabs,padding=8);hist=ttk.Frame(tabs,padding=8)
    for frame,label in ((form,'Maintenance / reset record'),(lab,'Simulation / procedure research'),(hist,'Operation history')):tabs.add(frame,text=label)
    form.columnconfigure(1,weight=1);jobs=[];comparison=[None]
    fields={}
    def entry(parent,row,key,label,choices=None):
        ttk.Label(parent,text=label).grid(row=row,column=0,sticky='w',pady=3)
        v=tk.StringVar();fields[key]=v
        w=ttk.Combobox(parent,textvariable=v,values=choices,state='readonly') if choices else ttk.Entry(parent,textvariable=v)
        w.grid(row=row,column=1,sticky='ew',padx=4,pady=3);return w
    jobbox=entry(form,0,'job','Maintenance job',('None',))
    def refresh_jobs():
        jobs[:]=maintenance.jobs(path);jobbox['values']=[str(j['id'])+' | '+j['status']+' | '+j['title'] for j in jobs];jobbox.set('')
    refresh_jobs();ttk.Button(form,text='Refresh jobs',command=refresh_jobs).grid(row=0,column=2)
    entry(form,1,'operation','Operation',OPERATIONS).current(2)
    entry(form,2,'method','External method',('VIDA','Instrument cluster','Qualified technician','Other supported tool')).current(0)
    for i,k,label in [(3,'before','Before observation'),(4,'after','After observation'),(5,'notes','Conditions / notes'),(6,'date','Next due date (optional)'),(7,'miles','Next due mileage (optional)')]:entry(form,i,k,label)
    ttk.Label(form,text='Enter your own next-service date/mileage; no factory interval is assumed. The completed job is never edited.',wraplength=850).grid(row=8,column=0,columnspan=3,sticky='w',pady=8)
    status=tk.StringVar(value='No recording comparison attached');ttk.Label(form,textvariable=status,wraplength=850).grid(row=9,column=0,columnspan=3,sticky='w')
    def attach():
        a=filedialog.askopenfilename(parent=win,title='Before Workbench JSON');b=filedialog.askopenfilename(parent=win,title='After Workbench JSON') if a else ''
        if not b:return
        comparison[0]=None;status.set('No recording comparison attached')
        try:comparison[0]=compare_recordings(a,b);status.set('Generic fault comparison attached; not proof of reset')
        except (ValueError,OSError,TypeError,KeyError) as e:messagebox.showerror('Evidence rejected',str(e),parent=win)
    def save():
        if jobbox.current()<0:messagebox.showerror('Select job','Choose an existing maintenance job',parent=win);return
        if not messagebox.askyesno('External operation','Confirm you are recording an operation actually performed outside Workbench. No vehicle command will be sent.',parent=win):return
        try:
            j=record_external(path,jobs[jobbox.current()]['id'],fields['operation'].get(),fields['method'].get(),fields['before'].get(),fields['after'].get(),fields['notes'].get(),True,comparison[0],fields['date'].get(),fields['miles'].get());comparison[0]=None;status.set('Saved operation '+str(j));refresh_jobs();refresh_history()
            for k in ('before','after','notes','date','miles'):fields[k].set('')
        except (ValueError,OSError,sqlite3.Error) as e:messagebox.showerror('Not saved',str(e),parent=win)
    ttk.Button(form,text='Attach before/after generic fault JSONs',command=attach).grid(row=10,column=1,sticky='w',pady=6)
    ttk.Button(form,text='Save external operation / optional next service',command=save).grid(row=11,column=1,sticky='w',pady=6)
    ttk.Button(form,text='Open maintenance center',command=lambda:open_maintenance(win,path)).grid(row=12,column=1,sticky='w',pady=6)
    op=ttk.Combobox(lab,values=OPERATIONS,state='readonly');op.pack(fill='x');op.current(2)
    out=tk.Text(lab,wrap='word');out.pack(fill='both',expand=True,pady=6)
    def display(data):out.delete('1.0','end');out.insert('end',json.dumps(data,indent=2))
    def sim():
        try:
            if messagebox.askyesno('Simulation only','Run an in-memory synthetic example? No vehicle connection.',parent=win):display(simulate(op.get(),True))
        except ValueError as e:messagebox.showerror('Simulation',str(e),parent=win)
    def procedures():
        rows=[]
        for digest,manifest,data in load_imports(path):
            rows.extend(dict(r,source=digest) for r in procedure_candidates(data,op.get()))
        display({'note':'Candidate catalog references; review exact applicability and actual document before service.','documents':rows})
    ttk.Button(lab,text='Run simulated operation',command=sim).pack(side='left');ttk.Button(lab,text='Find VIDA procedure references',command=procedures).pack(side='left')
    ht=tk.Text(hist,wrap='word');ht.pack(fill='both',expand=True)
    def refresh_history():ht.delete('1.0','end');ht.insert('end',json.dumps(history(path),indent=2))
    def export():
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json')
        if p:
            try:write_report(p,{'format':'xc90-service-operation-history-1','operations':history(path)})
            except (ValueError,OSError) as e:messagebox.showerror('Export',str(e),parent=win)
    ttk.Button(hist,text='Refresh history',command=refresh_history).pack(side='left');ttk.Button(hist,text='Export private history',command=export).pack(side='left');refresh_history()
    from .service_validation_ui import add_tab
    add_tab(tabs,path)
    from .external_service import add_tab as external_tab
    external_tab(tabs,path)
    return win
