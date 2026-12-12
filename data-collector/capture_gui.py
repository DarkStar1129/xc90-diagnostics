"""Graphical front end for the unchanged collector capture engine. Local files only."""
import datetime, json, os, queue, subprocess, sys, threading, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def context_lines(values):
    keys=('application','engine','hood','doors','hatch','notes')
    defaults=('VIDA','unknown','unknown','unknown','unknown','')
    result=[]
    for k,d in zip(keys,defaults):
        v=str(values.get(k,d)).strip()
        if len(v)>1000 or any(c in v for c in '\r\n\x00'):raise ValueError('Invalid context: '+k)
        result.append(v)
    if result[0] not in ('VIDA','Workbench','other') or result[1] not in ('off','idle','unknown'):raise ValueError('Invalid application or engine state')
    return result

def startup_lines(cmd,values):
    return ([''] if '--workbench' not in cmd else [])+([''] if '--driver-log' not in cmd else [])+context_lines(values)

def command(kind,text='',engine='unknown'):
    text=str(text).strip()
    if len(text)>1000 or any(c in text for c in '\r\n\x00'):raise ValueError('Invalid annotation')
    if kind=='stop':return 'q'
    if kind=='checkpoint':return 'm '+(text or 'manual checkpoint')
    if kind=='screenshot':return 's '+(text or 'screen')
    if kind=='conditions' and engine in ('off','idle','unknown'):return 'c '+engine+' '+text
    if kind=='parameter':
        fields=text.split('|')
        if len(fields)==4 and all(x.strip() for x in fields[:3]) and all(len(x)<=200 for x in fields):return 'p '+text
    raise ValueError('Invalid command or parameter (MODULE|name|value|unit)')

def list_archives(directory):
    return sorted((p for p in Path(directory).glob('XC90-Capture-*.zip') if p.is_file()),key=lambda p:p.name,reverse=True)[:500]

def verify_archive(path):
    from archive_check import inspect
    r=inspect(path);return 'Integrity verified; '+('no reported gaps' if r['complete'] else 'warnings: '+'; '.join(r['errors']))

