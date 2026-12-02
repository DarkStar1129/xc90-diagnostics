"""Historical SQL fault investigation. No hardware access or status inference."""
import html
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from .knowledge import connect
from .vida_db import SCHEMA

NOTES='''CREATE TABLE IF NOT EXISTS investigation_notes (
 import_digest TEXT NOT NULL, readout_id TEXT NOT NULL, fault_id TEXT NOT NULL,
 note TEXT NOT NULL, PRIMARY KEY(import_digest,readout_id,fault_id))'''

# Human-entered investigation prompts; not manufacturer procedures or diagnoses.
GUIDANCE={
 'ECM-U012087':'Compare charging voltage at the battery and ECM under controlled loads. Verify alternator specification and inspect its communication wiring using VIDA. Charging voltage alone does not prove communication is working.',
 'CCM-00A1':'Inspect blower power supply, connector, motor and control module using the correct VIDA fault-tracing procedure. Compare stored request and fan diagnostic values before and after repair.',
 'UEM-0004':'Verify siren power, ground and communication wiring using VIDA; inspect the siren module for deterioration. Preserve historical fault evidence before repair.',
 'AUD-0002':'If the left-front speaker has a symptom, inspect its connector, harness and speaker circuit. Compare with a later readout with the audio system operating.'}


def key(row): return row['readout_id'],row['fault_id']


def group(rows):
    out=defaultdict(list)
    for r in rows: out[key(r)].append(r)
    return out


def records(data):
    """Join only within one import and on both fault/readout IDs; never guess linkage."""
    readouts=defaultdict(list)
    for r in data.get('readouts',[]): readouts[r['readout_id']].append(r)
    frames=group(data.get('freeze_frames',[])); linked=group(data.get('linked_frames',[]))
    flags=group(data.get('fault_flags',[])); details=group(data.get('fault_details',[]))
    si=group(data.get('status_identifiers',[])); fc=group(data.get('fault_counters',[]))
    keys=Counter(key(f) for f in data.get('faults',[]))
    out=[]
    for f in data.get('faults',[]):
        k=key(f); rr=readouts[k[0]]; r=rr[0] if len(rr)==1 else {}
        ambiguous=keys[k]!=1 or len(rr)!=1
        # Prefer linked rows only if values agree with legacy rows (when present).
        a=frames[k]; b=linked[k]; conflict=bool(a and b and Counter((x['name'],x['value']) for x in a)!=Counter((x['name'],x['value']) for x in b))
        selected=[] if ambiguous or conflict else b or a
        out.append(dict(fault=f,readout=r,code=f['ecu']+'-'+f['hex_value'],frames=selected,
                        flags=[] if ambiguous else flags[k],details=[] if ambiguous else details[k],
                        status_identifiers=[] if ambiguous else si[k],fault_counters=[] if ambiguous else fc[k],
                        ambiguous=ambiguous,frame_conflict=conflict,followup_warnings=data.get('followup_warnings',[])))
    return out


def history(rows,record):
    workshop=record['readout'].get('workshop_id')
    if not workshop or record['ambiguous']: return []
    return sorted([r for r in rows if not r['ambiguous'] and r['code']==record['code'] and r['readout'].get('workshop_id')==workshop],key=lambda r:(r['readout'].get('captured_at',''),r['fault']['readout_id'],r['fault']['fault_id']))


def load_imports(path):
    from .knowledge import review_tables
    with review_tables(path,"vida_db_imports") as db:
        if db is None:return []
        from .sql_intelligence import attach
        rows=[(d,json.loads(m),attach(db,d,json.loads(v))) for d,m,v in db.execute('SELECT digest,manifest,datasets FROM vida_db_imports ORDER BY rowid DESC').fetchall()]
        return rows


def note(path,digest,record,value=None):
    if record['ambiguous']: raise ValueError('Ambiguous fault ID: notes disabled')
    args=(digest,)+key(record['fault'])
    if value is None:
        from .knowledge import review_tables
        with review_tables(path,'investigation_notes') as db:
            if db is None:return ''
            row=db.execute('SELECT note FROM investigation_notes WHERE import_digest=? AND readout_id=? AND fault_id=?',args).fetchone()
            return row[0] if row else ''
    with closing(connect(path)) as db:
        db.execute(NOTES)
        if value is not None:
            if len(value)>10000: raise ValueError('Notes limited to 10,000 characters')
            with db: db.execute('INSERT OR REPLACE INTO investigation_notes VALUES (?,?,?,?)',args+(value,))
        row=db.execute('SELECT note FROM investigation_notes WHERE import_digest=? AND readout_id=? AND fault_id=?',args).fetchone()
        return row[0] if row else ''


