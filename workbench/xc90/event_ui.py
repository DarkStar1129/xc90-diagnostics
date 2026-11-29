"""Recorded dashboard and event analysis UI. Offline only."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import event_analysis as a
from .definition_engine import PROFILES
from .workspace_ui import table

def open_events(root,path):
    win=tk.Toplevel(root);win.title('XC90 — Recorded dashboards and event analysis (OFFLINE)');win.geometry('1050x720');win.minsize(780,540)
    state={'profile':a.load_profile('nov28_off'),'other':a.load_profile('nov28_idle'),'events':[],'rule':None,'manual':None}
    ttk.Label(win,text='HISTORICAL / OFFLINE — thresholds are user-defined research settings, not Volvo limits. No live polling.').pack(anchor='w',padx=10,pady=5)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8);profile=tk.StringVar(value='nov28_off');other=tk.StringVar(value='nov28_idle');preset=tk.StringVar(value='Electrical');status=tk.StringVar();trigger=tk.StringVar();direction=tk.StringVar(value='below')
    ttk.Label(bar,text='Session A').pack(side='left');pa=ttk.Combobox(bar,textvariable=profile,values=PROFILES,state='readonly',width=15);pa.pack(side='left',padx=3)
    ttk.Label(bar,text='Overlay B').pack(side='left');pb=ttk.Combobox(bar,textvariable=other,values=PROFILES,state='readonly',width=15);pb.pack(side='left',padx=3)
    ttk.Label(bar,text='Preset').pack(side='left');pc=ttk.Combobox(bar,textvariable=preset,values=list(a.presets(path)),state='readonly',width=18);pc.pack(side='left',padx=3)
    ttk.Label(win,textvariable=status,wraplength=950).pack(anchor='w',padx=10,pady=3)
    dash=ttk.Frame(win);dash.pack(fill='x',padx=8);canvas=tk.Canvas(win,height=160,bg='#f0f4f8',highlightthickness=0);canvas.pack(fill='x',padx=8,pady=4)
    rulebar=ttk.Frame(win);rulebar.pack(fill='x',padx=8);ttk.Label(rulebar,text='Signal').grid(row=0,column=0,sticky='w');sig=ttk.Combobox(rulebar,textvariable=trigger,state='readonly',width=43);sig.grid(row=0,column=1,columnspan=3,sticky='ew',padx=3);ttk.Combobox(rulebar,textvariable=direction,values=('below','above'),state='readonly',width=8).grid(row=0,column=4)
    fields={}
    for i,(name,val) in enumerate([('Threshold','12'),('Clear','12.2'),('Dwell s','2'),('Max gap s','5'),('Pre s','30'),('Post s','60')]):
        ttk.Label(rulebar,text=name).grid(row=1,column=i,sticky='w');v=tk.StringVar(value=val);fields[name]=v;ttk.Entry(rulebar,textvariable=v,width=10).grid(row=2,column=i,sticky='ew',padx=2)
    buttons=ttk.Frame(win);buttons.pack(fill='x',padx=8,pady=5)
    tree=table(win,('Event','Trigger UTC','Value','Samples','Pre/post boundary'),(90,220,80,80,220));keys={};
    def label(k):return '%s [%s] / %s'%k
    def clear_results():
        state['events']=[];state['rule']=None;tree.delete(*tree.get_children())
    def plot(*_):
        canvas.delete('all');k=keys.get(trigger.get());groups=[a.series(state[s]['samples']).get(k,[]) for s in ('profile','other')];vals=[r['value'] for g in groups for r in g];width=max(350,canvas.winfo_width());height=max(120,canvas.winfo_height());
        if not vals:canvas.create_text(10,10,anchor='nw',text='No matching signal / responder in selected sessions.');return
        lo,hi=min(vals),max(vals);span=hi-lo or 1;origins=[state[s]['samples'][0]['t'] if state[s]['samples'] else 0 for s in ('profile','other')];dur=max([state[s]['samples'][-1]['t']-origins[i] for i,s in enumerate(('profile','other')) if state[s]['samples']]+[1]);
        canvas.create_text(8,5,anchor='nw',text=label(k)+' | A blue / B orange | common session-relative time; original points only')
        for g,origin,color in zip(groups,origins,('#2466a1','#b66b10')):
            for r in g:
                x=45+(width-65)*(r['t']-origin)/dur;y=height-18-(height-43)*(r['value']-lo)/span;canvas.create_oval(x-3,y-3,x+3,y+3,fill=color,outline='')
        for e in state['events']:
            x=45+(width-65)*(e['trigger']-origins[0])/dur;canvas.create_line(x,25,x,height-18,fill='#a33a28',dash=(3,2))
        canvas.create_text(5,22,anchor='nw',text='%.4g'%hi);canvas.create_text(5,height-18,anchor='nw',text='%.4g'%lo);canvas.create_text(width-10,height-5,anchor='se',text='%.1f s'%dur)
    def refresh():
        clear_results();keys.clear();groups=a.series(state['profile']['samples']);names=a.presets(path).get(preset.get(),[])
        for k in sorted(groups):keys[label(k)]=k
        sig['values']=list(keys);trigger.set(next((s for s,k in keys.items() if k[0]=='adapter supply'),next(iter(keys),'')))
        for x in dash.winfo_children():x.destroy()
        chosen=[(k,g) for k,g in groups.items() if k[0] in names][:8]
        for i,(k,g) in enumerate(chosen):
            tile=ttk.LabelFrame(dash,text=k[0]);tile.grid(row=i//4,column=i%4,padx=3,pady=2,sticky='nsew');dash.columnconfigure(i%4,weight=1);ttk.Label(tile,text='%.5g %s'%(g[-1]['value'],k[1]),font=('Segoe UI',16,'bold')).pack();ttk.Label(tile,text='%s | %d samples'%(k[2],len(g))).pack();ttk.Button(tile,text='Plot',command=lambda key=k:(trigger.set(label(key)),plot())).pack()
        missing=[n for n in names if not any(k[0]==n for k in groups)];status.set(state['profile']['label']+' | '+state['profile']['warning']+(' | Not recorded: '+', '.join(missing) if missing else ''));plot()
    def change_a(_=None):state['profile']=a.load_profile(profile.get());refresh()
    def change_b(_=None):state['other']=a.load_profile(other.get());plot()
    def load():
        p=filedialog.askopenfilename(parent=win,filetypes=[('Workbench JSON','*.json')]);
        if not p:return
        try:state['profile']=a.load_export(p);profile.set('Saved export');refresh()
        except (OSError,ValueError,KeyError,TypeError) as e:messagebox.showerror('Saved export',str(e),parent=win)
    def custom():
        d=tk.Toplevel(win);d.title('Save dashboard preset');lb=tk.Listbox(d,selectmode='multiple',width=45,height=20);lb.pack(fill='both',expand=True);names=sorted({k[0] for k in keys.values()});
        for n in names:lb.insert('end',n)
        def save():
            name=simpledialog.askstring('Preset','Preset name',parent=d)
            if not name:return
            try:a.save_preset(path,name,[names[i] for i in lb.curselection()]);pc['values']=list(a.presets(path));preset.set(name);d.destroy();refresh()
            except (ValueError,OSError) as e:messagebox.showerror('Preset',str(e),parent=d)
        ttk.Button(d,text='Save selected measurements',command=save).pack()
    def run(manual=False):
        try:
            q=a.Rule(keys[trigger.get()],direction.get(),*[float(fields[k].get()) for k in fields]);rows=state['profile']['samples'];mt=None
            if manual:
                if not rows:raise ValueError('No samples')
                seconds=simpledialog.askfloat('Manual marker','Seconds from first sample',parent=win,minvalue=0,maxvalue=rows[-1]['t']-rows[0]['t']);
                if seconds is None:return
                mt=rows[0]['t']+seconds
            events=a.scan(rows,q,mt);state['rule']=q;state['events']=events;tree.delete(*tree.get_children())
            from datetime import datetime,timezone
            for i,e in enumerate(events):tree.insert('','end',iid=str(i),values=(e['kind'],datetime.fromtimestamp(e['trigger'],timezone.utc).isoformat(),e['trigger_value'] if e['trigger_value'] is not None else '',e['sample_count'],'truncated' if e['pre_truncated'] or e['post_truncated'] else 'within source bounds'))
            status.set('%d events. Windows are based on sampled evidence, not proof of continuous conditions.'%len(events));plot()
        except (ValueError,KeyError,TypeError,OverflowError) as e:messagebox.showerror('Event scan',str(e),parent=win)
    def export():
        if state['rule'] is None:return
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json',filetypes=[('Event JSON','*.json')]);
        if p:
            try:a.export_events(p,state['profile'],state['rule'],state['events'])
            except (OSError,ValueError) as e:messagebox.showerror('Export',str(e),parent=win)
    ttk.Button(bar,text='Open JSON',command=load).pack(side='right');ttk.Button(buttons,text='Save custom preset',command=custom).pack(side='left');ttk.Button(buttons,text='Analyze thresholds',command=run).pack(side='left',padx=4);ttk.Button(buttons,text='Add manual marker + analyze',command=lambda:run(True)).pack(side='left',padx=4);ttk.Button(buttons,text='Export event windows',command=export).pack(side='left',padx=4)
    pa.bind('<<ComboboxSelected>>',change_a);pb.bind('<<ComboboxSelected>>',change_b);pc.bind('<<ComboboxSelected>>',lambda _:refresh());sig.bind('<<ComboboxSelected>>',lambda _:(clear_results(),plot()));canvas.bind('<Configure>',plot);refresh();return win
