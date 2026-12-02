"""Record a VIDA-performed service observation; never execute vehicle commands."""
import datetime, hashlib, json, re, sqlite3, zipfile
from contextlib import closing
from pathlib import Path
from . import maintenance
from .knowledge import review_tables
from .capture_archive import latest_rows,reconstruct,read_member,MAX_TOTAL
from .manufacturer_service import analyze

SCHEMA='''CREATE TABLE IF NOT EXISTS external_service_evidence (
    digest TEXT PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id),
    recorded_utc TEXT NOT NULL, report TEXT NOT NULL);'''


def fingerprint(path):
    h=hashlib.sha256();n=0
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):
            n+=len(b)
            if n>MAX_TOTAL:raise ValueError('Evidence exceeds 256 MiB')
            h.update(b)
    if not n:raise ValueError('Empty evidence')
    return h.hexdigest()


def review_capture(path):
    digest=fingerprint(path)
    with zipfile.ZipFile(path) as z:
        rows=latest_rows(z)
        if z.testzip():raise ValueError('Capture CRC failed')
        if 'summary.json' not in z.namelist():raise ValueError('Capture was not finalized')
        summary=json.loads(read_member(z,'summary.json',4*1024*1024))
        session=json.loads(read_member(z,'session.json',1024*1024))
        if not isinstance(summary,dict) or not isinstance(session,dict):raise ValueError('Invalid capture metadata')
        for row in rows.values():reconstruct(z,row)
    traces=analyze(path)
    if digest!=fingerprint(path):raise ValueError('Capture changed during review')
    return {'capture_sha256':digest,'traces':traces,'partial_warning':bool(summary.get('errors') or summary.get('capture_warnings') or any(r.get('changed_during_read') or r.get('tail_only') for r in rows.values())), 'note':'Verified latest snapshot hashes and archive CRC. Not an authenticated vehicle identity or a complete bus capture.'}


def review_external(capture,operation,before=None,after=None,before_id=None,after_id=None):
    if operation not in ('Volvo DTC clear','DIM SRI reset'):raise ValueError('Select supported observed operation')
    r=review_capture(capture);events=[e for t in r['traces'] for e in t['events'] if e['operation']==operation]
    if not events:raise ValueError('No matching observed operation found; attach original driver log separately if capture incomplete')
    diff=None
    if any(x is not None for x in (before,after,before_id,after_id)):
        if not before or before_id is None or after_id is None:raise ValueError('Choose both explicit readout IDs and SQL archive(s)')
        from .readout_diff import compare
        diff=compare(before,after or before,before_id,after_id)
    return {'format':'xc90-external-service-evidence-1','operation':operation,'capture':r,'observed_events':len(events),'positive_observations':sum(e['result']=='acknowledged' for e in events),'readout_comparison':diff,'sri_before':None,'sri_after':None,'note':'External VIDA operation, manually associated; positive response is not proof of repair or numeric SRI counters. Duplicate/overlapping trace snapshots may repeat observations.'}


def link(path,job_id,capture,operation,before=None,after=None,before_id=None,after_id=None,confirmed=False,expected=None):
    if confirmed is not True:raise ValueError('Explicitly confirm this external VIDA operation and maintenance association')
    r=review_external(capture,operation,before,after,before_id,after_id)
    if expected is not None and r!=expected:raise ValueError('Reviewed evidence changed; review again before linking')
    # Duplicate association rejected per capture/operation, regardless of job.
    key=hashlib.sha256((r['capture']['capture_sha256']+'|'+operation).encode('ascii')).hexdigest()
    with closing(maintenance.db_open(path)) as db,db:
        db.execute(SCHEMA)
        job=db.execute('SELECT status,service_date FROM maintenance_jobs WHERE id=?',(job_id,)).fetchone()
        if not job:raise ValueError('Select existing maintenance job')
        if operation=='DIM SRI reset' and (job[0]!='Completed' or not job[1]):raise ValueError('Select the completed, dated oil-change/service job')
        db.execute('INSERT INTO external_service_evidence VALUES (?,?,?,?)',(key,job_id,datetime.datetime.now(datetime.timezone.utc).isoformat(),json.dumps(r,allow_nan=False)))
    return r


