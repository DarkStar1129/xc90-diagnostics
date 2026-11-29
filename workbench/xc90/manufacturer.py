"""Recorded manufacturer measurements and manual comparison ledger. No vehicle I/O."""
import csv, hashlib, json, math, re, datetime
from collections import defaultdict, Counter
from contextlib import closing
from .knowledge import connect, seed
from .sql_intelligence import identity_rows, enum_candidate
from .definition_engine import decode
from .vida_db import norm_id, norm_part, request_id

SYSTEMS={'HVAC':('CCM',),'Transmission':('TCM',),'AWD / Haldex':('DEM',),'Electrical':('ECM','CCM','REM','DEM','BCM','TCM','SAS','PDM','IAM'), 'Engine':('ECM',),'Rear electronics':('REM',),'Body electronics':('PDM','DDM','DIM','UEM','PSM','SRS'), 'Infotainment':('IAM','ICM','AUD','MMM'),'Chassis':('BCM','SAS')}
LEDGER='CREATE TABLE IF NOT EXISTS manufacturer_comparisons (id INTEGER PRIMARY KEY, sample_key TEXT NOT NULL, payload TEXT NOT NULL)'

def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()).hexdigest()

def layout_review(data):
    """Flag conflicting field definitions and overlapping ranges; no inference of wire layouts."""
    grouped=defaultdict(list); layouts=defaultdict(list)
    for l in data.get('parameter_layout',[]): layouts[(l['variant_id'],l['block_id'],l['identifier'])].append(l)
    for p in data.get('parameters',[]): grouped[(p['variant_id'],norm_id(p['identifier']))].append(p)
    out=[]
    for group,rows in grouped.items():
        for p in rows:
            reasons=[]; ls=layouts[(p['variant_id'],p['block_id'],p['identifier'])]
            if len(ls)!=1: reasons.append('missing or ambiguous layout')
            elif any(ls[0][k].lower() not in ('false','0') for k in ('excluded','composite')): reasons.append('excluded or composite layout')
            if len({fingerprint(x) for x in rows if x['block_id']==p['block_id']})>1: reasons.append('conflicting definition rows for block')
            try:
                a=int(p['bit_offset']); b=a+int(p['bits'])
                if a<0 or b<=a:raise ValueError('invalid range')
                for other in rows:
                    if other['block_id']==p['block_id']:continue
                    c=int(other['bit_offset']);d=c+int(other['bits'])
                    if a<d and c<b:reasons.append('overlapping field ranges; review alternate interpretations');break
            except (ValueError,TypeError):reasons.append('invalid field range')
            out.append(dict(p,review='; '.join(reasons) or 'no structural issue detected (not validated)'))
    return out

def samples(data,snapshot,workshop,source_digest,snapshot_digest):
    """Only recorded positive responses; explicit workshop, exact historical variant, address, layout.
    Powertrain requires same-snapshot part number. Body can be historical cross-reference only.
    """
    identities=defaultdict(list);defs=defaultdict(list);enums=defaultdict(list)
    for i in identity_rows(data):
        if i['workshop_id']==workshop and i['state']=='Historical exact catalog association' and len(i['matched_configs'])==1 and i['ecu']!='CEM':identities[i['ecu']].append(i)
    for d in layout_review(data):
        if d['parenttype']=='REID':defs[(d['variant_id'],norm_id(d['identifier']))].append(d)
    for e in data.get('enum_values',[]):enums[(e['variant_id'],e['block_id'],e['identifier'])].append(e)
    out=[]
    for r in snapshot['parameters']:
        if len(identities[r['module']])!=1:continue
        i=identities[r['module']][0];req=r['request'];resp=r['most_common'];vid=i['catalog_variant']
        try:
            if int(r['ecu'],16)!=int(i['ecu_address']):continue
        except ValueError:continue
        parts=snapshot.get('identities',{}).get(r['ecu'],[])
        same=bool(parts) and {norm_part(x) for x in parts}=={norm_part(i['diagnum'])}
        if parts and not same:continue
        if re.fullmatch(r'22[0-9A-F]{4}',req) and same: q,ans=req,resp
        elif r['module'] in ('CCM','REM','PDM','IAM') and re.fullmatch(r'A6[0-9A-F]{4}01',req) and re.fullmatch(r'E6[0-9A-F]+',resp) and resp[:6]=='E6'+req[2:6]:q,ans='22'+req[2:6],'62'+resp[2:]
        else:continue
        for p in defs[(vid,request_id(req))]:
            row=dict(module=r['module'],request=req,variant=vid,block=p['block_id'],name=p['name'],unit=p['unit'],source=source_digest,snapshot=snapshot_digest,workshop=workshop,definition=p,identity='same-snapshot' if same else 'historical workshop cross-reference',sample='most-common response (not a time series)',response=resp)
            row['key']=fingerprint(row)
            try:
                if p['review']!='no structural issue detected (not validated)':raise ValueError(p['review'])
                v=decode(p,q,ans);row.update(value=v['value'],raw=v['raw'],state=v['warning'],enum=enum_candidate(p,v['raw'],enums[(vid,p['block_id'],p['identifier'])]))
            except (ValueError,TypeError,OverflowError) as e:row['state']='Held: '+str(e)
            out.append(row)
    return out

