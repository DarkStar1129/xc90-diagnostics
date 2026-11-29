"""Offline definition geometry, profile membership, dependency and comparison review."""
import json, csv, re, sqlite3
from contextlib import closing
from .knowledge import connect
from .service_library import schema
from collections import defaultdict
from .manufacturer import layout_review, comparisons
from .profile_filter import profile_rows
from .service_library import search, get_item, VCC, GRAPHIC
from .service_catalog import search as title_search
from .vida_db import norm_id

def field_groups(data):
    groups=defaultdict(list)
    for r in layout_review(data):
        groups[(r['variant_id'],r['parenttype'],str(norm_id(r['identifier'])))].append(r)
    for r in data.get('alternate_parameters',[]):
        groups[(r['variant_id'],r['parenttype'],r['parent_block_id'])].append(dict(r,review='Alternate metadata only; no wire interpretation'))
    return dict(groups)

def field_ranges(rows):
    result=[]
    for i,r in enumerate(rows):
        try:
            a=int(r['bit_offset']);b=a+int(r['bits'])
            if not 0<=a<b<=65536:raise ValueError('Out of bounds')
        except (KeyError,TypeError,ValueError):continue
        result.append(dict(index=i,start=a,end=b,name=r.get('name',''),block=r.get('block_id',''),review=r.get('review','')))
    for r in result:r['overlap']=[s['index'] for s in result if s['index']!=r['index'] and r['start']<s['end'] and s['start']<r['end']]
    return result

def dependency_rows(path,bundle,reference):
    m,_=get_item(path,bundle,'document',reference)
    if m['decode_error']:raise ValueError('Document XML decoding held')
    results=[]
    for kind,refs,pattern in [('graphic',m['graphics'],GRAPHIC),('document',m['references'],VCC)]:
        for ref in sorted(set(r.upper() for r in refs if r.upper()!=reference.upper() and pattern.fullmatch(r))):
            with closing(connect(path)) as db,db:
                schema(db)
                matches=[dict(json.loads(m),bundle=b) for b,m in db.execute('SELECT bundle,metadata FROM service_items WHERE kind=? AND upper(reference)=?',(kind,ref))]
            matches=[r for r in matches if not r['decode_error']]
            hashes={r['sha256'] for r in matches};state='Missing' if not matches else 'Conflicting content — review' if len(hashes)>1 else 'Imported; applicability unverified'
            results.append(dict(kind=kind,reference=ref,state=state,matches=matches))
    return results

