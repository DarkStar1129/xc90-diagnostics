"""Saved-evidence graph; one run and parameter at a time, no transport."""
import tkinter as tk
from tkinter import ttk, font
from .transmission_timeline import DIDS
from .transmission_controller import TransmissionController
from .tk_design import graph_style, settings

LABELS = dict(zip(DIDS, ('ATF temperature (°C)','Output speed (rpm)','Input speed (rpm)','Actual ratio','Expected ratio','Expected gear')))

def open_timeline(root, result):
    if not result['runs']: return None
    window=tk.Toplevel(root); window.title('Offline transmission recording'); factor=settings(root)[1]/100; window.geometry('%dx%d'%(min(int(800*factor),window.winfo_screenwidth()-60),min(int(480*factor),window.winfo_screenheight()-100))); window.minsize(460,320)
    ttk.Label(window,text='Saved candidates only — sweep-start elapsed time; no live data').pack(pady=8)
    bar=ttk.Frame(window); bar.pack(fill='x',padx=12)
    runs={str(r['id']):r for r in result['runs']}
    rvar=tk.StringVar(value=next(iter(runs))); dvar=tk.StringVar(value=DIDS[0])
    ttk.Label(bar,text='Run').pack(side='left'); rselect=ttk.Combobox(bar,textvariable=rvar,values=list(runs),state='readonly',width=8); rselect.pack(side='left',padx=6)
    ttk.Label(bar,text='DID').pack(side='left'); dselect=ttk.Combobox(bar,textvariable=dvar,values=DIDS,state='readonly',width=8); dselect.pack(side='left',padx=6)
    style=ttk.Style(window)
    canvas=tk.Canvas(window,background=style.lookup('Treeview','fieldbackground') or '#ffffff',highlightthickness=0); canvas.pack(fill='both',expand=True,padx=12,pady=8)
    def draw(event=None):
        colors=graph_style(window);bg=colors['background'];fg=colors['axis']
        canvas.configure(background=bg)
        canvas.delete('all'); w,h=canvas.winfo_width(),canvas.winfo_height()
        if w<180 or h<150: return
        run=runs[rvar.get()]; did=dvar.get(); segments,gaps=TransmissionController.series(run,did); points=[p for seg in segments for p in seg]
        canvas.create_text(w/2,18,text=LABELS[did],fill=colors['title'])
        if not points:
            canvas.create_text(w/2,h/2,text='No qualified recorded values',fill=fg); return
        xmin=0; xmax=max(1,max(s['elapsed_s'] for s in run['sweeps'])); ymin=min(y for _,y in points); ymax=max(y for _,y in points)
        if ymin==ymax: ymin-=1; ymax+=1
        f=font.nametofont('XC90Small' if 'XC90Small' in font.names(root) else 'TkDefaultFont',root=root);line=f.metrics('linespace');left=max(80,f.measure(max((f'{ymin:.4g}',f'{ymax:.4g}'),key=f.measure))+16);right=w-max(24,line);top=max(44,2*line);bottom=h-max(45,3*line)
        if right<=left or bottom<=top:return
        for i in range(5):
            y=top+(bottom-top)*i/4; value=ymax-(ymax-ymin)*i/4
            canvas.create_line(left,y,right,y,fill=colors['grid']); canvas.create_text(left-8,y,text=f'{value:.4g}',anchor='e',fill=fg,font=f)
            x=left+(right-left)*i/4; canvas.create_text(x,bottom+line,text=f'{xmax*i/4:.3g}',fill=fg,font=f)
        canvas.create_text((left+right)/2,h-line/2,text='Sweep-start elapsed seconds | %d gap marker(s)'%len(gaps),fill=fg,font=f)
        marker=max(3,round(line/5))
        for t in gaps:
            x=left+(right-left)*t/xmax
            canvas.create_line(x-marker,bottom-marker,x+marker,bottom+marker,fill=colors['gap'],width=2)
            canvas.create_line(x-marker,bottom+marker,x+marker,bottom-marker,fill=colors['gap'],width=2)
        for seg in segments:
            coords=[(left+(right-left)*(x-xmin)/(xmax-xmin),bottom-(bottom-top)*(y-ymin)/(ymax-ymin)) for x,y in seg]
            if len(coords)>1: canvas.create_line(*[v for xy in coords for v in xy],fill=colors['series'][0],width=2)
            for x,y in coords: canvas.create_oval(x-3,y-3,x+3,y+3,fill=colors['series'][0],outline='')
    rselect.bind('<<ComboboxSelected>>',draw); dselect.bind('<<ComboboxSelected>>',draw); canvas.bind('<Configure>',draw);canvas.bind('<<XC90ThemeChanged>>',draw)
    return window
