"""Offline recorded body-electronics viewer."""
import json, zipfile
from .recorded_body import load

def open_body(root):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    win=tk.Toplevel(root);win.title('XC90 | Recorded REM and DIM');win.geometry('860x650')
    ttk.Label(win,text='Saved VIDA vehicle logs only. Values are provisional; module-clock days are not calendar dates. SRI counters are unknown.',wraplength=820).pack(anchor='w',padx=10,pady=8)
    top=ttk.Frame(win);top.pack(fill='x',padx=10);box=ttk.Combobox(top,state='readonly',width=36);box.pack(side='left',padx=5);report=[None]
    out=tk.Text(win,wrap='word');out.pack(fill='both',expand=True,padx=10,pady=8);out.configure(state='disabled')
    def render(*_):
        if report[0] is None or box.current()<0:return
        s=report[0]['sessions'][box.current()];lines=[s['session'],'DIM (recorded REOFF):']
        for r in s['dim'].values():lines.append('%s: %s %s (raw %s; %s)'%(r['name'],r['value'],r['unit'],r['raw'],r['time'])+(' / %s mi'%r['miles'] if 'miles' in r else ''))
        lines.append('\nREM alarm history (original storage slots):')
        for a in s['alarm_history']:
            lines.append('%s | module clock %.2f days'%(a['time'],a['global_module_days']))
            for r in a['slots']:lines.append('Slot %s: %s | %.2f module days | %s relative days earlier | raw cause %s'%(r['slot'],r['cause'],r['module_days'],r['relative_days'],r['raw_cause']))
            lines.append('Chronological slots: '+', '.join(str(r['slot']) for r in sorted(a['slots'],key=lambda r:r['raw_ticks']) if r['relative_days'] is not None))
        lines.extend(['Held interpretations: %s'%s['held'],report[0]['note']]);out.configure(state='normal');out.delete('1.0','end');out.insert('end','\n'.join(lines));out.configure(state='disabled')
    def choose():
        p=filedialog.askopenfilename(parent=win,filetypes=[('VIDA vehicle log / capture','*.log *.zip'),('All files','*')])
        if not p:return
        try:
            r=load(p)
            if not r['sessions']:raise ValueError('No matching recorded body observations')
            report[0]=r;box['values']=[s['session'] for s in r['sessions']];box.current(len(r['sessions'])-1);render()
        except (OSError,ValueError,zipfile.BadZipFile,KeyError) as e:messagebox.showerror('Evidence refused',str(e),parent=win)
    def export():
        if report[0] is None:return
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json')
        if not p:return
        try:
            with open(p,'x',encoding='utf-8') as f:json.dump(report[0],f,indent=2,allow_nan=False)
        except OSError as e:messagebox.showerror('Export refused',str(e),parent=win)
    box.bind('<<ComboboxSelected>>',render);ttk.Button(top,text='Open evidence',command=choose).pack(side='left');ttk.Button(top,text='Export private report',command=export).pack(side='left',padx=5);return win
