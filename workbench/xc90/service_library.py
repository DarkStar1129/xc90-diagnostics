"""Private offline service library. Treat imported XML and ZIP as untrusted data."""
import hashlib, io, json, re, sqlite3, struct, zipfile
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree as ET
from .knowledge import connect

FORMAT='xc90-service-documents-1'
MAX_ITEM=2*1024*1024; MAX_TOTAL=16*1024*1024; MAX_XML=4*1024*1024
VCC=re.compile(r'VCC-[A-Za-z0-9-]{1,48}',re.I)
GRAPHIC=re.compile(r'0900c8af[0-9a-f]{8}',re.I)
MEMBER=re.compile(r'(?:document|graphic)-[0-9]{2}\.bin')

def xml_text(raw):
    if len(raw)>MAX_XML:raise ValueError('XML exceeds size limit')
    # Decode first, including UTF-16, so declaration/entity checks cannot be bypassed by NULs.
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):s=raw.decode('utf-16')
    elif raw.startswith(b'<\x00'):s=raw.decode('utf-16-le')
    elif raw.startswith(b'\x00<'):s=raw.decode('utf-16-be')
    else:s=raw.decode('utf-8-sig')
    if '\x00' in s or re.search(r'<!\s*(?:DOCTYPE|ENTITY)',s,re.I):raise ValueError('XML DTD/entity declarations or NULs prohibited')
    root=ET.fromstring(s)
    # Preserve content, not active markup. Text view is deliberately not a factory layout.
    lines=[' '.join(t.split()) for t in root.itertext() if t.strip()]
    # Distinguish filenames for illustrations from document path IDs.
    refs=set(re.findall(r'(0900c8af[0-9a-f]{8})(?:_[0-9_]+)?\.(?:gif|png|jpe?g)',s,re.I))
    vcc=set(re.findall(r'VCC-[A-Za-z0-9-]{1,48}',s,re.I))
    return '\n'.join(lines), sorted(x.lower() for x in refs), sorted(vcc)

def decode_document(blob):
    if len(blob)>MAX_ITEM:raise ValueError('Document too large')
    if blob.startswith(b'PK\x03\x04'):
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            infos=z.infolist();names=[i.filename for i in infos]
            if len(infos)>24 or len(set(names))!=len(names) or sum(i.file_size for i in infos)>MAX_XML:raise ValueError('Nested document exceeds limits or contains duplicates')
            xml=[i for i in infos if not i.is_dir() and i.filename.lower().endswith('.xml')]
            if not xml:raise ValueError('No XML member in document ZIP')
            parts=[xml_text(z.read(i)) for i in xml]
    else:parts=[xml_text(blob)]
    text='\n\n'.join(p[0] for p in parts)
    if not text.strip():raise ValueError('Document contains no readable text')
    return text,sorted({x for p in parts for x in p[1]}),sorted({x for p in parts for x in p[2]})

def graphic_type(blob):
    if blob.startswith((b'GIF87a',b'GIF89a')) and len(blob)>=10:
        w,h=struct.unpack('<HH',blob[6:10]);kind='gif'
    elif blob.startswith(b'\x89PNG\r\n\x1a\n') and len(blob)>=24 and blob[12:16]==b'IHDR':
        w,h=struct.unpack('>II',blob[16:24]);kind='png'
    elif blob.startswith(b'\xff\xd8\xff'):return 'jpeg' # export only, no native preview
    else:raise ValueError('Unsupported graphic signature')
    if not 0<w<=4096 or not 0<h<=4096 or w*h>8_000_000:raise ValueError('Graphic dimensions exceed preview limits')
    return kind

