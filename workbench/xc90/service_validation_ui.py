"""Review experimental operation evidence and link to actual maintenance jobs."""
import json, sqlite3
from contextlib import closing
from . import maintenance
from .knowledge import review_tables
from .service_validation import sri_report
from .service_bundle import review_input
from zipfile import BadZipFile

SCHEMA='''CREATE TABLE IF NOT EXISTS active_service_evidence (
 digest TEXT PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id),
 report TEXT NOT NULL);'''


def link_audit(dbpath,job_id,audit):
    r=review_input(audit)
    if 'armed' not in r['events']:raise ValueError('Only armed-operation evidence may be linked; preparation alone is not an operation')
    with closing(maintenance.db_open(dbpath)) as db,db:
        db.execute(SCHEMA)
        if not db.execute('SELECT 1 FROM maintenance_jobs WHERE id=?',(job_id,)).fetchone():raise ValueError('Select existing maintenance job')
        db.execute('INSERT INTO active_service_evidence VALUES (?,?,?)',(r['sha256'],job_id,json.dumps(r,allow_nan=False)))
    return r


def linked(dbpath):
    with review_tables(dbpath,"active_service_evidence") as db:
        if db is None:return []
        return [dict(job_id=j,report=json.loads(r)) for j,r in db.execute('SELECT job_id,report FROM active_service_evidence ORDER BY rowid DESC')]


def add_tab(tabs,path):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    from .investigation import load_imports
    from .service_evidence import write_report
    frame=ttk.Frame(tabs,padding=8);tabs.add(frame,text='Active evidence / DIM research')
    ttk.Label(frame,text='Private experimental audit review; DIM metadata only. Linking evidence never marks maintenance complete.',wraplength=850).pack(anchor='w')
    out=tk.Text(frame,wrap='word');out.pack(fill='both',expand=True,pady=6)
    selected=[None];current=[None]
    def display(r):current[0]=r;out.delete('1.0','end');out.insert('end',json.dumps(r,indent=2))
    def run(fn):
        try:fn()
        except (ValueError,OSError,TypeError,KeyError,sqlite3.Error,BadZipFile) as e:messagebox.showerror('Service evidence',str(e),parent=frame)
    def load():
        p=filedialog.askopenfilename(parent=frame,title='Private active service audit JSONL or evidence ZIP')
        if p:
            selected[0]=None;display(review_input(p));selected[0]=p
    def candidate():
        from .ecm_acceptance import review
        selected[0]=None
        p=filedialog.askopenfilename(parent=frame,title='Synthetic ECM candidate audit JSONL')
        if p:display(review(p))
    def recovery():
        from .service_recovery import review
        selected[0]=None
        paths=filedialog.askopenfilenames(parent=frame,title='Select private generic/ECM operation audit files')
        if paths:display(review(paths))
    def registry():
        from .service_interlock import status,default_path
        selected[0]=None
        display(status(default_path()))
    def link():
        if not selected[0]:raise ValueError('Review an audit first')
        jobs=maintenance.jobs(path);labels='\n'.join('%s | %s | %s'%(j['id'],j['status'],j['title']) for j in jobs[:40])
        j=simpledialog.askinteger('Link audit to job','Enter maintenance job ID:\n'+labels,parent=frame,minvalue=1)
        if j is not None and messagebox.askyesno('Link evidence','Link this observed operation outcome to the job without changing completion status?',parent=frame):display(link_audit(path,j,selected[0]))
    def dim():
        selected[0]=None;rows=[]
        for d,m,data in load_imports(path):
            r=sri_report(data,d)
            if r['fields']:rows.append(r)
        display({'archives':rows,'note':'All entries are offline research; no live SRI decoding/reset.'})
    def export():
        if current[0] is None:raise ValueError('Review evidence first')
        p=filedialog.asksaveasfilename(parent=frame,defaultextension='.json')
        if p:write_report(p,current[0])
    bar=ttk.Frame(frame);bar.pack(fill='x')
    for label,fn in [('Review audit / bundle',load),('ECM candidate (offline)',candidate),('Link to maintenance',link),('Linked history',lambda:display({'linked':linked(path)})),('DIM metadata',dim),('Export JSON',export)]:ttk.Button(bar,text=label,command=lambda f=fn:run(f)).pack(side='left',padx=2)
    recovery_bar=ttk.Frame(frame);recovery_bar.pack(fill='x',pady=4)
    for label,fn in [('Recovery review (offline)',recovery),('Local interlock status',registry)]:ttk.Button(recovery_bar,text=label,command=lambda f=fn:run(f)).pack(side='left',padx=2)
    return frame