def open_capture(parent,cmd,finished):
    import tkinter as tk
    from tkinter import ttk,messagebox
    win=tk.Toplevel(parent);win.title('XC90 graphical capture');win.geometry('800x630');win.minsize(640,480)
    ttk.Label(win,text='CAPTURE SESSION  /  LOCAL LOGS ONLY',font=('TkDefaultFont',14,'bold')).pack(anchor='w',padx=10,pady=8)
    ttk.Label(win,text='Park securely. Run VIDA or Workbench only after baseline completes. Raw archives are private.',wraplength=740).pack(anchor='w',padx=10)
    form=ttk.Frame(win,padding=8);form.pack(fill='x');form.columnconfigure(1,weight=1);vs={}
    for i,(key,label,choices,default) in enumerate([('application','Application',('VIDA','Workbench','other'),'VIDA'),('engine','Engine',('off','idle','unknown'),'unknown'),('hood','Hood',('open','closed','unknown'),'unknown'),('doors','Doors',('open','closed','unknown'),'unknown'),('hatch','Rear hatch',('open','closed','unknown'),'unknown'),('notes','Conditions / annotation',None,'')]):
        v=tk.StringVar(value=default);vs[key]=v;ttk.Label(form,text=label).grid(row=i,column=0,sticky='w',padx=3,pady=2);w=ttk.Combobox(form,textvariable=v,values=choices,state='readonly') if choices else ttk.Entry(form,textvariable=v);w.grid(row=i,column=1,sticky='ew',pady=2)
    status=tk.StringVar(value='Not started');ttk.Label(win,textvariable=status).pack(anchor='w',padx=10);log=tk.Text(win,height=12,wrap='word',state='disabled');log.pack(fill='both',expand=True,padx=10,pady=5)
    bar=ttk.Frame(win,padding=8);bar.pack(fill='x');p=[None];started=[None];ready=[False];stopping=[False];events=queue.Queue(maxsize=256);archive=[None];buttons=[];notified=[False]
    def append(text):
        log.configure(state='normal');log.insert('end',text);n=int(log.index('end-1c').split('.')[0]);
        if n>2000:log.delete('1.0',str(n-1500)+'.0')
        log.see('end');log.configure(state='disabled')
    def complete(code):
        if notified[0]:return
        notified[0]=True;finished(code)
    def run():
        try:
            lines=startup_lines(cmd,{k:v.get() for k,v in vs.items()})
            if not messagebox.askyesno('Start capture','Start a new private capture? Existing files are not deleted.',parent=win):return
            p[0]=subprocess.Popen(cmd+['--gui-events'],cwd=str(ROOT),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=dict(os.environ,PYTHONIOENCODING='utf-8'))
            start.configure(state='disabled');status.set('Preparing baseline…')
            def reader():
                try:
                    final_path=None
                    for raw in p[0].stdout:
                        line=raw.decode('utf-8','replace');events.put(('line',line))
                        if line.startswith('XC90_GUI_BASELINE '):
                            candidate=Path(json.loads(line[len('XC90_GUI_BASELINE '):]));
                            if candidate.parent.resolve()==(ROOT/'Sessions').resolve():final_path=candidate
                    code=p[0].wait();p[0].stdout.close();p[0].stdin.close();report=None
                    if code==0 and not final_path:code=2;report='Missing baseline event; no verified archive.'
                    if code==0 and final_path:
                        try:report=verify_archive(final_path)
                        except Exception as e:report='Archive verification failed: '+str(e);code=2
                    events.put(('done',(code,report)))
                except Exception as e:
                    try:p[0].stdin.close()  # EOF requests normal finalization
                    except OSError:pass
                    p[0].wait();events.put(('error',str(e)))
            threading.Thread(target=reader,daemon=True).start()
            try:
                p[0].stdin.write(('\n'.join(lines)+'\n').encode('utf-8'));p[0].stdin.flush()
            except OSError:
                p[0].stdin.close()
                raise
        except (OSError,ValueError) as e:messagebox.showerror('Capture',str(e),parent=win)
    def send(kind):
        if not ready[0] or stopping[0] or not p[0] or p[0].poll() is not None:return
        try:
            s=command(kind,vs['notes'].get(),vs['engine'].get());p[0].stdin.write((s+'\n').encode('utf-8'));p[0].stdin.flush()
            [b.configure(state='disabled') for b in buttons]
            if kind=='stop':stopping[0]=True;status.set('Finalizing…')
        except (OSError,ValueError) as e:messagebox.showerror('Capture command',str(e),parent=win)
    drain_timer=[None];destroyed=[False]
    def cancel_drain(event=None):
        if event is not None and event.widget is not win:return
        destroyed[0]=True
        if drain_timer[0] is not None:
            win.after_cancel(drain_timer[0]);drain_timer[0]=None
    win.bind('<Destroy>',cancel_drain,add='+')
    def drain():
        drain_timer[0]=None
        if destroyed[0]:return
        for _ in range(50):
            try:k,v=events.get_nowait()
            except queue.Empty:break
            if k=='line':
                append(v)
                # Machine event follows a complete baseline; no user log content is echoed verbatim by collector.
                if v.startswith('XC90_GUI_BASELINE '):
                    try:
                        a=Path(json.loads(v[len('XC90_GUI_BASELINE '):]));assert a.parent.resolve()==(ROOT/'Sessions').resolve();archive[0]=a;ready[0]=True;started[0]=time.monotonic();[b.configure(state='normal') for b in buttons]
                    except (ValueError,AssertionError,TypeError):append('Invalid baseline event; controls disabled.\n')
                elif v.strip()=='XC90_GUI_READY' and ready[0] and not stopping[0]:
                    [b.configure(state='normal') for b in buttons]
            elif k=='done':
                ready[0]=False;[b.configure(state='disabled') for b in buttons];code,report=v;status.set('Finished: exit '+str(code));append('\n'+str(report or 'No final verification available')+'\n');complete(code)
            else:ready[0]=False;status.set('Reader error — check process');append(v+'\n');[b.configure(state='disabled') for b in buttons];complete(2)
        if ready[0] and not stopping[0]:status.set('Capturing | elapsed %d s'%int(time.monotonic()-started[0]))
        if not destroyed[0]:drain_timer[0]=win.after(100,drain)
    def close():
        if p[0] and not notified[0]:
            messagebox.showinfo('Capture running','Use Finish capture after baseline. Wait for archive finalization.',parent=win);return
        complete(0 if p[0] is None else p[0].returncode);cancel_drain();win.destroy()
    start=ttk.Button(bar,text='Start capture',command=run);start.pack(side='left')
    for label,kind in [('Checkpoint','checkpoint'),('Screenshot (5 s delay)','screenshot'),('Update engine / notes','conditions'),('Parameter observation','parameter'),('Finish capture','stop')]:
        b=ttk.Button(bar,text=label,command=lambda k=kind:send(k),state='disabled');b.pack(side='left',padx=2);buttons.append(b)
    ttk.Label(win,text='For parameter observations enter MODULE|name|value|unit in annotation. Screenshot captures primary screen.',wraplength=740).pack(anchor='w',padx=10,pady=4)
    win.protocol('WM_DELETE_WINDOW',close);drain_timer[0]=win.after(100,drain);return win
