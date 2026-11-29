"""Tk research workspace. No vehicle commands or live configuration changes."""
import csv
import json
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from . import workspace as w
from .definition_engine import PROFILES

def table(parent, columns, widths):
    frame=ttk.Frame(parent); frame.pack(fill='both',expand=True)
    tree=ttk.Treeview(frame,columns=columns,show='headings',height=12)
    for c,width in zip(columns,widths): tree.heading(c,text=c);tree.column(c,width=width,minwidth=55,stretch=True)
    v=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); h=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
    tree.configure(yscrollcommand=v.set,xscrollcommand=h.set);tree.grid(row=0,column=0,sticky='nsew');v.grid(row=0,column=1,sticky='ns');h.grid(row=1,column=0,sticky='ew');frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
    return tree

def open_workspace(root,path,module=None):
    try: rows=w.catalog(path)
    except (OSError,ValueError,sqlite3.Error) as exc: messagebox.showerror('Research workspace',str(exc));return
    if module is not None:
        from .integrated import module_matches
        rows=module_matches(rows,module)
    win=tk.Toplevel(root);win.title('XC90 | Offline diagnostic workspace');win.geometry('1000x650');win.minsize(760,480)
    ttk.Label(win,text='DIAGNOSTIC RESEARCH  /  OFFLINE ONLY'+(' / '+module if module else ''),font=('Segoe UI',13,'bold')).pack(anchor='w',padx=12,pady=(12,2))
    ttk.Label(win,text='Database matches are provisional; favorites never enable live reads. Recorded values are historical.').pack(anchor='w',padx=12,pady=(0,8))
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=12,pady=(0,12))
    lib=ttk.Frame(tabs,padding=8);dash=ttk.Frame(tabs,padding=8);tabs.add(lib,text='Measurement library');tabs.add(dash,text='Recorded comparison')
    bar=ttk.Frame(lib);bar.pack(fill='x',pady=(0,6));q=tk.StringVar();preset=tk.StringVar(value='All');only=tk.BooleanVar();count=tk.StringVar()
    ttk.Label(bar,text='Search').pack(side='left');ttk.Entry(bar,textvariable=q,width=26).pack(side='left',padx=5);ttk.Combobox(bar,textvariable=preset,values=tuple(w.PRESETS),state='readonly',width=20).pack(side='left');ttk.Checkbutton(bar,text='Favorites only',variable=only).pack(side='left',padx=5)
    ttk.Label(lib,textvariable=count).pack(anchor='w')
    tree=table(lib,('Fav','Module','Measurement','Identifier','Variant','Unit','Evidence'),(45,90,280,95,75,65,150));detail_frame=ttk.Frame(lib);detail_frame.pack(fill='x',pady=6);detail=tk.Text(detail_frame,height=9,wrap='word');detail.pack(side='left',fill='both',expand=True);scroll=ttk.Scrollbar(detail_frame,command=detail.yview);scroll.pack(side='right',fill='y');detail.configure(state='disabled',yscrollcommand=scroll.set);bykey={r['key']:r for r in rows}
    def selected():
        sel=tree.selection();return bykey.get(sel[0]) if sel else None
    def show_detail(event=None):
        r=selected();detail.configure(state='normal');detail.delete('1.0','end')
        if r:
            d=r['definition'];detail.insert('end','%s | %s | %s\n%s\nMatched snapshots: %s; source imports: %s\n%s'%(r['name'],r['state'],r['part'],r['ecu_name'],r['matched_count'],len(r['imports']),json.dumps(d,ensure_ascii=False,indent=2) if d else 'No identity/address-matched definition exported.'))
            for digest,request,preview in r['sample_previews']:
                detail.insert('end','\nHistorical most-common sample %s %s: %s'%(digest[:12],request,preview))
        detail.configure(state='disabled')
    def refresh(*args):
        previous=tree.selection();tree.delete(*tree.get_children());filtered=w.filter_rows(rows,q.get(),preset.get(),only.get());count.set('%d of %d records | metadata may be unassigned; see All'%(len(filtered),len(rows)))
        for r in filtered: tree.insert('','end',iid=r['key'],values=('Yes' if r['favorite'] else '',r['module'],r['name'],r['identifier'],r['variant'],r['unit'],r['state']))
        if previous and tree.exists(previous[0]): tree.selection_set(previous[0])
        show_detail()
    def favorite():
        r=selected()
        if not r:return
        try:w.set_favorite(path,r['key'],not r['favorite'])
        except (OSError,ValueError,sqlite3.Error) as exc:messagebox.showerror('Favorite',str(exc),parent=win);return
        r['favorite']=not r['favorite'];refresh()
    tree.bind('<<TreeviewSelect>>',show_detail);ttk.Button(bar,text='Toggle favorite',command=favorite).pack(side='right');q.trace_add('write',refresh);preset.trace_add('write',refresh);only.trace_add('write',refresh);refresh()
    row=ttk.Frame(dash);row.pack(fill='x',pady=(0,8));a=tk.StringVar(value='nov28_off');b=tk.StringVar(value='nov28_idle')
    for label,var in (('Session A',a),('Session B',b)):
        ttk.Label(row,text=label).pack(side='left',padx=4);ttk.Combobox(row,textvariable=var,values=PROFILES,state='readonly',width=17).pack(side='left')
    ttk.Label(dash,text='Last observed values, not simultaneous readings. Select a row for sample ranges and a timestamp-based plot.').pack(anchor='w')
    comp=table(dash,('Measurement','Unit','A last','B last','B − A','Samples A/B'),(280,65,100,100,100,110));info=tk.StringVar();ttk.Label(dash,textvariable=info,wraplength=900).pack(anchor='w',pady=5);canvas=tk.Canvas(dash,height=150,background='#f2f6fa',highlightthickness=0);canvas.pack(fill='x');data=[]
    def fmt(v):return '—' if v is None else '%.5g'%v
    def plot(event=None):
        canvas.delete('all');sel=comp.selection()
        if not sel:info.set('Select a recorded measurement.');return
        r=data[int(sel[0])];key=(r['name'],r['unit']);groups=[w.series(p).get(key,[]) for p in (a.get(),b.get())];allvals=[v for g in groups for _,v in g]
        if not allvals:return
        info.set(' | '.join('%s: %s'%(label,('min %s, max %s, mean %s, n=%s'%(fmt(s['minimum']),fmt(s['maximum']),fmt(s['average']),s['count'])) if s else 'not recorded') for label,s in [('A',r['a']),('B',r['b'])]))
        width=max(300,canvas.winfo_width());height=max(100,canvas.winfo_height());lo=min(allvals);hi=max(allvals);span=hi-lo or 1;max_t=max([max((t-g[0][0]).total_seconds() for t,_ in g) for g in groups if g]+[1]);canvas.create_text(5,8,anchor='nw',text='A blue / B orange | elapsed seconds from first sample of each series | dots only')
        for g,color in zip(groups,('#2466a1','#b66b10')):
            for t,v in g:
                x=45+(width-65)*(t-g[0][0]).total_seconds()/max_t;y=height-20-(height-45)*(v-lo)/span;canvas.create_oval(x-3,y-3,x+3,y+3,fill=color,outline='')
        canvas.create_text(5,27,anchor='nw',text=fmt(hi));canvas.create_text(5,height-20,anchor='nw',text=fmt(lo));canvas.create_text(width-8,height-6,anchor='e',text=fmt(max_t)+' s')
    def compare(*args):
        data[:]=w.comparison(a.get(),b.get());comp.delete(*comp.get_children())
        for i,r in enumerate(data):comp.insert('','end',iid=str(i),values=(r['name'],r['unit'],fmt(r['a']['last'] if r['a'] else None),fmt(r['b']['last'] if r['b'] else None),fmt(r['delta']),'%s / %s'%(r['a']['count'] if r['a'] else 0,r['b']['count'] if r['b'] else 0)))
        plot()
    def export():
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.csv',initialfile='recorded-comparison.csv',filetypes=[('CSV','*.csv')]);
        if not path:return
        try:
            with open(path,'x',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f);writer.writerow(('measurement','unit','profile_a','profile_b','last_a','last_b','delta_b_minus_a','samples_a','samples_b'))
                for r in data:writer.writerow((r['name'],r['unit'],a.get(),b.get(),r['a']['last'] if r['a'] else '',r['b']['last'] if r['b'] else '',r['delta'] if r['delta'] is not None else '',r['a']['count'] if r['a'] else 0,r['b']['count'] if r['b'] else 0))
        except OSError as exc:messagebox.showerror('Export',str(exc),parent=win)
    ttk.Button(row,text='Export new CSV',command=export).pack(side='right');a.trace_add('write',compare);b.trace_add('write',compare);comp.bind('<<TreeviewSelect>>',plot);canvas.bind('<Configure>',plot);compare();return win