def history(path):
    with review_tables(path,"external_service_evidence") as db:
        if db is None:return []
        return [{'job_id':j,'recorded_utc':t,'report':json.loads(r)} for j,t,r in db.execute('SELECT job_id,recorded_utc,report FROM external_service_evidence ORDER BY rowid DESC')]


def add_tab(tabs,path):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    frame=ttk.Frame(tabs,padding=8);tabs.add(frame,text='VIDA service evidence')
    ttk.Label(frame,text='Offline only. Review observed manufacturer clearing / DIM reset, compare SQL readouts and link evidence to maintenance. No ECU writes.',wraplength=850).pack(anchor='w')
    op=ttk.Combobox(frame,state='readonly',values=('Volvo DTC clear','DIM SRI reset'));op.pack(fill='x');op.current(0)
    source=[None];sql=[None,None,None,None];selected=[None];current=[None];reviewed=[None]
    label=tk.StringVar(value='No capture selected');ttk.Label(frame,textvariable=label).pack(anchor='w')
    out=tk.Text(frame,wrap='word');out.pack(fill='both',expand=True,pady=6)
    def show(r):current[0]=r;out.delete('1.0','end');out.insert('end',json.dumps(r,indent=2))
    def run(fn):
        try:fn()
        except (ValueError,OSError,KeyError,TypeError,sqlite3.Error,zipfile.BadZipFile) as e:messagebox.showerror('VIDA service evidence',str(e),parent=frame)
    def choose():
        p=filedialog.askopenfilename(parent=frame,title='Finalized private VIDA capture ZIP',filetypes=[('Capture ZIP','*.zip')])
        if p:source[0]=p;selected[0]=None;label.set('Capture selected; review required')
    def choose_sql():
        p=filedialog.askopenfilename(parent=frame,title='Before SQL research ZIP')
        if not p:return
        q=filedialog.askopenfilename(parent=frame,title='After SQL ZIP (Cancel to use same ZIP)') or p
        b=simpledialog.askstring('Before','Explicit before readout ID',parent=frame)
        a=simpledialog.askstring('After','Explicit after readout ID',parent=frame)
        if b is not None and a is not None:sql[:]=[p,q,b,a];selected[0]=None;label.set('SQL comparison selected; review required')
    def review():
        if not source[0]:raise ValueError('Select capture ZIP')
        selected[0]=None
        r=review_external(source[0],op.get(),*sql);show(r);reviewed[0]=r;selected[0]=(source[0],op.get(),tuple(sql));label.set('Reviewed; no live commands')
    def save():
        if selected[0]!=(source[0],op.get(),tuple(sql)):raise ValueError('Review the current selection first')
        jobs=maintenance.jobs(path);j=simpledialog.askinteger('Link to maintenance','Existing job ID:\n'+'\n'.join('%s | %s | %s'%(x['id'],x['status'],x['title']) for x in jobs[:40]),parent=frame,minvalue=1)
        if j is not None and messagebox.askyesno('External evidence','Confirm VIDA performed this operation; link evidence without changing job completion?',parent=frame):show(link(path,j,source[0],op.get(),*sql,confirmed=True,expected=reviewed[0]))
    def export():
        if current[0] is None:raise ValueError('Review first')
        p=filedialog.asksaveasfilename(parent=frame,defaultextension='.json')
        if p:
            with open(p,'x',encoding='utf-8') as f:json.dump(current[0],f,indent=2,allow_nan=False)
    for items in ((('Select capture',choose),('Attach SQL readouts',choose_sql),('Remove SQL selection',lambda:(sql.__setitem__(slice(None),[None]*4),selected.__setitem__(0,None))),('Review',review)),(('Link to maintenance',save),('History',lambda:show({'history':history(path)})),('Export private JSON',export))):
        bar=ttk.Frame(frame);bar.pack(fill='x')
        for text,fn in items:ttk.Button(bar,text=text,command=lambda f=fn:run(f)).pack(side='left',padx=2)
    return frame