def frame_warning(frame):
    # Only flag very large numeric distance values; do not change original text.
    name=frame.get('name','').lower();value=frame.get('value','')
    if not any(x in name for x in ('distance','odometer','mileage')): return ''
    import re
    m=re.fullmatch(r'\s*([0-9][0-9 ,.]*)\s*(km|kilometres|kilometers)\s*',value,re.I)
    if m:
        try:
            if float(m.group(1).replace(' ','').replace(',',''))>2000000: return 'Implausibly large distance; verify original field.'
        except ValueError: pass
    return ''


def report(digest,manifest,rows,record,user_note=''):
    f=record['fault'];r=record['readout'];lines=['XC90 WORKBENCH — HISTORICAL FAULT INVESTIGATION','Import SHA-256: '+digest,'Archive created: '+str(manifest.get('created_utc','unknown')),'Vehicle association not verified. No current health or repair verdict inferred.','',record['code']+' — '+f['description'],'Readout '+f['readout_id']+' | fault '+f['fault_id']+' | workshop '+r.get('workshop_id','unknown'),'Captured: '+r.get('captured_at','unknown'),'VIDA status: '+(f['status'] or 'Not reported'),'Raw permanent_status: '+(f['permanent_status'] or 'Not reported'),'Stored mileage field: '+(f['mileage_km'] or 'Not reported')+' km (raw, may be invalid)']
    if record['ambiguous']: lines.append('AMBIGUOUS RECORD LINKAGE — related rows withheld.')
    for warning in record.get('followup_warnings',[]): lines.append('FOLLOW-UP REVIEW: '+warning)
    if record['frame_conflict']: lines.append('FREEZE FRAME CONFLICT — linked and legacy datasets disagree; values withheld.')
    for title,part in [('Raw status metadata',record['details']),('Raw flags',record['flags']),('Raw status identifiers (mapping not verified)',record.get('status_identifiers',[])),('Raw fault counters (mapping not verified)',record.get('fault_counters',[]))]:
        lines+=['',title]
        if not part: lines.append('Not exported or not linked.')
        for item in part: lines.append(' | '.join(k+'='+ (v or '(blank)') for k,v in item.items() if k not in ('fault_id','readout_id')))
    lines+=['','Freeze-frame values (original text)']
    for item in record['frames']:
        lines.append(item['name']+': '+item['value']+(' | frame '+item['frame_id']+' / parameter '+item['parameter_id']+' / block '+item['block_id'] if 'frame_id' in item else '')+(' | '+frame_warning(item) if frame_warning(item) else ''))
    if not record['frames']: lines.append('No linked values available.')
    lines+=['','Same archive and workshop — matching reported code (not occurrence counts)']
    for other in history(rows,record):
        of=other['fault'];lines.append(other['readout'].get('captured_at','unknown')+' | readout '+of['readout_id']+' | '+(of['status'] or 'Not reported'))
    lines+=['','Suggested investigation (not a factory procedure)',GUIDANCE.get(record['code'],'Consult the exact ECU variant and VIDA fault-tracing documentation.'),'','Operator repair notes',user_note or '(none)']
    return '\n'.join(lines)+'\n'


def save_html(path,text):
    with Path(path).open('x',encoding='utf-8') as f:
        f.write('<!doctype html><html lang="en"><meta charset="utf-8"><title>XC90 fault investigation</title><style>body{font:16px Arial,sans-serif;max-width:900px;margin:36px auto;padding:0 20px;color:#202b35}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px Arial,sans-serif;line-height:1.5}@media print{body{margin:0}}</style><h1>XC90 fault investigation</h1><pre>'+html.escape(text)+'</pre></html>')


