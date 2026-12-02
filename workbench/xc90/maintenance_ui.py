"""Offline maintenance center; all edits local, no vehicle access."""
import datetime as dt
import sqlite3
import zipfile
from decimal import Decimal
from pathlib import Path
from . import maintenance as m
from . import db_protection as protection

def open_center(root,path):
    import tkinter as tk
    from tkinter import ttk,messagebox,filedialog
    from .workspace_ui import table
    win=tk.Toplevel(root);win.title('XC90 — Maintenance and reliability center');win.geometry('1040x710');win.minsize(760,500)
    ttk.Label(win,text='Private user-entered records. Dates and miles are manual; due dates are not factory intervals. Evidence links do not prove repair outcomes.',wraplength=950).pack(anchor='w',padx=8,pady=6)
    top=ttk.Frame(win);top.pack(fill='x',padx=8);filter_var=tk.StringVar(value='All');odometer=tk.StringVar();summary=tk.StringVar();search=tk.StringVar()
    ttk.Label(top,text='Filter').pack(side='left');ttk.Combobox(top,textvariable=filter_var,values=('All',)+m.STATUSES,state='readonly',width=14).pack(side='left',padx=5)
    ttk.Label(top,text='Current odometer (mi, optional)').pack(side='left',padx=5);ttk.Entry(top,textvariable=odometer,width=12).pack(side='left')
    ttk.Label(top,text='Search title / parts').pack(side='left',padx=5);ttk.Entry(top,textvariable=search,width=23).pack(side='left')
    ttk.Label(win,textvariable=summary).pack(anchor='w',padx=8)
    tree=table(win,('Title','System','Status','Service date','Miles','Cost USD','Due'),(240,115,95,90,75,80,110));detail=tk.Text(win,height=9,wrap='word');detail.pack(fill='both',expand=True,padx=8,pady=5);detail.configure(state='disabled');records={}
    def error(exc):messagebox.showerror('Maintenance center',str(exc),parent=win)
    def picked():
        selection=tree.selection();return records.get(selection[0]) if selection else None
    def show(*_):
        row=picked();detail.configure(state='normal');detail.delete('1.0','end')
        if row:
            detail.insert('end','Due date: %s | Due miles: %s\n\nParts / consumables:\n%s\n\nNotes / verification:\n%s\n\nEvidence associations:\n'%(row['due_date'] or '—',row['due_mileage'] if row['due_mileage'] is not None else '—',row['parts'],row['notes']))
            for role,kind,key,label in m.links(path,row['id']):detail.insert('end',role+' | '+kind+' | '+label+'\n')
            from .service_operations import history
            ops=[r for r in history(path) if r['job_id']==row['id']]
            if ops:detail.insert('end','\nExternal service-operation records (user reported):\n')
            for op in ops:detail.insert('end',op['recorded_utc']+' | '+op['operation']+' | '+op['evidence']['method']+'\n')
        detail.configure(state='disabled')
    def refresh(*_):
        try:
            mi=m.miles(odometer.get());today=dt.date.today().isoformat();all_rows=m.jobs(path)
            old=tree.selection();tree.delete(*tree.get_children());records.clear()
            for r in all_rows:
                if filter_var.get()!='All' and r['status']!=filter_var.get():continue
                if search.get().casefold() not in ' '.join(str(r[k]) for k in ('title','system','parts','notes')).casefold():continue
                key=str(r['id']);records[key]=r
                cost='' if r['cost_cents'] is None else format(Decimal(r['cost_cents'])/100,'.2f')
                tree.insert('','end',iid=key,values=(r['title'],r['system'],r['status'],r['service_date'] or '',r['mileage'] if r['mileage'] is not None else '',cost,m.due(r,today,mi)))
            summary.set('%d records · %d due · %d completed'%(len(all_rows),sum(m.due(r,today,mi)=='Due' for r in all_rows),sum(r['status']=='Completed' for r in all_rows)))
            if old and old[0] in records:tree.selection_set(old[0])
            show()
        except (OSError,ValueError,sqlite3.Error) as e:error(e)
    def editor(edit=False):
        row=picked() if edit else None
        if edit and not row:return
        dlg=tk.Toplevel(win);dlg.title('Edit repair' if row else 'New maintenance / repair');dlg.transient(win);dlg.grab_set();dlg.columnconfigure(1,weight=1);dlg.geometry('670x620');vars={}
        for i,(k,label) in enumerate([('title','Title'),('system','System'),('status','Status'),('service_date','Service date YYYY-MM-DD'),('mileage','Mileage (mi)'),('cost','Cost (USD)'),('due_date','Due date YYYY-MM-DD'),('due_mileage','Due mileage (mi)')]):
            value=row.get(k) if row else ('Planned' if k=='status' else '')
            if k=='cost' and row:value='' if row['cost_cents'] is None else format(Decimal(row['cost_cents'])/100,'.2f')
            v=tk.StringVar(value='' if value is None else str(value));vars[k]=v;ttk.Label(dlg,text=label).grid(row=i,column=0,sticky='w',padx=8,pady=3)
            w=ttk.Combobox(dlg,textvariable=v,values=m.STATUSES,state='readonly') if k=='status' else ttk.Entry(dlg,textvariable=v);w.grid(row=i,column=1,sticky='ew',padx=8,pady=3)
        texts={}
        for i,(k,label) in enumerate([('parts','Parts / consumables / part numbers'),('notes','Repair notes / verification results')],8):
            ttk.Label(dlg,text=label).grid(row=i,column=0,sticky='nw',padx=8,pady=4);w=tk.Text(dlg,height=5,wrap='word');w.grid(row=i,column=1,sticky='nsew',padx=8,pady=4);dlg.rowconfigure(i,weight=1);w.insert('1.0',row[k] if row else '');texts[k]=w
        def save():
            try:m.save_job(path,{**{k:v.get() for k,v in vars.items()},**{k:w.get('1.0','end-1c') for k,w in texts.items()}},row['id'] if row else None);dlg.destroy();refresh()
            except (OSError,ValueError,sqlite3.Error) as e:messagebox.showerror('Cannot save',str(e),parent=dlg)
        ttk.Button(dlg,text='Save record',command=save).grid(row=10,column=1,sticky='e',padx=8,pady=6)
    def link_editor():
        row=picked()
        if not row:return
        try:opts=m.evidence_options(path)
        except (OSError,ValueError,sqlite3.Error) as e:error(e);return
        dlg=tk.Toplevel(win);dlg.title('Evidence associations — '+row['title']);dlg.geometry('850x500');dlg.transient(win);role=tk.StringVar(value='Reference');ttk.Combobox(dlg,textvariable=role,values=('Before','After','Reference'),state='readonly').pack(anchor='w',padx=8,pady=4)
        available=tk.Listbox(dlg,height=10,exportselection=False);available.pack(fill='both',expand=True,padx=8);current=tk.Listbox(dlg,height=7,exportselection=False);current.pack(fill='both',expand=True,padx=8,pady=4);saved=[]
        for kind,key,label in opts:available.insert('end',kind+' | '+label)
        def reload():
            saved[:]=m.links(path,row['id']);current.delete(0,'end')
            for r,k,key,label in saved:current.insert('end',r+' | '+k+' | '+label)
            show()
        def add():
            if not available.curselection():return
            kind,key,label=opts[available.curselection()[0]]
            try:m.add_link(path,row['id'],role.get(),kind,key);reload()
            except (OSError,ValueError,sqlite3.Error) as e:error(e)
        def remove():
            if not current.curselection():return
            r,k,key,label=saved[current.curselection()[0]];m.remove_link(path,row['id'],r,k,key);reload()
        bar=ttk.Frame(dlg);bar.pack(fill='x',padx=8,pady=5);ttk.Button(bar,text='Link selected evidence',command=add).pack(side='left');ttk.Button(bar,text='Remove selected link',command=remove).pack(side='left',padx=5);reload()
    def choose_file(action):
        try:
            if action=='import':
                p=filedialog.askopenfilename(parent=win,filetypes=[('Maintenance CSV','*.csv')]);
                if p and messagebox.askyesno('Import records','Import exact template records? Exact duplicate rows will be skipped.',parent=win):
                    a,b=m.import_csv(path,p);refresh();messagebox.showinfo('Import','%d added; %d duplicates skipped'%(a,b),parent=win)
            elif action=='template':
                p=filedialog.asksaveasfilename(parent=win,defaultextension='.csv');
                if p:m.template(p)
            elif action=='report':
                p=filedialog.asksaveasfilename(parent=win,defaultextension='.html');
                if p:m.report(path,p,dt.date.today().isoformat(),m.miles(odometer.get()))
        except (OSError,ValueError,sqlite3.Error) as e:error(e)
    def backup(action):
        try:
            if action=='verify':
                p=filedialog.askopenfilename(parent=win,filetypes=[('SQLite database','*.sqlite3')]);
                if p:messagebox.showinfo('Database verification',str(protection.verify(p)),parent=win)
                return
            source=path if action=='backup' else filedialog.askopenfilename(parent=win,filetypes=[('SQLite backup','*.sqlite3')]);
            if not source:return
            dest=filedialog.asksaveasfilename(parent=win,defaultextension='.sqlite3',title='Save NEW database (no overwrite)');
            if dest:messagebox.showinfo('Verified copy',str(protection.copy_verified(source,dest))+'\nOriginal unchanged. Recovery copy is not automatically activated.',parent=win)
        except (OSError,ValueError,sqlite3.Error) as e:error(e)
    def use_recorded_mileage():
        from .recorded_body import load,latest_mileage
        p=filedialog.askopenfilename(parent=win,filetypes=[('VIDA log or capture','*.log *.zip'),('All files','*')])
        if not p:return
        try:
            session,r=latest_mileage(load(p))
            if messagebox.askyesno('Use historical odometer?',f"{r['miles']:,} miles ({r['value']:,} km), recorded {session}, {r['time']}. Confirm it is your vehicle and appropriate for due assessment. This does not change any saved job.",parent=win):
                odometer.set(str(r['miles']));refresh()
        except (OSError,ValueError,sqlite3.Error,zipfile.BadZipFile,KeyError) as e:error(e)
    ttk.Button(top,text='Use recorded DIM',command=use_recorded_mileage).pack(side='left',padx=3)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=3)
    for label,fn in [('New record',lambda:editor()),('Edit',lambda:editor(True)),('Evidence links',link_editor),('CSV template',lambda:choose_file('template')),('Import CSV',lambda:choose_file('import')),('Print HTML report',lambda:choose_file('report'))]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=5)
    for label,fn in [('Create verified backup',lambda:backup('backup')),('Verify database / backup',lambda:backup('verify')),('Recover to new file',lambda:backup('restore')),('Refresh / assess due',refresh)]:ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
    tree.bind('<<TreeviewSelect>>',show);filter_var.trace_add('write',refresh);search.trace_add('write',refresh);refresh();return win
