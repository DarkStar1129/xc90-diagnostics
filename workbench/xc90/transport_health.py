"""Offline transport statistics from saved Workbench diagnostics."""
import json, math, statistics
from collections import Counter
from .unified_session import bounded, MAX_RECORDING

def analyze(path):
    d=json.loads(bounded(path,MAX_RECORDING))
    if not isinstance(d,dict) or d.get('application')!='XC90 Workbench':raise ValueError('Not a Workbench export')
    t=d.get('transport_diagnostics',{}); rows=t.get('requests',[])
    if not isinstance(rows,list) or len(rows)>100000:raise ValueError('Invalid request history')
    elapsed=[]; first=[]; statuses=Counter(); discards=Counter(); complete=0; matched=0; partial=0; missing=0
    for r in rows:
        if not isinstance(r,dict):raise ValueError('Invalid request record')
        responders=r.get('matching_responders',[]); expected=r.get('expected_responders',[])
        if not isinstance(responders,list) or not isinstance(expected,list) or any(not isinstance(x,str) for x in responders+expected):raise ValueError('Invalid responder list')
        matched+=bool(responders);missing+=not bool(responders);complete+=bool(expected) and set(expected)<=set(responders)
        counts=r.get('read_status_counts',{})
        for src,dest in [(counts,statuses),(r.get('discard_reasons',{}),discards)]:
            if not isinstance(src,dict) or any(type(v)!=int or v<0 for v in src.values()):raise ValueError('Invalid counters')
            dest.update(src)
        partial+=bool(responders and counts.get('0x09',0))
        for k,arr in [('elapsed_ms',elapsed),('first_reply_ms',first)]:
            v=r.get(k)
            if type(v) in (int,float) and math.isfinite(v) and v>=0:arr.append(v)
    def stats(x):
        if not x:return None
        s=sorted(x);return {'count':len(s),'min_ms':s[0],'median_ms':statistics.median(s),'p95_ms':s[math.ceil(.95*len(s))-1],'max_ms':s[-1]}
    return {'source':d.get('source') if d.get('source') in ('hardware','simulation') else 'unknown','requests':len(rows),'with_matching_reply':matched,'without_matching_reply':missing,'all_expected_replied':complete,'reply_and_timeout_status':partial,'read_status_counts':dict(statuses),'discard_counts':dict(discards),'elapsed':stats(elapsed),'first_reply':stats(first),'dropped_older_requests':t.get('dropped_older_requests','unknown'),'note':'Saved records only. Timeout status and valid replies can coexist; not an ECU health verdict.'}

def open_review(root):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from .unified_session import inspect
    win=tk.Toplevel(root);win.title('Offline transport / unified sessions');win.geometry('850x570')
    text=tk.Text(win,wrap='word');text.pack(fill='both',expand=True,padx=8,pady=8)
    def load(fn):
        p=filedialog.askopenfilename(parent=win)
        if not p:return
        try:r=fn(p)
        except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:messagebox.showerror('Review failed',str(e),parent=win);return
        except Exception as e:messagebox.showerror('Review failed',str(e),parent=win);return
        text.delete('1.0','end');text.insert('end',json.dumps(r,indent=2))
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8,pady=8)
    ttk.Button(bar,text='Review Workbench transport JSON',command=lambda:load(analyze)).pack(side='left')
    ttk.Button(bar,text='Review unified session ZIP',command=lambda:load(inspect)).pack(side='left')
    return win
