"""Offline reliability workspace, using Tk and local database only."""
import json, sqlite3, math
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from . import reliability as r, event_analysis as ea, maintenance as m
from .transport_replay import PROFILES,SCENARIOS

def open_reliability(parent,path):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    win=tk.Toplevel(parent);win.title('Diagnostic reliability and analytics — OFFLINE');win.geometry('990x650')
    ttk.Label(win,text='Recorded evidence only • No new diagnostic requests • Private data').pack(anchor='w',padx=10,pady=6)
    tabs=ttk.Notebook(win);tabs.pack(fill='both',expand=True,padx=10,pady=5)
    def tab(name):f=ttk.Frame(tabs,padding=8);tabs.add(f,text=name);return f
    def error(e):messagebox.showerror('Offline operation',str(e),parent=win)
    def guarded(fn):
        def run():
            try:fn()
            except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as e:error(e)
        return run
    def text(f):
        t=tk.Text(f,wrap='none',height=12);t.pack(fill='both',expand=True,pady=4);return t
    def settext(t,s):t.delete('1.0','end');t.insert('1.0',s)
    def button(f,label,fn):return ttk.Button(f,text=label,command=guarded(fn))
    f=tab('Timeline / gauges');bar=ttk.Frame(f);bar.pack(fill='x');profiles=[ea.load_profile('nov28_off'),ea.load_profile('nov28_idle')];a=tk.StringVar(value='nov28_off');b=tk.StringVar(value='nov28_idle');signal=tk.StringVar();gap=tk.StringVar(value='5');choices=[]
    for var in (a,b):ttk.Combobox(bar,textvariable=var,values=PROFILES,state='readonly',width=18).pack(side='left',padx=3)
    def use_profiles():profiles[:]=[ea.load_profile(a.get()),ea.load_profile(b.get())];refresh()
    button(bar,'Load profiles',use_profiles).pack(side='left')
    def file_slot(i):
        p=filedialog.askopenfilename(parent=win,filetypes=[('Workbench export','*.json')]);
        if p:profiles[i]=r.load_recording(p);refresh()
    button(bar,'Load before JSON',lambda:file_slot(0)).pack(side='left',padx=4);button(bar,'Load after JSON',lambda:file_slot(1)).pack(side='left')
    line=ttk.Frame(f);line.pack(fill='x',pady=6);sel=ttk.Combobox(line,textvariable=signal,state='readonly',width=55);sel.pack(side='left');ttk.Label(line,text='Gap seconds').pack(side='left',padx=5);ttk.Entry(line,textvariable=gap,width=6).pack(side='left');
    labels=tk.StringVar();ttk.Label(f,textvariable=labels,wraplength=900).pack(anchor='w');canvas=tk.Canvas(f,height=255,background='#f2f4f7');canvas.pack(fill='both',expand=True);summary=tk.StringVar();ttk.Label(f,textvariable=summary,wraplength=900).pack(anchor='w',pady=6)
    gbar=ttk.Frame(f);gbar.pack(fill='x');gmin=tk.StringVar(value='');gmax=tk.StringVar(value='');ttk.Label(gbar,text='Gauge range (blank = recorded range)').pack(side='left');ttk.Entry(gbar,textvariable=gmin,width=9).pack(side='left',padx=3);ttk.Entry(gbar,textvariable=gmax,width=9).pack(side='left',padx=3);gauge=tk.Canvas(f,height=70,background='#f2f4f7');gauge.pack(fill='x')
    def draw(*_):
        if signal.get() not in [label for label,k in choices]:return
        k=dict(choices)[signal.get()];x,y=[r.timeline(p,k,float(gap.get())) for p in profiles];canvas.delete('all');w=max(canvas.winfo_width(),300);h=max(canvas.winfo_height(),180);pts=x['samples']+y['samples'];
        if not pts:return
        xmax=max(t for t,v in pts) or 1;lo=min(v for t,v in pts);hi=max(v for t,v in pts);span=hi-lo or 1
        canvas.create_text(8,8,text=k[0]+' ('+k[1]+') — '+k[2],anchor='nw');canvas.create_line(50,32,50,h-30,w-20,h-30,fill='#627488');canvas.create_text(46,32,text='%.4g'%hi,anchor='e');canvas.create_text(46,h-30,text='%.4g'%lo,anchor='e');canvas.create_text(w-20,h-10,text='%.1fs'%xmax,anchor='e')
        for data,color in [(x,'#2464a0'),(y,'#a36315')]:
            for t,v in data['samples'][::max(1,math.ceil(len(data['samples'])/2500))]:
                px=50+t/xmax*(w-70);py=h-30-(v-lo)/span*(h-62);canvas.create_oval(px-2,py-2,px+2,py+2,fill=color,outline='')
        stats=[]
        for label,data in [('Before (blue)',x),('After (orange)',y)]:
            s=data['stats'];stats.append(label+(': last %.5g %s | range %.5g–%.5g | %d samples | %d gaps'%(s['last'],k[1],s['min'],s['max'],s['count'],len(data['gaps'])) if s else ': missing'))
        summary.set('\n'.join(stats)+'\nPlot displays up to 2,500 points per series; statistics use all samples. No interpolation.')
        gauge.delete('all');gl=float(gmin.get()) if gmin.get() else lo;gh=float(gmax.get()) if gmax.get() else (hi if hi>lo else lo+1)
        gw=max(gauge.winfo_width(),300);left,right=110,gw-125
        for i,(data,color,label) in enumerate([(x,'#2464a0','Before'),(y,'#a36315','After')]):
            yy=18+i*30;gauge.create_text(8,yy,text=label,anchor='w');gauge.create_rectangle(left,yy-7,right,yy+7,fill='#d6dee7',outline='')
            if data['stats']:
                v=data['stats']['last'];fraction=r.gauge_fraction(v,gl,gh);gauge.create_rectangle(left,yy-7,left+fraction*(right-left),yy+7,fill=color,outline='');gauge.create_text(right+6,yy,text='%.5g %s%s'%(v,k[1],' *' if not gl<=v<=gh else ''),anchor='w')
            else:gauge.create_text(right+6,yy,text='Missing',anchor='w')
        gauge.create_text(left,65,text='%.4g to %.4g (display range; * outside)'%(gl,gh),anchor='w',font=('TkDefaultFont',8))
    def refresh():
        keys=sorted(set(ea.series(profiles[0]['samples']))|set(ea.series(profiles[1]['samples'])));choices[:]=[(' | '.join(k),k) for k in keys];sel.configure(values=[x[0] for x in choices]);signal.set(choices[0][0] if choices else '');labels.set('Before: '+profiles[0]['label']+' | After: '+profiles[1]['label']);draw()
    sel.bind('<<ComboboxSelected>>',lambda _:guarded(draw)());button(line,'Refresh plot',draw).pack(side='left',padx=5);button(gbar,'Apply gauge range',draw).pack(side='left',padx=5)
    def resize(_):
        try:draw()
        except (ValueError,TypeError):pass
    canvas.bind('<Configure>',resize);refresh()
    f=tab('Repair comparison');bar=ttk.Frame(f);bar.pack(fill='x');job=tk.StringVar();jobmap={};jobbox=ttk.Combobox(bar,textvariable=job,state='readonly',width=40);jobbox.pack(side='left');out=text(f)
    def jobs_refresh():
        jobmap.clear();jobmap.update({str(x['id'])+' | '+x['title']:x['id'] for x in m.jobs(path)});jobbox.configure(values=list(jobmap));job.set(next(iter(jobmap),''));settext(out,'Select a repair and link explicit before / after Workbench JSON exports.');
    def getjob():
        if job.get() not in jobmap:raise ValueError('Create/select a maintenance record first')
        return jobmap[job.get()]
    def link(role):
        j=getjob();p=filedialog.askopenfilename(parent=win,filetypes=[('Workbench JSON','*.json')]);
        if p and messagebox.askyesno('Associate recording','Link this file as '+role+' (replaces previous link for this role)?',parent=win):r.associate(path,j,role,p);show_links()
    def show_links():settext(out,'\n'.join(role+' | '+label+' | '+digest for role,digest,label,p in r.associations(path,getjob())) or 'No recordings linked.')
    def comparison():
        links={x[0]:x for x in r.associations(path,getjob())}
        if set(links)!= {'Before','After'}:raise ValueError('Both recordings required')
        report=r.compare(r.linked_profile(links['Before']),r.linked_profile(links['After']));settext(out,json.dumps(report,indent=2))
    for label,fn in [('Refresh jobs',jobs_refresh),('Link before',lambda:link('Before')),('Link after',lambda:link('After')),('Show links',show_links),('Compare',comparison)]:button(bar,label,fn).pack(side='left',padx=3)
    jobs_refresh()
    f=tab('Parts inventory');bar=ttk.Frame(f);bar.pack(fill='x');tree=ttk.Treeview(f,columns=('number','desc','brand','qty','cost','job'),show='headings');tree.pack(fill='both',expand=True,pady=4)
    for col,w in [('number',125),('desc',270),('brand',120),('qty',55),('cost',85),('job',65)]:tree.heading(col,text=col.title());tree.column(col,width=w)
    inventory={}
    def part_refresh():
        inventory.clear();inventory.update({str(p['id']):p for p in r.parts(path)});tree.delete(*tree.get_children())
        for k,p in inventory.items():tree.insert('','end',iid=k,values=(p['part_number'],p['description'],p['brand'],p['quantity'],'' if p['cost_cents'] is None else '%.2f'%(p['cost_cents']/100),p['job_id'] or ''))
    def edit_part(edit=False):
        p=inventory.get(tree.selection()[0]) if edit and tree.selection() else None
        if edit and not p:return
        d=tk.Toplevel(win);d.title('Part record');d.transient(win);d.grab_set();vs={};
        for i,k in enumerate(('part_number','description','brand','quantity','cost','job_id','notes')):
            val=p.get(k,'') if p else ('1' if k=='quantity' else '')
            if k=='cost' and p:val='' if p['cost_cents'] is None else '%.2f'%(p['cost_cents']/100)
            v=tk.StringVar(value='' if val is None else str(val));vs[k]=v;ttk.Label(d,text=k.replace('_',' ').title()).grid(row=i,column=0,padx=8,pady=4);ttk.Entry(d,textvariable=v,width=48).grid(row=i,column=1,padx=8)
        def save():
            data={k:v.get() for k,v in vs.items()};data['job_id']=int(data['job_id']) if data['job_id'] else None;r.save_part(path,data,p['id'] if p else None);d.destroy();part_refresh()
        button(d,'Save part',save).grid(row=8,column=1,pady=7)
    for label,fn in [('Add part',edit_part),('Edit selected',lambda:edit_part(True)),('Refresh',part_refresh)]:button(bar,label,fn).pack(side='left',padx=4)
    part_refresh()
    f=tab('Backup history');bar=ttk.Frame(f);bar.pack(fill='x');listing=tk.Listbox(f);listing.pack(fill='both',expand=True,pady=5);backups=[];report=tk.StringVar();ttk.Label(f,textvariable=report,wraplength=900).pack(anchor='w')
    def backup_refresh():
        backups[:]=r.backup_history(path);listing.delete(0,'end')
        for row in backups:listing.insert('end',row[1]+' | '+row[2]+' | '+str(row[4])+' bytes')
    def create():
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.sqlite3');
        if p:report.set(str(r.backup(path,p)));backup_refresh()
    def verify():
        if listing.curselection():report.set(str(r.verify_backup(backups[listing.curselection()[0]])))
    button(bar,'Create tracked backup',create).pack(side='left');button(bar,'Verify selected hash and DB',verify).pack(side='left',padx=6);button(bar,'Refresh',backup_refresh).pack(side='left');backup_refresh()
    f=tab('Isolated simulator');bar=ttk.Frame(f);bar.pack(fill='x');pr=tk.StringVar(value='nov28_off');sc=tk.StringVar(value='recorded');ttk.Combobox(bar,textvariable=pr,values=PROFILES,state='readonly').pack(side='left');ttk.Combobox(bar,textvariable=sc,values=SCENARIOS,state='readonly').pack(side='left',padx=5);simout=text(f);pool=ThreadPoolExecutor(max_workers=1);closing=[False]
    def simrun():
        run.configure(state='disabled');settext(simout,'Running offline fake-driver worker (30 second timeout)...');future=pool.submit(r.isolated_replay,pr.get(),sc.get())
        def poll():
            if closing[0]:return
            if not future.done():win.after(100,poll);return
            run.configure(state='normal')
            try:settext(simout,json.dumps(future.result(),indent=2))
            except Exception as e:settext(simout,'Worker failed: '+str(e))
        win.after(100,poll)
    run=button(bar,'Run isolated replay',simrun);run.pack(side='left');ttk.Label(f,text='Only the Python fake-driver worker is isolated; real Mongoose DLL remains on the existing path.').pack(anchor='w')
    def close():closing[0]=True;pool.shutdown(wait=False);win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);return win
