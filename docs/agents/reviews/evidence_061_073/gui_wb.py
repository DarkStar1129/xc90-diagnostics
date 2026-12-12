"""Claude scratch GUI probe for Workbench 0.1.61 (synthetic; no vehicle). usage: gui_wb.py <shotdir> <WxH>"""
import sys, os, json, time, tkinter as tk
from tkinter import ttk
shot,res=sys.argv[1],sys.argv[2]
from xc90 import ui as U
from xc90.integrated import apply_theme
from xc90.design_tokens import THEMES
from xc90.offline_review_ui import open_review_form
from xc90.timeline_ui import open_timeline
def lum(h):
    h=h.lstrip('#');r,g,b=(int(h[i:i+2],16)/255 for i in (0,2,4))
    f=lambda c:c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b)
def cr(a,b):
    la,lb=sorted((lum(a),lum(b)),reverse=True);return round((la+0.05)/(lb+0.05),2)
root=tk.Tk();app=U.Application(root);root.update()
SW,SH=root.winfo_screenwidth(),root.winfo_screenheight()
out=[]
rows=[dict(target='10',module='SYNTH-A',status='Identified (4/4)',fields={'F110':'SYNTH','F191':'SYNTH'}),dict(target='50',module='SYNTH-B',status='Partial (2/4)',variant_evidence='historical VIDA lookup warning')]
timeline={'runs':[{'id':1,'sweeps':[dict(sequence=i,elapsed_s=float(i*2),values=[dict(did=d,value=(None if i==4 else 40+i)) for d in ('D904','D905','D906','D907','D908','D909')]) for i in (1,2,4,5,7)]}]}
for theme in ('Light','Dark','Legacy'):
    for scale in (100,150,200):
        apply_theme(root,theme,scale);app.reset_module_table()
        for r in rows:app.show_module(r)
        root.update()
        c=THEMES[theme];tv=app.module_tree
        fg_id=tv.tag_configure('identified','foreground');fg_un=tv.tag_configure('unknown','foreground')
        rec=dict(res=res,theme=theme,scale=scale,root_req=(root.winfo_reqwidth(),root.winfo_reqheight()),
                 contrast_identified=cr(str(fg_id),c['surface']),contrast_unknown=cr(str(fg_un),c['surface']))
        # offline dialog
        w=open_review_form(root,True,lambda *a:None,lambda:True,app.offline,app.offline_callbacks,app.update_controls);root.update()
        g=(w.winfo_rootx(),w.winfo_rooty(),w.winfo_width(),w.winfo_height())
        browse=[x for x in w.winfo_children()[0].body.winfo_children() if isinstance(x,ttk.Button) and x.cget('text')=='Browse…'] if False else []
        def find(wd):
            for ch in wd.winfo_children():
                yield ch;yield from find(ch)
        btns=[b for b in find(w) if isinstance(b,ttk.Button)]
        vis=[(b.cget('text'),b.winfo_rootx()+b.winfo_width()<=g[0]+g[2] and b.winfo_rootx()>=g[0] and b.winfo_rooty()+b.winfo_height()<=g[1]+g[3]) for b in btns]
        rec.update(dialog=g,dialog_fits_screen=g[0]+g[2]<=SW and g[1]+g[3]<=SH,buttons_visible_without_scroll=sum(v for _,v in vis),buttons=len(vis))
        if res=='1366x768' and scale in (100,200) and theme in ('Light','Dark'):
            os.system('import -window root %s/wb_%s_%s_%d_dialog.png'%(shot,res,theme,scale))
        w.destroy();root.update()
        # timeline
        tw=open_timeline(root,timeline);root.update();time.sleep(0.05);root.update()
        cv=[x for x in find(tw) if isinstance(x,tk.Canvas)][0];cw,ch=cv.winfo_width(),cv.winfo_height()
        clipped=0;texts=0
        for item in cv.find_all():
            if cv.type(item)=='text':
                texts+=1;x1,y1,x2,y2=cv.bbox(item)
                if x1<0 or y1<0 or x2>cw or y2>ch:clipped+=1
        rec.update(timeline_canvas=(cw,ch),timeline_texts=texts,timeline_clipped=clipped,timeline_window=(tw.winfo_width(),tw.winfo_height()),gap_label=[cv.itemcget(i,'text') for i in cv.find_all() if cv.type(i)=='text' and 'gap' in cv.itemcget(i,'text')])
        if res=='1366x768' and scale in (100,200) and theme in ('Light','Dark'):
            os.system('import -window root %s/wb_%s_%s_%d_timeline.png'%(shot,res,theme,scale))
        tw.destroy();root.update()
        if theme in ('Light','Dark') and scale in (100,200):
            root.geometry('%dx%d+0+0'%(min(1060,SW-80),min(700,SH-100)));root.update()
            os.system('import -window root %s/wb_%s_%s_%d_main.png'%(shot,res,theme,scale))
        out.append(rec)
# binding cleanup after repeated dialogs
before=(root.bind('<FocusIn>'),root.bind('<Map>'))
tags_before=len([t for t in root.tk.splitlist(root.tk.call('bind','all'))])
for _ in range(25):
    w=open_review_form(root,False,lambda *a:None,lambda:True,app.offline,app.offline_callbacks,app.update_controls);root.update();w.destroy();root.update()
after=(root.bind('<FocusIn>'),root.bind('<Map>'))
leftover=[t for t in ('XC90Wheel.!toplevel%d'%i for i in range(200)) if root.tk.call('bind',t)]
print(json.dumps(dict(records=out,root_bindings_unchanged=before==after,leftover_wheel_tags=len([1 for _ in leftover]),callbacks_left=len(app.offline_callbacks),jobs=len(app.offline.jobs)),indent=1))
root.destroy()
