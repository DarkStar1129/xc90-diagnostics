"""Offline transport simulator UI; no hardware binding or session side effects."""
import json
from .transport_replay import PROFILES,SCENARIOS,load_profile,run_profile,import_bundle

def open_simulator(parent):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    from concurrent.futures import ThreadPoolExecutor
    win=tk.Toplevel(parent);win.title('OFFLINE J2534 transport laboratory');win.geometry('900x580')
    ttk.Label(win,text='SIMULATION ONLY — recorded scoped receive batches; no DLL or vehicle access.').pack(anchor='w',padx=10,pady=8)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=10);profile=ttk.Combobox(bar,values=PROFILES,state='readonly',width=20);profile.current(1);profile.pack(side='left');scenario=ttk.Combobox(bar,values=SCENARIOS,state='readonly',width=20);scenario.current(0);scenario.pack(side='left',padx=8)
    trace=[None];status=tk.StringVar(value='Choose a profile and scenario.');ttk.Label(win,textvariable=status).pack(anchor='w',padx=10,pady=5)
    box=ttk.Frame(win);box.pack(fill='both',expand=True,padx=10,pady=5);tree=ttk.Treeview(box,columns=('target','request','replies','result'),show='headings');scroll=ttk.Scrollbar(box,command=tree.yview);tree.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
    for col,w in [('target',100),('request',90),('replies',65),('result',590)]:tree.heading(col,text=col.title());tree.column(col,width=w,stretch=col=='result')
    detail=tk.Text(win,height=8,wrap='word');detail.pack(fill='x',padx=10,pady=5);results=[];pool=ThreadPoolExecutor(max_workers=1);closing=[False]
    def picked(*_):
        ids=tree.selection()
        if ids:detail.delete('1.0','end');detail.insert('1.0',json.dumps(results[int(ids[0])],indent=2))
    tree.bind('<<TreeviewSelect>>',picked)
    def imported():
        p=filedialog.askopenfilename(parent=win,filetypes=[('Scoped trace JSON','*.json')]);
        if not p:return
        try:
            ts=import_bundle(p)
            idx=1 if len(ts)==1 else simpledialog.askinteger('Trace selection','Choose trace number (1–%d)'%len(ts),minvalue=1,maxvalue=len(ts),parent=win)
            if idx is None:return
            trace[0]=ts[idx-1];status.set('Imported fixture (not hardware); click Run.')
        except (OSError,ValueError,TypeError,KeyError) as e:messagebox.showerror('Import',str(e),parent=win)
    def choose(*_):trace[0]=None;status.set('Bundled profile selected.')
    profile.bind('<<ComboboxSelected>>',choose)
    def run():
        try:t=trace[0] or load_profile(profile.get());s=scenario.get()
        except (OSError,ValueError) as e:messagebox.showerror('Profile',str(e),parent=win);return
        button.configure(state='disabled');status.set('Running offline exchange tests...');future=pool.submit(run_profile,t,s)
        def done():
            if closing[0]:return
            if not future.done():win.after(100,done);return
            button.configure(state='normal')
            try:r=future.result()
            except Exception as e:status.set('Simulation failed: '+str(e));return
            results[:]=r;tree.delete(*tree.get_children());detail.delete('1.0','end')
            for i,x in enumerate(r):tree.insert('','end',iid=str(i),values=(x['target'],x['request'],x['reply_count'],x['result']))
            status.set('%s: %d exchanges; %d received matching reply (negative replies included).'%(s,len(r),sum(bool(x['reply_count']) for x in r)))
        win.after(100,done)
    ttk.Button(bar,text='Import fixture',command=imported).pack(side='left',padx=4);button=ttk.Button(bar,text='Run',command=run);button.pack(side='left',padx=4)
    def close():closing[0]=True;pool.shutdown(wait=False);win.destroy()
    win.protocol('WM_DELETE_WINDOW',close);return win