def read_bundle(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(infos)>13 or len(names)!=len(set(names)) or 'manifest.json' not in names or sum(i.file_size for i in infos)>MAX_TOTAL+128*1024:raise ValueError('Invalid service archive size or members')
        if z.getinfo('manifest.json').file_size>128*1024:raise ValueError('Manifest too large')
        manifest=json.loads(z.read('manifest.json'))
        if not isinstance(manifest,dict) or manifest.get('format')!=FORMAT or not isinstance(manifest.get('items'),list) or not 1<=len(manifest['items'])<=12:raise ValueError('Invalid service archive format')
        expected={'manifest.json'};seen=set();rows=[]
        for entry in manifest['items']:
            if not isinstance(entry,dict):raise ValueError('Invalid item')
            kind=entry.get('kind');ref=entry.get('reference');status=entry.get('status')
            pattern={'document':VCC,'graphic':GRAPHIC}.get(kind)
            if not pattern or not isinstance(ref,str) or not pattern.fullmatch(ref) or (kind,ref.upper()) in seen or status not in ('ok','error'):raise ValueError('Invalid or duplicate item identity')
            seen.add((kind,ref.upper()))
            if status=='error':continue
            member=entry.get('member','')
            if not isinstance(member,str) or not MEMBER.fullmatch(member) or not member.startswith(kind+'-') or member in expected or member not in names:raise ValueError('Invalid item member')
            expected.add(member)
            info=z.getinfo(member)
            if not 0<info.file_size<=MAX_ITEM or entry.get('size')!=info.file_size:raise ValueError('Binary item size mismatch')
            blob=z.read(member);digest=hashlib.sha256(blob).hexdigest()
            if entry.get('sha256')!=digest:raise ValueError('Binary item digest mismatch')
            meta={k:str(entry.get(k,''))[:4096] for k in ('kind','reference','document_id','title','path','applicability')}
            meta['sha256']=digest;meta['text']='';meta['graphics']=[];meta['references']=[];meta['decode_error']='';meta['media']=''
            try:
                if kind=='document':meta['text'],meta['graphics'],meta['references']=decode_document(blob)
                else:meta['media']=graphic_type(blob)
            except (ValueError,UnicodeError,ET.ParseError,zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc:meta['decode_error']=str(exc)[:500]
            rows.append((meta,blob))
        if set(names)!=expected:raise ValueError('Unexpected archive members')
    # Exact export identity, including manifest metadata; avoid merging different profiles.
    digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=True).encode()).hexdigest()
    return digest,manifest,rows

def schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS service_bundles (digest TEXT PRIMARY KEY, manifest TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS service_items (bundle TEXT NOT NULL REFERENCES service_bundles(digest), kind TEXT NOT NULL, reference TEXT NOT NULL, metadata TEXT NOT NULL, body TEXT NOT NULL, raw BLOB NOT NULL, PRIMARY KEY(bundle,kind,reference))')

def ingest(path,archive):
    digest,manifest,rows=read_bundle(archive)
    with closing(connect(path)) as db,db:
        schema(db)
        added=db.execute('INSERT OR IGNORE INTO service_bundles VALUES (?,?)',(digest,json.dumps(manifest,ensure_ascii=True))).rowcount
        if added:
            for m,blob in rows:
                db.execute('INSERT INTO service_items VALUES (?,?,?,?,?,?)',(digest,m['kind'],m['reference'],json.dumps({k:v for k,v in m.items() if k!='text'},ensure_ascii=True),m['text'],blob))
    return {'added':bool(added),'bundle':digest,'items':len(rows),'failed_queries':sum(x['status']=='error' for x in manifest['items']),'decode_errors':sum(bool(m['decode_error']) for m,_ in rows)}

def search(path,term='',limit=500):
    words=term.lower().split()[:12];limit=max(1,min(int(limit),500))
    with closing(connect(path)) as db,db:
        schema(db)
        where=' AND '.join("instr(lower(metadata || ' ' || body),?)>0" for _ in words) or '1=1'
        rows=db.execute('SELECT bundle,metadata FROM service_items WHERE '+where+' ORDER BY reference,bundle LIMIT ?',(*words,limit)).fetchall()
    return [dict(json.loads(m),bundle=b) for b,m in rows]

def archive_history(path):
    with closing(connect(path)) as db,db:
        schema(db)
        return [(digest,json.loads(m)) for digest,m in db.execute('SELECT digest,manifest FROM service_bundles ORDER BY rowid DESC LIMIT 100')]

def get_item(path,bundle,kind,reference):
    with closing(connect(path)) as db,db:
        schema(db);row=db.execute('SELECT metadata,body,raw FROM service_items WHERE bundle=? AND kind=? AND reference=?',(bundle,kind,reference)).fetchone()
    if not row:raise ValueError('Item not found')
    m=json.loads(row[0]);m['text']=row[1];return m,row[2]

def open_library(root,path,initial_query=""):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    from .workspace_ui import table
    import base64
    win=tk.Toplevel(root);win.title('XC90 — private service library');win.geometry('1000x730');win.minsize(720,500)
    ttk.Label(win,text='Private local reference library — verify engine, transmission, market and chassis applicability in VIDA. Plain text is not a complete repair procedure.',wraplength=900).pack(anchor='w',padx=8,pady=6)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8);q=tk.StringVar(value=initial_query);ttk.Label(bar,text='Search title / text / VCC').pack(side='left');ttk.Entry(bar,textvariable=q,width=35).pack(side='left',padx=5);summary=tk.StringVar();ttk.Label(win,textvariable=summary).pack(anchor='w',padx=8)
    tree=table(win,('Reference','Title / type','Archive','Status'),(130,370,100,150)); detail=tk.Text(win,height=18,wrap='word');detail.pack(fill='both',expand=True,padx=8,pady=5);detail.configure(state='disabled');rows=[]
    def refresh(*_):
        try: rows[:]=search(path,q.get())
        except (OSError,ValueError,sqlite3.Error) as exc:messagebox.showerror('Service library',str(exc),parent=win);return
        tree.delete(*tree.get_children());summary.set('%d results (maximum 500); only locally imported files'%len(rows))
        for i,m in enumerate(rows):tree.insert('','end',iid=str(i),values=(m['reference'],m['title'] or m['kind'],m['bundle'][:12],'Needs review' if m['decode_error'] else 'Imported'))
        show()
    def selected():
        s=tree.selection();return rows[int(s[0])] if s else None
    def show(*_):
        m=selected();detail.configure(state='normal');detail.delete('1.0','end')
        if m:
            try:
                d,_=get_item(path,m['bundle'],m['kind'],m['reference']);detail.insert('end',d['reference']+' | '+d['title']+'\n'+d['applicability']+'\nSource archive: '+m['bundle']+'\nSHA-256: '+d['sha256']+'\nGraphic references (not necessarily extracted): '+', '.join(d['graphics'])+'\nVCC references: '+', '.join(d['references'])+'\n'+('Decode held: '+d['decode_error'] if d['decode_error'] else d['text'] or 'Graphic: '+d['media']))
            except (OSError,ValueError,sqlite3.Error) as exc:detail.insert('end',str(exc))
        detail.configure(state='disabled')
    def load():
        f=filedialog.askopenfilename(parent=win,filetypes=[('Service ZIP','*.zip')]);
        if not f:return
        try:r=ingest(path,f);messagebox.showinfo('Import',json.dumps(r,indent=2),parent=win);refresh()
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,sqlite3.Error,RuntimeError) as exc:messagebox.showerror('Import refused',str(exc),parent=win)
    def preview():
        m=selected()
        if not m or m['kind']!='graphic' or m['media'] not in ('gif','png') or m['decode_error']:return
        try:
            d,blob=get_item(path,m['bundle'],m['kind'],m['reference']);p=tk.Toplevel(win);p.title('Graphic '+d['reference']+' — applicability unverified');im=tk.PhotoImage(data=base64.b64encode(blob).decode('ascii'));scale=max(1,(max(im.width(),im.height())+899)//900);im=im.subsample(scale);label=ttk.Label(p,image=im);label.image=im;label.pack()
        except (OSError,ValueError,sqlite3.Error,tk.TclError) as exc:messagebox.showerror('Preview',str(exc),parent=win)
    def history():
        try:
            h=archive_history(path);w=tk.Toplevel(win);w.title('Service extraction history');w.geometry('760x480');t=tk.Text(w,wrap='word');t.pack(fill='both',expand=True);t.insert('end','\n\n'.join(d+'\n'+json.dumps(m,indent=2,ensure_ascii=False) for d,m in h) or 'No imports');t.configure(state='disabled')
        except (OSError,ValueError,sqlite3.Error) as exc:messagebox.showerror('History',str(exc),parent=win)
    def save_raw():
        m=selected()
        if not m:return
        ext={'gif':'.gif','png':'.png','jpeg':'.jpg'}.get(m['media'],'.bin');f=filedialog.asksaveasfilename(parent=win,initialfile=m['reference']+ext,defaultextension=ext)
        if not f:return
        try:
            _,blob=get_item(path,m['bundle'],m['kind'],m['reference']);
            with open(f,'xb') as out:out.write(blob)
        except (OSError,ValueError,sqlite3.Error) as exc:messagebox.showerror('Save refused',str(exc),parent=win)
    ttk.Button(bar,text='Import service ZIP',command=load).pack(side='left',padx=3);ttk.Button(bar,text='Preview graphic',command=preview).pack(side='left',padx=3);ttk.Button(bar,text='Save original privately',command=save_raw).pack(side='left',padx=3);ttk.Button(bar,text='History',command=history).pack(side='left',padx=3);tree.bind('<<TreeviewSelect>>',show);q.trace_add('write',refresh);refresh();return win