def open_investigation(parent,path,module=None):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    try: imports=load_imports(path)
    except (OSError,ValueError,sqlite3.Error) as exc: messagebox.showerror('Fault investigation',str(exc));return
    if not imports: messagebox.showinfo('Fault investigation','Import a VIDA SQL research ZIP first.');return
    win=tk.Toplevel(parent);win.title('XC90 Fault investigation — historical SQL records');win.geometry('1050x720')
    ttk.Label(win,text='HISTORICAL SQL RECORDS — separate from network snapshot; vehicle association not verified.').pack(anchor='w',padx=8,pady=6)
    archive=ttk.Combobox(win,state='readonly',values=[str(m.get('created_utc','unknown'))+' | '+d[:12] for d,m,_ in imports]);archive.pack(fill='x',padx=8);archive.current(0)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=4)
    ttk.Label(bar,text='Module / code / description:').pack(side='left');query=tk.StringVar(value=module or '');entry=ttk.Entry(bar,textvariable=query);entry.pack(side='left',fill='x',expand=True)
    body=ttk.Panedwindow(win,orient='horizontal');body.pack(fill='both',expand=True,padx=8,pady=4);left=ttk.Frame(body);right=ttk.Frame(body);body.add(left,weight=2);body.add(right,weight=3)
    tree=ttk.Treeview(left,columns=('readout','code','status'),show='headings',selectmode='browse');
    for k,width in [('readout',65),('code',125),('status',140)]: tree.heading(k,text=k.title());tree.column(k,width=width)
    sc=ttk.Scrollbar(left,command=tree.yview);tree.configure(yscrollcommand=sc.set);sc.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
    text=tk.Text(right,wrap='word',state='disabled');sc2=ttk.Scrollbar(right,command=text.yview);text.configure(yscrollcommand=sc2.set);sc2.pack(side='right',fill='y');text.pack(fill='both',expand=True)
    ttk.Label(win,text='Repair / verification notes (local, per archive and fault record; save explicitly)').pack(anchor='w',padx=8)
    edit=tk.Text(win,height=4,wrap='word');edit.pack(fill='x',padx=8)
    buttons=ttk.Frame(win);buttons.pack(fill='x',padx=8,pady=5);state={'rows':[],'record':None}
    def show():
        selected=tree.selection();state['record']=None;edit.delete('1.0','end');text.configure(state='normal');text.delete('1.0','end')
        if selected:
            record=state['rows'][int(selected[0])];state['record']=record;d,m,_=imports[archive.current()]
            val='' if record['ambiguous'] else note(path,d,record);edit.insert('1.0',val);text.insert('1.0',report(d,m,state['rows'],record,val))
        else: text.insert('1.0','No matching fault record. Missing data does not establish no faults.')
        text.configure(state='disabled')
    def refresh(*_):
        d,m,data=imports[archive.current()];state['rows']=records(data);tree.delete(*tree.get_children());q=query.get().strip().casefold()
        for i,r in enumerate(state['rows']):
            f=r['fault'];hay=' '.join([r['code'],f['description'],f['status']]).casefold()
            if q in hay: tree.insert('', 'end',iid=str(i),values=(f['readout_id'],r['code'],f['status'] or 'Not reported'))
        if tree.get_children(): tree.selection_set(tree.get_children()[0])
        show()
    def save():
        if not state['record']:return
        try: note(path,imports[archive.current()][0],state['record'],edit.get('1.0','end-1c'));show()
        except (OSError,ValueError,sqlite3.Error) as e:messagebox.showerror('Save note',str(e),parent=win)
    def export():
        if not state['record']:return
        d,m,_=imports[archive.current()];target=filedialog.asksaveasfilename(parent=win,defaultextension='.html',filetypes=[('Printable HTML','*.html')]);
        if target:
            try:save_html(target,report(d,m,state['rows'],state['record'],edit.get('1.0','end-1c')))
            except (OSError,ValueError) as e:messagebox.showerror('Export report',str(e),parent=win)
    ttk.Button(buttons,text='Save local note',command=save).pack(side='left');ttk.Button(buttons,text='Export printable HTML',command=export).pack(side='left',padx=6)
    archive.bind('<<ComboboxSelected>>',refresh);entry.bind('<KeyRelease>',refresh);tree.bind('<<TreeviewSelect>>',lambda _:show());refresh();return win
