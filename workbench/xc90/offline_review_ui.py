"""One offline evidence selection form; background computation never touches Tk."""
import queue
import tkinter as tk
from tkinter import filedialog, ttk
from .offline_jobs import OfflineJob
from .tk_design import StatusLine, ScrollViewport

from .offline_controller import analyze, error_message

def open_review_form(root, dashboard, on_result, allowed, jobs=None, callbacks=None, changed=None):
    if not allowed(): return None
    window = tk.Toplevel(root); window.title('Offline transmission review' if dashboard else 'Offline Volvo fault coverage')
    window.transient(root)
    viewport=ScrollViewport(window);viewport.pack(fill='both',expand=True)
    body=viewport.body;body.columnconfigure(1,weight=1)
    variables = {}; fields = []
    for i,(key,label,initial,types) in enumerate((
        ('source','VIDA log or Collector ZIP','',[('VIDA evidence','*.log *.zip')]),
        ('catalog','VIDA SQL ZIP'+(' (required)' if dashboard else ' (optional)'),'',[('ZIP','*.zip')]),
        ('workbench','Workbench JSON (optional)','',[('JSON','*.json')]),
        ('session','Log session (1-based)','1',None),
        ('readout','Complete readout (1-based)','1',None),
        ('sql','Historical SQL readout ID (optional)','',None),
    )):
        ttk.Label(body,text=label).grid(row=i,column=0,sticky='w',padx=8,pady=5)
        var=tk.StringVar(value=initial);variables[key]=var
        entry=ttk.Entry(body,textvariable=var,width=24 if types else 12)
        entry.grid(row=i,column=1,sticky='ew',padx=8,pady=5);fields.append(entry)
        if types:
            def browse(v=var,t=types):
                chosen=filedialog.askopenfilename(parent=window,filetypes=t)
                if chosen:v.set(chosen)
            button=ttk.Button(body,text='Browse…',command=browse);button.grid(row=i,column=2,padx=8);fields.append(button)
    status=tk.StringVar(value='Saved evidence only. No vehicle operations.')
    status_line=StatusLine(body,textvariable=status,wraplength=620);status_line.grid(row=6,column=0,columnspan=3,sticky='w',padx=8,pady=8)
    bar=ttk.Progressbar(body,mode='indeterminate');bar.grid(row=7,column=0,columnspan=3,sticky='ew',padx=8)
    job=[None]; close_after=[False]; owner='fault-form:'+str(window)
    def cancel():
        if jobs is None:
            if job[0]:job[0].cancel()
        else:jobs.cancel_owner(owner)
    def delivered(event):
        state=event.status.state
        if state in ('QUEUED','RUNNING','CANCELLING'):
            if event.status.progress_text and not close_after[0]:status.set(event.status.progress_text)
            return
        job[0]=None;bar.stop();enable(True);stop.configure(state='normal')
        if close_after[0]:window.destroy();return
        if state=='SUCCEEDED' and allowed():window.destroy();on_result(event.result);return
        if state=='FAILED':status_line.severity('error');status.set(event.status.error_text)
        else:status.set('Review cancelled or operating mode changed; no result applied.')
    def destroyed(event):
        if event.widget is window:
            cancel()
            if callbacks is not None:callbacks.pop(owner,None)
            # Main pump updates controls after delivery; avoid touching widgets during root destruction.
    if jobs is not None:callbacks[owner]=delivered
    def enable(enabled):
        for widget in fields:widget.configure(state='normal' if enabled else 'disabled')
        run.configure(state='normal' if enabled else 'disabled')
    def close():
        if job[0]:
            close_after[0]=True;cancel();status.set('Stopping after the current bounded analysis step…');stop.configure(state='disabled')
        else:window.destroy()
    def poll():
        current=job[0]
        if current is None:return
        try:
            while True:
                kind,value=current.events.get_nowait()
                if kind=='progress':
                    if not current.stop_event.is_set():status.set(value)
                    continue
                job[0]=None;bar.stop();enable(True);stop.configure(state='normal')
                if close_after[0]:window.destroy();return
                if kind=='result' and not current.stop_event.is_set() and allowed():
                    window.destroy();on_result(value);return
                if kind=='error' and not current.stop_event.is_set():status_line.severity('error');status.set(error_message(value))
                else:status.set('Review cancelled or operating mode changed; no result applied.')
                return
        except queue.Empty:window.after(75,poll)
    def start():
        if job[0] or not allowed():return
        v={k:x.get().strip() for k,x in variables.items()}
        try:
            session,readout=int(v['session']),int(v['readout']);sql=int(v['sql']) if v['sql'] else None
            if min(session,readout,sql if sql is not None else 1)<1:raise ValueError
        except ValueError:
            status_line.severity('error');status.set('Session, readout and optional SQL readout must be positive integers.');return
        if not v['source'] or (dashboard and not v['catalog']) or (sql is not None and not v['catalog']):
            status_line.severity('error');status.set('Choose the required evidence files; SQL readout requires a catalog.');return
        inputs=(v['source'],v['catalog'],v['workbench'],session,readout,sql)
        enable(False);status_line.severity('muted');status.set('Starting offline analysis…');bar.start(15)
        if jobs is None:
            job[0]=OfflineJob(lambda cancel,progress:analyze(inputs,dashboard,cancel,progress));window.after(75,poll)
        else:
            try:job[0]=jobs.submit('transmission-dashboard' if dashboard else 'fault-coverage',inputs,owner)
            except ValueError:
                bar.stop();enable(True);status_line.severity('error');status.set('Offline work unavailable or queue full.');return
            if changed:changed()
    run=ttk.Button(body,text='Analyze',command=start);run.grid(row=8,column=1,sticky='e',padx=8,pady=10)
    stop=ttk.Button(body,text='Stop / Close',command=close);stop.grid(row=8,column=2,padx=8,pady=10)
    window.protocol('WM_DELETE_WINDOW',close)
    window.bind('<Destroy>',destroyed,add='+')
    window.bind('<Return>',lambda event:start());window.bind('<Escape>',lambda event:close())
    window.update_idletasks()
    w=min(body.winfo_reqwidth()+28,window.winfo_screenwidth()-60)
    h=min(body.winfo_reqheight()+28,window.winfo_screenheight()-100)
    x=max(0,min(root.winfo_rootx(),window.winfo_screenwidth()-w));y=max(0,min(root.winfo_rooty(),window.winfo_screenheight()-h-60))
    window.geometry('%dx%d+%d+%d'%(w,h,x,y));window.grab_set();fields[0].focus_set();return window