def record_comparison(path,row,reference,unit,tolerance,notes):
    if 'value' not in row or not row['unit'].strip() or row['unit']!=unit:raise ValueError('Decoded value and exact nonblank unit required')
    ref,tol=float(reference),float(tolerance)
    if not math.isfinite(ref) or not math.isfinite(tol) or tol<0:raise ValueError('Finite reference and nonnegative tolerance required')
    if not notes.strip() or len(notes)>2000:raise ValueError('Enter reference source, time and operating conditions (1–2000 characters)')
    delta=row['value']-ref
    if not math.isfinite(delta):raise ValueError('Non-finite difference')
    result=dict(sample=row,reference=ref,unit=unit,tolerance=tol,delta=delta,within_tolerance=abs(delta)<=tol,notes=notes,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),meaning='Manual comparison only; not live approval')
    with closing(connect(path)) as db,db:
        db.execute(LEDGER);db.execute('INSERT INTO manufacturer_comparisons(sample_key,payload) VALUES (?,?)',(row['key'],json.dumps(result,ensure_ascii=True)))
    return result

def comparisons(path,key=None):
    with closing(connect(path)) as db,db:
        db.execute(LEDGER);return [json.loads(r[0]) for r in db.execute('SELECT payload FROM manufacturer_comparisons'+(' WHERE sample_key=?' if key else '')+' ORDER BY id DESC',(key,) if key else ())]

def service_coverage(data):
    docs={r['document_id'] for r in data.get('document_catalog',[])};apps=data.get('document_applicability',[]);covered={r['document_id'] for r in apps};profiles={r['profile_id'] for r in apps}
    desc={r['profile_id'] for r in data.get('profile_descriptions',[]) if r.get('engine_desc') or r.get('transmission_desc') or r.get('full_title')}
    def count(name,col):
        rows=data.get(name,[]);return int(rows[0][col]) if len(rows)==1 else None
    return dict(catalog=len(docs),expected_documents=count('document_count','document_count'),applicability_rows=len(apps),expected_applicability_rows=count('document_applicability_count','row_count'),missing_applicability=len(docs-covered),profiles=len(profiles),described_profiles=len(profiles&desc),note='Model/year matches are not exact vehicle applicability; null/unknown profile restrictions remain unresolved.')

def document_details(data,document_id):
    desc=defaultdict(list)
    for r in data.get('profile_descriptions',[]):desc[r['profile_id']].append(r)
    return [dict(r,descriptions=desc[r['profile_id']]) for r in data.get('document_applicability',[]) if r['document_id']==document_id]

