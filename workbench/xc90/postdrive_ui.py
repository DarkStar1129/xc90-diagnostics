"""Offline charging / fault recurrence review and explicitly linked maintenance evidence."""
import hashlib,json,sqlite3,zipfile
from contextlib import closing
from pathlib import Path
from . import postdrive,maintenance
from .knowledge import review_tables
from .export_association import inspect

SCHEMA='''CREATE TABLE IF NOT EXISTS postdrive_links (
 job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id), digest TEXT NOT NULL,
 report TEXT NOT NULL, PRIMARY KEY(job_id,digest));'''

def link(path,job,paths,reviewed,confirmed=False):
    if confirmed is not True:raise ValueError('Confirm maintenance association')
    report=postdrive.compare(paths)
    if report!=reviewed:raise ValueError('Evidence changed; review again')
    raw=json.dumps(report,sort_keys=True,allow_nan=False);digest=hashlib.sha256(raw.encode()).hexdigest()
    with closing(maintenance.db_open(path)) as db,db:
        if not db.execute('SELECT 1 FROM maintenance_jobs WHERE id=?',(job,)).fetchone():raise ValueError('Unknown maintenance job')
        db.execute(SCHEMA);db.execute('INSERT INTO postdrive_links VALUES (?,?,?)',(job,digest,raw))

def history(path):
    with review_tables(path,'postdrive_links') as db:
        return [] if db is None else [{'job_id':j,'digest':d,'report':json.loads(r)} for j,d,r in db.execute('SELECT job_id,digest,report FROM postdrive_links ORDER BY rowid DESC')]

def render(r):
    lines=['RECORDED SESSION COMPARISON — not live authorization','']
    for s in r['sessions']:
        lines.append(s['started']+' | Workbench '+s['version'])
        for k,v in s['measurements'].items():lines.append('  %s: %s %s (range %s–%s; n=%d)'%(v['name'],v['last'],v['unit'],v['minimum'],v['maximum'],v['count']))
        for k,label in [('adapter_voltage','Adapter V'),('tcm_temperature_c','TCM temperature °C (provisional)'),('tcm_supply_v','TCM supply V (provisional)')]:
            v=s[k];lines.append('  '+label+': '+('%s (range %s–%s; n=%d)'%(v['last'],v['minimum'],v['maximum'],v['count']) if v else 'Unknown'))
        lines.append('  Recorded preflight blockers: '+('; '.join(s['recorded_preflight_blockers']) or 'None detected in recording; live gate remains closed'))
        lines.append('')
    lines.append('FAULT HISTORY (exact module / status mask)')
    for h in r['fault_history']:lines.append('%s %s: %s%s'%(h['scope'],h['code'],' → '.join(h['states']),' | reappearance observed' if h['reappearance_observed'] else ''))
    lines.extend(['',r['note']]);return '\n'.join(lines)

def open_postdrive(root,path):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    win=tk.Toplevel(root);win.title('XC90 | Post-drive / service readiness');win.geometry('940x660');win.minsize(730,450)
    ttk.Label(win,text='Offline recorded comparisons only. ECM candidate disabled. UEM and unobserved scopes remain unknown.',wraplength=880).pack(anchor='w',padx=10,pady=8)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=10);out=tk.Text(win,wrap='word');out.pack(fill='both',expand=True,padx=10,pady=8);out.configure(state='disabled');state=[None,None]
    def show(text):out.configure(state='normal');out.delete('1.0','end');out.insert('end',text);out.configure(state='disabled')
    def safe(fn):
        def go():
            try:fn()
            except (ValueError,OSError,KeyError,TypeError,AttributeError,sqlite3.Error,zipfile.BadZipFile) as e:messagebox.showerror('Recorded evidence',str(e),parent=win)
        return go
    def choose():
        paths=filedialog.askopenfilenames(parent=win,filetypes=[('Workbench reports','*.json')]);
        if paths:state[:]=[None,None];r=postdrive.compare(paths);state[:]=[paths,r];show(render(r))
    def save():
        if state[1] is None:raise ValueError('Review reports first')
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json')
        if p:
            with open(p,'x',encoding='utf-8') as f:json.dump(state[1],f,indent=2,allow_nan=False)
    def attach():
        if state[1] is None:raise ValueError('Review reports first')
        jobs=maintenance.jobs(path)
        if not jobs:raise ValueError('Create a maintenance job first')
        job=simpledialog.askinteger('Maintenance job','Select existing job ID:\n'+'\n'.join('%s: %s'%(j['id'],j['title']) for j in jobs[:30]),parent=win)
        if job is not None and messagebox.askyesno('Associate','Link reviewed observations without changing job completion?',parent=win):link(path,job,state[0],state[1],True);messagebox.showinfo('Saved','Evidence linked; original job unchanged.',parent=win)
    def linked():state[:]=[None,None];show('\n\n'.join('JOB %s\n%s'%(r['job_id'],render(r['report'])) for r in history(path)) or 'No linked comparisons.')
    def bundle():
        p=filedialog.askopenfilename(parent=win,filetypes=[('Associated ZIP','*.zip')])
        if p:state[:]=[None,None];show(json.dumps(inspect(p),indent=2))
    for label,fn in [('Compare reports',choose),('Export report',save),('Link to job',attach),('Linked history',linked),('Verify associated ZIP',bundle)]:ttk.Button(bar,text=label,command=safe(fn)).pack(side='left',padx=3)
    return win
