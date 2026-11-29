"""Search imported VIDA document metadata. No document content execution or fetching."""
from .investigation import load_imports

def search(data,term):
    words=term.casefold().split()
    return [r for r in data.get('document_catalog',[]) if all(w in ' '.join(r.get(k,'') for k in ('vcc_number','title','path')).casefold() for w in words)]

def open_catalog(root,path,initial_query=""):
    import tkinter as tk
    from .service_library import VCC
    from tkinter import ttk,messagebox
    from .workspace_ui import table
    imports=load_imports(path);imports=[x for x in imports if 'document_catalog' in x[2]]
    if not imports:messagebox.showinfo('Service catalog','Import a Collector 0.4.6 service research ZIP with a successful document_catalog query.');return
    win=tk.Toplevel(root);win.title('XC90 — local service document catalog');win.geometry('920x590');ttk.Label(win,text='Model/year-filtered metadata only; engine, transmission, market and exact procedure applicability are not verified.').pack(anchor='w',padx=8,pady=6)
    archive=ttk.Combobox(win,state='readonly',values=[str(m.get('created_utc','unknown'))+' | '+d[:12] for d,m,_ in imports]);archive.pack(fill='x',padx=8);archive.current(0);q=tk.StringVar(value=initial_query);entry=ttk.Entry(win,textvariable=q);entry.pack(fill='x',padx=8,pady=6);summary=tk.StringVar();ttk.Label(win,textvariable=summary).pack(anchor='w',padx=8);tree=table(win,('VCC reference','Title','Document ID','Path'),(150,360,100,250));
    def refresh(*_):
        data=imports[archive.current()][2];rows=search(data,q.get());tree.delete(*tree.get_children());total=data.get('document_count',[]);summary.set('%d matching / %d exported; database count: %s'%(len(rows),len(data['document_catalog']),total[0]['document_count'] if total else 'not exported'))
        for r in rows:tree.insert('','end',values=(r['vcc_number'],r['title'],r['document_id'],r['path']))
    def copy_command():
        selected=tree.selection();refs=list(dict.fromkeys(str(tree.item(i,'values')[0]) for i in selected))
        if not refs or len(refs)>12 or any(not VCC.fullmatch(r) for r in refs):
            messagebox.showinfo('Select documents','Select 1–12 valid VCC references. Use Ctrl-click for multiple rows.',parent=win);return
        command='EXTRACT_SERVICE_DOCUMENTS.bat '+ ' '.join('--vcc '+r for r in refs)
        win.clipboard_clear();win.clipboard_append(command);messagebox.showinfo('Command copied','Run in Collector 0.4.7 directory with the vehicle disconnected. Private local export only.',parent=win)
    ttk.Button(win,text='Copy selected VCC extraction command',command=copy_command).pack(anchor='w',padx=8,pady=5)
    archive.bind('<<ComboboxSelected>>',refresh);q.trace_add('write',refresh);refresh();return win
