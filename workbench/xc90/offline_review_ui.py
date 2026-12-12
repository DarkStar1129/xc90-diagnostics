"""One offline evidence selection form; background computation never touches Tk."""
import csv
import json
import queue
import tkinter as tk
import zipfile
from tkinter import filedialog, ttk
from . import fault_coverage, catalog_intelligence
from .offline_jobs import OfflineJob
from .tk_design import StatusLine
from .transmission_timeline import render_timeline

# Only known fixed application messages are displayed. Exception strings may contain
# private paths, CSV values or other input-derived data.
SAFE_ERRORS = frozenset((
    'Invalid SQL archive bounds','Oversized manifest','Invalid SQL archive manifest',
    'Unexpected dataset filename','Dataset digest mismatch','Invalid dataset columns',
    'Malformed or oversized CSV','Invalid dataset status','Dataset status mismatch',
    'Missing dataset status or variants','SQL readout missing or ambiguous',
    'Catalog retained-data limit exceeded; use a narrower SQL export','Duplicate JSON key',
    'Input exceeds 32 MiB','Oversized Workbench report',
))


def error_message(exc):
    if type(exc) is ValueError and str(exc) in SAFE_ERRORS:
        return str(exc)
    if isinstance(exc, (OSError, zipfile.BadZipFile)):
        return 'Cannot read the selected evidence file. Check the file, permissions and archive integrity.'
    if isinstance(exc, (ValueError, TypeError, KeyError, AttributeError, UnicodeError, csv.Error, RecursionError)):
        return 'Evidence format or selection is invalid. Check the source, session, readout and catalog.'
    return 'Offline analysis failed. Check the selected inputs and retry.'


def analyze(inputs, dashboard, cancel, progress):
    path, catalog, wb, session, readout, sql_readout = inputs
    catalog_intelligence.check_cancel(cancel)
    progress('Reading saved evidence')
    report = fault_coverage.read_report(wb) if wb else None
    if catalog:
        data = catalog_intelligence.review(path, catalog, session, readout, report, sql_readout,
                                           cancel=cancel, progress=progress)
    else:
        data = fault_coverage.review(path, None, session, readout, report)
    catalog_intelligence.check_cancel(cancel)
    timeline = None
    if dashboard:
        research = data['catalog_intelligence']
        content = catalog_intelligence.render_dashboard(research['transmission_dashboard'])
        content += render_timeline(research['recorded_timeline'], research['vida_transmission_inventory'])
        timeline = research['recorded_timeline']
    else:
        content = json.dumps(data, indent=2, allow_nan=False)
    return content, tuple(x for x in (path, catalog, wb) if x), timeline


def open_review_form(root, dashboard, on_result, allowed):
    if not allowed(): return None
    window = tk.Toplevel(root); window.title('Offline transmission review' if dashboard else 'Offline Volvo fault coverage')
    window.transient(root); window.columnconfigure(1, weight=1)
    variables = {}; fields = []
    for i,(key,label,initial,types) in enumerate((
        ('source','VIDA log or Collector ZIP','',[('VIDA evidence','*.log *.zip')]),
        ('catalog','VIDA SQL ZIP'+(' (required)' if dashboard else ' (optional)'),'',[('ZIP','*.zip')]),
        ('workbench','Workbench JSON (optional)','',[('JSON','*.json')]),
        ('session','Log session (1-based)','1',None),
        ('readout','Complete readout (1-based)','1',None),
        ('sql','Historical SQL readout ID (optional)','',None),
    )):
        ttk.Label(window,text=label).grid(row=i,column=0,sticky='w',padx=8,pady=5)
        var=tk.StringVar(value=initial);variables[key]=var
        entry=ttk.Entry(window,textvariable=var,width=48 if types else 12)
        entry.grid(row=i,column=1,sticky='ew',padx=8,pady=5);fields.append(entry)
        if types:
            def browse(v=var,t=types):
                chosen=filedialog.askopenfilename(parent=window,filetypes=t)
                if chosen:v.set(chosen)
            button=ttk.Button(window,text='Browse…',command=browse);button.grid(row=i,column=2,padx=8);fields.append(button)
    status=tk.StringVar(value='Saved evidence only. No vehicle operations.')
    status_line=StatusLine(window,textvariable=status,wraplength=620);status_line.grid(row=6,column=0,columnspan=3,sticky='w',padx=8,pady=8)
    bar=ttk.Progressbar(window,mode='indeterminate');bar.grid(row=7,column=0,columnspan=3,sticky='ew',padx=8)
    job=[None]; close_after=[False]
    def enable(enabled):
        for widget in fields:widget.configure(state='normal' if enabled else 'disabled')
        run.configure(state='normal' if enabled else 'disabled')
    def close():
        if job[0]:
            close_after[0]=True;job[0].cancel();status.set('Stopping after the current bounded analysis step…');stop.configure(state='disabled')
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
        job[0]=OfflineJob(lambda cancel,progress:analyze(inputs,dashboard,cancel,progress));window.after(75,poll)
    run=ttk.Button(window,text='Analyze',command=start);run.grid(row=8,column=1,sticky='e',padx=8,pady=10)
    stop=ttk.Button(window,text='Stop / Close',command=close);stop.grid(row=8,column=2,padx=8,pady=10)
    window.protocol('WM_DELETE_WINDOW',close)
    window.bind('<Destroy>',lambda e:job[0].cancel() if e.widget is window and job[0] else None,add='+')
    window.bind('<Return>',lambda event:start());window.bind('<Escape>',lambda event:close())
    window.grab_set();fields[0].focus_set();return window
