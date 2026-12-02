"""Offline historical ECU/definition analysis and explicit follow-up association.
No transport dependencies or live approvals. Source archives remain separate.
"""
import datetime, hashlib, json, re, zipfile
from collections import Counter, defaultdict
from contextlib import closing
from .knowledge import connect, seed
from .vida_db import SCHEMA, norm_part, norm_id, request_id
from .definition_engine import decode

MAX=8*1024*1024
TABLE='''CREATE TABLE IF NOT EXISTS sql_followups(target_digest TEXT NOT NULL, digest TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(target_digest,digest))'''
FILES={'status_identifiers','fault_counters','readout_check','document_profile_links','block_type_coverage','service_profile_schema','service_profile_fks','model_profile_schema','model_profile_fks','basedata_profile_schema','basedata_profile_fks','carcom_profile_schema','carcom_profile_fks'}

def read_followup(path):
    with zipfile.ZipFile(path) as z:
        info=z.infolist(); names=[x.filename for x in info]
        if len(names)!=len(set(names)) or len(names)>14 or sum(x.file_size for x in info)>MAX or 'manifest.json' not in names:raise ValueError('Invalid follow-up archive')
        m=json.loads(z.read('manifest.json')); h=m.get('sha256',{})
        if m.get('format')!='xc90-sql-followup-1' or set(names)!=set(h)|{'manifest.json'} or not set(h)<={n+'.txt' for n in FILES}:raise ValueError('Unknown follow-up manifest')
        stat=m.get('status',[]); seen=set()
        for r in stat:
            n=r['query']; state=r['status']; filename=n+'.txt'
            if n not in FILES or n in seen or state not in ('ok','error') or (state=='ok')!=(filename in h):raise ValueError('Invalid follow-up status')
            if state=='ok' and r['bytes']!=z.getinfo(filename).file_size:raise ValueError('Follow-up byte count mismatch')
            seen.add(n)
        if seen!=FILES:raise ValueError('Incomplete follow-up status ledger')
        raw={n:z.read(n) for n in h}
        if any(hashlib.sha256(b).hexdigest()!=h[n] for n,b in raw.items()):raise ValueError('Follow-up digest mismatch')
        result={}
        for n in ('status_identifiers','fault_counters','readout_check'):
            if n+'.txt' not in raw:raise ValueError('Required follow-up query failed: '+n)
            rows=[]
            for line in raw[n+'.txt'].decode('utf-8').splitlines():
                if not line.strip():continue
                if n=='status_identifiers':
                    # Fixed SQLCMD column widths from the specific follow-up utility.
                    match=re.fullmatch(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(-?\d+)\s*',line[:48])
                    if not match or len(line)!=399:raise ValueError('Unrecognized status row layout')
                    row=dict(zip(('fault_id','readout_id','identifier','value'),match.groups()),name=line[48:149].strip(),description=line[149:].strip())
                    if not row['name']:raise ValueError('Missing VIDA status label')
                elif n=='fault_counters':
                    match=re.fullmatch(r'\s*(\d+)\s+(\d+)\s+(.+?)\s+(-?\d+)\s+(-?\d+)\s*',line)
                    if not match or len(line)!=148:raise ValueError('Unrecognized counter row layout')
                    row=dict(zip(('fault_id','readout_id','counter_name','value','text_id'),match.groups()))
                else:
                    match=re.fullmatch(r'\s*(\d+)\s+(\d+)\s+(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3})\s*',line)
                    if not match:raise ValueError('Unrecognized readout timestamp')
                    row=dict(zip(('readout_id','workshop_id','captured_at'),match.groups()))
                rows.append(row)
            result[n]=rows
        result['scope']=m.get('scope','');result['status']=stat
        digest=hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest()
        return digest,result

def stamp(v):
    # Both exports contain local wall-clock timestamps, no timezone conversion.
    v=v.replace('T',' ')
    if not re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d(?:\.\d{1,7})?',v):raise ValueError('Unrecognized local timestamp')
    base,_,frac=v.partition('.');return base+'.'+frac.ljust(7,'0')

def validate_binding(target,follow):
    reads=defaultdict(list);faults=Counter((r['readout_id'],r['fault_id']) for r in target.get('faults',[]))
    for r in target.get('readouts',[]):reads[r['readout_id']].append(r)
    checked={}
    for r in follow['readout_check']:
        rid=r['readout_id']; matches=reads[rid]
        if rid in checked or len(matches)!=1 or matches[0]['workshop_id']!=r['workshop_id'] or stamp(matches[0]['captured_at'])!=stamp(r['captured_at']):raise ValueError('Readout/workshop/timestamp mismatch')
        checked[rid]=r
    if not checked:raise ValueError('No matching readouts')
    for dataset,field in [('status_identifiers','identifier'),('fault_counters','counter_name')]:
        seen=set()
        for r in follow[dataset]:
            k=r['readout_id'],r['fault_id']; entry=k+(r[field],)
            if k[0] not in checked or faults[k]!=1 or entry in seen:raise ValueError('Unlinked or duplicate follow-up row')
            seen.add(entry)
    return True

def bind(path,target_digest,follow_path):
    digest,data=read_followup(follow_path)
    with closing(connect(path)) as db,db:
        db.execute(SCHEMA);db.execute(TABLE)
        row=db.execute('SELECT datasets FROM vida_db_imports WHERE digest=?',(target_digest,)).fetchone()
        if not row:raise ValueError('Import target SQL archive first')
        validate_binding(json.loads(row[0]),data)
        return bool(db.execute('INSERT OR IGNORE INTO sql_followups VALUES (?,?,?)',(target_digest,digest,json.dumps(data))).rowcount)

def attach(db,digest,data):
    # Separate immutable sources; never overwrite existing counters, never resolve conflicts silently.
    from .knowledge import has_table
    if not has_table(db,'sql_followups'):return data
    found=db.execute('SELECT digest,payload FROM sql_followups WHERE target_digest=? ORDER BY digest',(digest,)).fetchall()
    if not found:return data
    result=dict(data); warnings=[]
    candidates=defaultdict(list)
    for source,payload in found:
        f=json.loads(payload);validate_binding(data,f)
        for name in ('status_identifiers','fault_counters'):
            candidates[name].append((source,f[name]))
    for name,versions in candidates.items():
        if data.get(name):
            warnings.append(name+' already present in target; follow-up sources retained separately');continue
        signatures={json.dumps(sorted(rows,key=lambda r:json.dumps(r,sort_keys=True)),sort_keys=True) for _,rows in versions}
        if len(signatures)!=1:
            warnings.append(name+' conflicting follow-ups; all held');continue
        sources=','.join(source for source,_ in versions)
        result[name]=[dict(r,followup_digest=sources) for r in versions[0][1]]
    result['followup_warnings']=warnings
    return result

def identity_rows(data):
    catalog=defaultdict(set);configs=defaultdict(list)
    for v in data.get('variants',[]):catalog[norm_part(v['diagnum'])].add(v['variant_id'])
    for c in data.get('configs',[]):configs[c['variant_id']].append(c)
    detail={(c['variant_id'],c['config_id']):c for c in data.get('config_details',[])}
    counts=Counter(r['variant_id'] for r in data.get('parameters',[]));out=[]
    for r in data.get('ecu_info',[]):
        if not r['diagnum'].strip():continue
        part=norm_part(r['diagnum']); selected=norm_part(r['variant_id']); ids=catalog.get(selected,set())
        variant=next(iter(ids)) if len(ids)==1 else None
        state='Historical exact catalog association' if part==selected and variant else 'VIDA catalog substitution — hold' if variant else 'Unresolved catalog identity'
        address=[]
        if variant:
            for c in configs[variant]:
                try:
                    if int(c['comm_address'],16)==int(r['ecu_address']):address.append(dict(c,**{k:v for k,v in detail.get((variant,c['config_id']),{}).items() if k not in c}))
                except ValueError:pass
        out.append(dict(r,catalog_variant=variant,state=state,matched_configs=address,definition_rows=counts[variant]))
    return out

def enum_candidate(definition,raw,rows):
    # Operator 1 meaning remains provisional. Hold packed/masked/nonidentity interpretations.
    if definition['datatype'].lower()!='unsigned' or int(definition['bit_offset'])%8 or int(definition['bits'])%8 or definition['scaling'].replace(' ','') not in ('x','x*1'):return None
    labels=set()
    for r in rows:
        if any(r[k]!=definition[k] for k in ('variant_id','block_id','identifier')) or r['operator']!='1':continue
        v=r['compare_value']
        if not re.fullmatch(r'0[xX][0-9A-Fa-f]+|0[bB][01]+',v):continue
        if int(v,0)==raw and r['label'].strip():labels.add(r['label'])
    return next(iter(labels)) if len(labels)==1 else None

def body_samples(data,snapshot,workshop):
    # Explicit historical workshop association; not a same-session identity or live read authorization.
    ids=defaultdict(list);params=defaultdict(list);enums=defaultdict(list);layouts=defaultdict(list)
    for r in identity_rows(data):
        if r['workshop_id']==workshop and r['state']=='Historical exact catalog association' and len(r['matched_configs'])==1:ids[r['ecu']].append(r)
    for p in data.get('parameters',[]):
        if p['parenttype']=='REID':params[(p['variant_id'],norm_id(p['identifier']))].append(p)
    for e in data.get('enum_values',[]):enums[(e['variant_id'],e['block_id'],e['identifier'])].append(e)
    for l in data.get('parameter_layout',[]):layouts[(l['variant_id'],l['block_id'],l['identifier'])].append(l)
    out=[]
    for r in snapshot['parameters']:
        if r['module'] not in ('CCM','REM','PDM','IAM') or len(ids[r['module']])!=1:continue
        i=ids[r['module']][0]; req=r['request'];resp=r['most_common'];vid=i['catalog_variant']
        if int(r['ecu'],16)!=int(i['ecu_address']):continue
        parts=snapshot.get('identities',{}).get(r['ecu'],[])
        if parts and {norm_part(x) for x in parts}!={norm_part(i['diagnum'])}:continue
        if not re.fullmatch(r'A6[0-9A-F]{4}01',req) or not re.fullmatch(r'E6[0-9A-F]+',resp) or resp[:6]!='E6'+req[2:6]:continue
        # Adapt only captured positive-response bytes to the existing pure field decoder.
        for p in params[(vid,request_id(req))]:
            item={'module':r['module'],'request':req,'variant':vid,'block':p['block_id'],'name':p['name'],'unit':p['unit'],'scaling':p['scaling'],'bit_offset':p['bit_offset'],'bits':p['bits']}
            l=layouts[(vid,p['block_id'],p['identifier'])]
            try:
                if len(l)!=1 or l[0]['excluded'].lower() not in ('0','false') or l[0]['composite'].lower() not in ('0','false'):raise ValueError('ambiguous, excluded or composite layout')
                v=decode(p,'22'+req[2:6],'62'+resp[2:]);item.update(value=v['value'],raw=v['raw'],state='Provisional historical layout; '+v['warning'],enum_candidate=enum_candidate(p,v['raw'],enums[(vid,p['block_id'],p['identifier'])]))
            except (ValueError,TypeError,OverflowError) as e:item.update(state='Held: '+str(e))
            out.append(item)
    return out

def open_intelligence(root,path,module=None):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from .investigation import load_imports
    win=tk.Toplevel(root);win.title('Volvo SQL intelligence — offline research');win.geometry('1050x680')
    ttk.Label(win,text='Select SQL source and workshop. Historical cross-reference only; not verified live compatibility.').pack(anchor='w',padx=8,pady=4)
    imports=load_imports(path); box=ttk.Combobox(win,state='readonly',values=[str(m.get('created_utc',''))+' | '+d[:12] for d,m,_ in imports]);box.pack(fill='x',padx=8)
    if imports:box.current(0)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=4)
    ttk.Label(bar,text='Workshop ID:').pack(side='left');work=tk.StringVar();ttk.Entry(bar,textvariable=work,width=12).pack(side='left')
    text=tk.Text(win,wrap='word');scroll=ttk.Scrollbar(win,command=text.yview);text.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');text.pack(fill='both',expand=True,padx=8,pady=4)
    def selected():
        if box.current()<0:raise ValueError('Import an SQL research ZIP first')
        return imports[box.current()]
    def show(mode):
        try:
            d,m,data=selected(); rows=identity_rows(data)
            if mode=='identities': result=[r for r in rows if not module or r['ecu']==module]
            elif mode=='coverage':result={n:data.get(n,[]) for n in ('status','block_type_coverage','profile_join_check','document_applicability')}
            else:
                if not work.get().strip():raise ValueError('Enter an explicit historical workshop ID from the identity view')
                with closing(connect(path)) as db:
                    seed(db);result=[{'snapshot':s,'samples':[r for r in body_samples(data,json.loads(raw),work.get().strip()) if not module or r['module']==module]} for s,raw in db.execute('SELECT digest,evidence FROM sessions ORDER BY started')]
            text.delete('1.0','end');text.insert('end','SOURCE '+d+'\n'+json.dumps(result,indent=2,ensure_ascii=False))
        except (ValueError,OSError,KeyError,TypeError) as e:messagebox.showerror('SQL intelligence',str(e),parent=win)
    def associate():
        try:
            d,_,_=selected();p=filedialog.askopenfilename(parent=win,filetypes=[('Follow-up ZIP','*.zip')]);
            if not p:return
            if not messagebox.askyesno('Confirm same installation','Associate this follow-up with the selected archive from the same VIDA installation? IDs and local timestamps will be checked; vehicle identity is not proven.',parent=win):return
            added=bind(path,d,p);messagebox.showinfo('Follow-up','Associated. Reopen Fault investigation to review raw VIDA labels and counters.' if added else 'Already associated.',parent=win)
        except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:messagebox.showerror('Follow-up',str(e),parent=win)
    for label,fn in [('ECU identities',lambda:show('identities')),('Query coverage',lambda:show('coverage')),('Recorded body samples',lambda:show('samples')),('Associate follow-up ZIP',associate)]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=3)
    if imports:show('identities')
    return win