def open_dashboards(root,path):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog,simpledialog
    from .investigation import load_imports
    from .workspace_ui import table
    imports=load_imports(path)
    with closing(connect(path)) as db:
        seed(db);snapshots=[(d,json.loads(r)) for d,r in db.execute('SELECT digest,evidence FROM sessions ORDER BY started,digest')]
    win=tk.Toplevel(root);win.title('Manufacturer dashboards / definition validation — offline');win.geometry('1100x720')
    ttk.Label(win,text='Historical most-common response examples; not live data. Select SQL source, snapshot and explicit workshop.',wraplength=1050).pack(anchor='w',padx=8,pady=4)
    source=ttk.Combobox(win,state='readonly',values=[str(m.get('created_utc',''))+' | '+d[:12] for d,m,_ in imports]);source.pack(fill='x',padx=8)
    if imports:source.current(0)
    snap=ttk.Combobox(win,state='readonly',values=[str(s.get('session_start',''))+' | '+d[:12] for d,s in snapshots]);snap.pack(fill='x',padx=8)
    if snapshots:snap.current(0)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=4);ttk.Label(bar,text='Workshop ID').pack(side='left');work=tk.StringVar();ttk.Entry(bar,textvariable=work,width=9).pack(side='left')
    system=ttk.Combobox(bar,state='readonly',values=list(SYSTEMS),width=22);system.current(0);system.pack(side='left',padx=5)
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=8,pady=4)
    measurement=ttk.Frame(tabs);layouts=ttk.Frame(tabs);services=ttk.Frame(tabs);tabs.add(measurement,text='Recorded measurements');tabs.add(layouts,text='Definition review');tabs.add(services,text='Service applicability')
    status=tk.StringVar(value='Load selected data');ttk.Label(measurement,textvariable=status,wraplength=1000).pack(anchor='w')
    tree=table(measurement,('Module','Measurement','Value','Unit','Evidence / state'),(70,330,100,80,400));rows=[]
    details=tk.Text(measurement,height=7,wrap='word');details.pack(fill='x')
    def selected():
        if source.current()<0:raise ValueError('Import SQL research ZIP first')
        return imports[source.current()]
    def choose():
        if not tree.selection():raise ValueError('Select a recorded measurement')
        return rows[int(tree.selection()[0])]
    def detail(*_):
        if not tree.selection():return
        r=choose();details.delete('1.0','end');details.insert('end',json.dumps({'sample':r,'comparisons':comparisons(path,r['key'])},indent=2,ensure_ascii=False))
    tree.bind('<<TreeviewSelect>>',detail)
    def refresh():
        try:
            d,_,data=selected()
            if snap.current()<0 or not work.get().strip():raise ValueError('Select snapshot and enter historical workshop ID')
            sd,s=snapshots[snap.current()];rows[:]=[r for r in samples(data,s,work.get().strip(),d,sd) if r['module'] in SYSTEMS[system.get()] and (system.get()!='Electrical' or r['unit'].strip().lower()=='v')]
            tree.delete(*tree.get_children());details.delete('1.0','end')
            for idx,r in enumerate(rows):tree.insert('','end',iid=str(idx),values=(r['module'],r['name'],format(r['value'],'.8g') if 'value' in r else '—',r['unit'],r['identity']+' | '+r['state']))
            status.set('%d fields; %d provisional values; %d held. Missing measurements are not zero.'%(len(rows),sum('value' in r for r in rows),sum('value' not in r for r in rows)))
        except (ValueError,KeyError,TypeError) as e:messagebox.showerror('Dashboard',str(e),parent=win)
    def compare():
        try:
            r=choose()
            if 'value' not in r or not r['unit'].strip():raise ValueError('Select a decoded field with a nonblank unit')
            v=simpledialog.askstring('VIDA reference','Manually observed VIDA value in '+r['unit'],parent=win)
            if v is None:return
            tol=simpledialog.askstring('Tolerance','Absolute tolerance in '+r['unit']+' (user selected)',parent=win)
            if tol is None:return
            n=simpledialog.askstring('Evidence','Reference source, timestamp and operating conditions',parent=win)
            if n is None:return
            record_comparison(path,r,v,r['unit'],tol,n);detail()
        except (ValueError,KeyError,TypeError) as e:messagebox.showerror('Comparison',str(e),parent=win)
    ttk.Button(bar,text='Load dashboard',command=refresh).pack(side='left',padx=3);ttk.Button(bar,text='Record VIDA comparison',command=compare).pack(side='left',padx=3)
    query=tk.StringVar();ttk.Entry(layouts,textvariable=query).pack(fill='x');lt=table(layouts,('Variant','Family','Block','Name','Layout / review'),(75,75,100,290,480));lstat=tk.StringVar();ttk.Label(layouts,textvariable=lstat).pack(anchor='w')
    def show_layouts():
        try:
            _,_,data=selected();items=layout_review(data)+[dict(r,review='Metadata only; no response interpretation') for r in (data.get('alternate_layouts',[])+data.get('alternate_parameters',[]))];term=query.get().casefold().split();matches=[r for r in items if all(w in json.dumps(r,ensure_ascii=False).casefold() for w in term)];lt.delete(*lt.get_children());lstat.set('%d matches; displaying up to 2000. Refine search.'%len(matches))
            for r in matches[:2000]:lt.insert('','end',values=(r['variant_id'],r['parenttype'],r['block_id'],r.get('name',''),r['review']))
        except (ValueError,KeyError,TypeError) as e:messagebox.showerror('Definition review',str(e),parent=win)
    ttk.Button(layouts,text='Search definitions / alternate blocks',command=show_layouts).pack(anchor='w')
    sq=tk.StringVar();ttk.Entry(services,textvariable=sq).pack(fill='x');st=table(services,('VCC','Title','Document ID','Profile rows'),(150,430,120,100));out=tk.Text(services,height=8,wrap='word');out.pack(fill='x');docs=[]
    def service_search():
        try:
            _,_,data=selected();from .service_catalog import search
            docs[:]=search(data,sq.get());counts=Counter(r['document_id'] for r in data.get('document_applicability',[]));st.delete(*st.get_children());out.delete('1.0','end');out.insert('end',json.dumps(service_coverage(data),indent=2)+'\n%d matches; showing up to 2000'%len(docs))
            for idx,r in enumerate(docs[:2000]):st.insert('','end',iid=str(idx),values=(r['vcc_number'],r['title'],r['document_id'],counts[r['document_id']]))
        except (ValueError,KeyError,TypeError) as e:messagebox.showerror('Service applicability',str(e),parent=win)
    def service_detail(*_):
        if st.selection():
            _,_,data=selected();r=docs[int(st.selection()[0])];out.delete('1.0','end');out.insert('end',json.dumps({'document':r,'profiles':document_details(data,r['document_id'])},indent=2,ensure_ascii=False))
    st.bind('<<TreeviewSelect>>',service_detail)
    def clear_source(*_):
        rows.clear();docs.clear()
        for t in (tree,lt,st):t.delete(*t.get_children())
        details.delete('1.0','end');out.delete('1.0','end');status.set('Reload selected data');lstat.set('')
    source.bind('<<ComboboxSelected>>',clear_source)
    ttk.Button(services,text='Search service titles / review profile coverage',command=service_search).pack(anchor='w');return win