def open_lab(root,path):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    from .workspace_ui import table
    from .investigation import load_imports
    from .service_library import open_library
    imports=load_imports(path);win=tk.Toplevel(root);win.title('XC90 | Definition and service validation laboratory');win.geometry('1100x720');win.minsize(760,520)
    ttk.Label(win,text='Offline research only. Geometry is database metadata, not proven wire layout. Profile membership is not complete vehicle applicability.',wraplength=1040).pack(anchor='w',padx=8,pady=6)
    source=ttk.Combobox(win,state='readonly',values=[str(m.get('created_utc',''))+' | '+d[:12] for d,m,_ in imports]);source.pack(fill='x',padx=8)
    if imports:source.current(0)
    def data():
        if source.current()<0:raise ValueError('Import a SQL research archive first')
        return imports[source.current()][2]
    def safe(fn):
        def go(*_):
            try:fn()
            except (ValueError,KeyError,OSError,TypeError,sqlite3.Error) as e:messagebox.showerror('Validation laboratory',str(e),parent=win)
        return go
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=8,pady=6)
    fields=ttk.Frame(tabs);svc=ttk.Frame(tabs);deps=ttk.Frame(tabs);hist=ttk.Frame(tabs)
    for t,title in [(fields,'Field geometry'),(svc,'Vehicle profile catalog'),(deps,'Document dependencies'),(hist,'Validation history')]:tabs.add(t,text=title)
    bar=ttk.Frame(fields);bar.pack(fill='x');query=tk.StringVar();ttk.Entry(bar,textvariable=query,width=32).pack(side='left');groups={};keys=[]
    ft=table(fields,('Variant','Family','Group','Fields','Overlapping rows'),(80,80,120,80,150));canvas=tk.Canvas(fields,height=170,bg='#f2f6fa');canvas.pack(fill='x');detail=tk.Text(fields,height=5,wrap='word');detail.pack(fill='x')
    def load_fields():
        groups.clear();groups.update(field_groups(data()));words=query.get().casefold().split();keys[:]=[k for k,rs in groups.items() if all(s in (' '.join(k)+' '+ ' '.join(r.get('name','') for r in rs)).casefold() for s in words)];ft.delete(*ft.get_children());canvas.delete('all');detail.delete('1.0','end')
        for i,k in enumerate(keys[:2000]):rs=field_ranges(groups[k]);ft.insert('','end',iid=str(i),values=(*k,len(groups[k]),sum(bool(r['overlap']) for r in rs)))
    def geometry():
        if not ft.selection():return
        rows=groups[keys[int(ft.selection()[0])]];ranges=field_ranges(rows);canvas.delete('all');detail.delete('1.0','end');detail.insert('end',json.dumps(rows,indent=2,ensure_ascii=False));width=max(canvas.winfo_width(),500);span=max([r['end'] for r in ranges]+[1]);canvas.create_text(8,8,anchor='nw',text='Metadata bit offsets; blue = no overlap, orange = overlap. First 6 fields shown; all fields in details.')
        for i,r in enumerate(ranges[:6]):
            y=30+i*21;a=170+(width-185)*r['start']/span;b=170+(width-185)*r['end']/span;canvas.create_text(6,y+8,anchor='w',text=(r['block']+' '+r['name'])[:25]);canvas.create_rectangle(a,y,max(a+1,b),y+16,fill='#d97706' if r['overlap'] else '#397db9',outline='');canvas.create_text(min(b+3,width-40),y+8,anchor='w',text=str(r['start'])+'–'+str(r['end']-1))
    ft.bind('<<TreeviewSelect>>',safe(geometry));ttk.Button(bar,text='Search groups (max 2000)',command=safe(load_fields)).pack(side='left')
    pb=ttk.Frame(svc);pb.pack(fill='x');profiles=[];profile=ttk.Combobox(pb,state='readonly',width=58);profile.pack(side='left',fill='x',expand=True);term=tk.StringVar();ttk.Entry(pb,textvariable=term,width=22).pack(side='left');st=table(svc,('VCC','Title','Document ID'),(150,550,120));sinfo=tk.StringVar();ttk.Label(svc,textvariable=sinfo,wraplength=1000).pack(anchor='w');docs=[]
    def load_profiles():
        profiles[:]=data().get('profile_descriptions',[]);profile.configure(values=[r['profile_id']+' | '+r['full_title']+' | '+r['market_desc'] for r in profiles]);profile.set('');st.delete(*st.get_children());docs.clear();sinfo.set('Select a profile explicitly; generic documents may be excluded.')
    def catalog():
        if profile.current()<0:raise ValueError('Select exported vehicle profile')
        desc,rs=profile_rows(data(),profiles[profile.current()]['profile_id']);docs[:]=title_search({'document_catalog':rs},term.get());st.delete(*st.get_children());sinfo.set('%d matching of %d exact profile member documents; generic or other applicable profiles excluded.'%(len(docs),len(rs)))
        for i,r in enumerate(docs[:2000]):st.insert('','end',iid=str(i),values=(r['vcc_number'],r['title'],r['document_id']))
    def copy():
        if not st.selection() or profile.current()<0:raise ValueError('Select a document')
        ref=docs[int(st.selection()[0])]['vcc_number'];pid=profiles[profile.current()]['profile_id']
        if not VCC.fullmatch(ref):raise ValueError('Invalid reference')
        win.clipboard_clear();win.clipboard_append('EXTRACT_SERVICE_DOCUMENTS.bat --vcc '+ref+' --profile-id '+pid);sinfo.set('Copied exact-profile extraction command. Review full applicability in VIDA.')
    ttk.Button(pb,text='Search',command=safe(catalog)).pack(side='left');ttk.Button(svc,text='Copy extraction command',command=safe(copy)).pack(anchor='w')
    db=ttk.Frame(deps);db.pack(fill='x');docbox=ttk.Combobox(db,state='readonly',width=70);docbox.pack(side='left',fill='x',expand=True);localdocs=[];dr=[];dt=table(deps,('Kind','Reference','State','Local matches'),(100,160,350,90));dinfo=tk.StringVar();ttk.Label(deps,textvariable=dinfo).pack(anchor='w')
    def load_docs():
        localdocs[:]=[r for r in search(path) if r['kind']=='document'];docbox.configure(values=[r['reference']+' | '+r['title']+' | '+r['bundle'][:12] for r in localdocs]);docbox.set('');dt.delete(*dt.get_children());dr.clear()
    def dep():
        if docbox.current()<0:raise ValueError('Import service ZIP and select document')
        m=localdocs[docbox.current()];dr[:]=dependency_rows(path,m['bundle'],m['reference']);dt.delete(*dt.get_children());dinfo.set('%d discovered references; matching IDs do not establish full applicability'%len(dr))
        for i,r in enumerate(dr):dt.insert('','end',iid=str(i),values=(r['kind'],r['reference'],r['state'],len(r['matches'])))
    def open_ref():
        if not dt.selection():raise ValueError('Select dependency')
        r=dr[int(dt.selection()[0])];open_library(win,path,r['reference'])
    def copy_missing():
        refs=[r['reference'] for r in dr if r['kind']=='graphic' and r['state']=='Missing']
        if not 1<=len(refs)<=12:raise ValueError('Select a document with 1–12 missing graphic IDs')
        win.clipboard_clear();win.clipboard_append('EXTRACT_SERVICE_DOCUMENTS.bat '+' '.join('--graphic '+r for r in refs));dinfo.set('Missing graphic extraction command copied.')
    for label,fn in [('Refresh local documents',load_docs),('Review references',dep),('Open local reference search',open_ref),('Copy missing illustration command',copy_missing)]:ttk.Button(db if label in ('Refresh local documents','Review references') else deps,text=label,command=safe(fn)).pack(side='left' if label in ('Refresh local documents','Review references') else 'top',anchor='w')
    ht=table(hist,('Module','Measurement','Decoded','VIDA','Unit','Difference','Within tolerance'),(75,260,90,90,75,90,130));records=[];hdetail=tk.Text(hist,height=7,wrap='word');hdetail.pack(fill='x')
    def history():
        records[:]=comparisons(path);ht.delete(*ht.get_children())
        for i,r in enumerate(records[:2000]):s=r['sample'];ht.insert('','end',iid=str(i),values=(s['module'],s['name'],s['value'],r['reference'],r['unit'],r['delta'],str(r['within_tolerance'])))
    def hshow():
        if ht.selection():hdetail.delete('1.0','end');hdetail.insert('end',json.dumps(records[int(ht.selection()[0])],indent=2,ensure_ascii=False))
    def export():
        file=filedialog.asksaveasfilename(parent=win,defaultextension='.json',initialfile='private-validation-history.json')
        if file:
            with open(file,'x',encoding='utf-8') as f:json.dump({'meaning':'Manual comparisons; not live approval','records':records},f,indent=2,ensure_ascii=False)
    ht.bind('<<TreeviewSelect>>',safe(hshow));ttk.Button(hist,text='Refresh history (max 2000 displayed)',command=safe(history)).pack(anchor='w');ttk.Button(hist,text='Export private validation history',command=safe(export)).pack(anchor='w')
    def change(*_):
        groups.clear();keys.clear();ft.delete(*ft.get_children());canvas.delete('all');detail.delete('1.0','end');load_profiles()
    source.bind('<<ComboboxSelected>>',safe(change))
    if imports:load_profiles()
    load_docs();history();return win
