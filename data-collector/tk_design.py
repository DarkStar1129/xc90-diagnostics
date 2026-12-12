"""Tk-only presentation adapters. No transport, persistence or evidence imports."""
import tkinter as tk
from tkinter import ttk, font
if __package__:
    from . import design_tokens as tokens
else:
    import design_tokens as tokens


def settings(widget):
    root=widget._root()
    return getattr(root,'_xc90_design',('Light',100))


def palette(widget):
    return tokens.THEMES[settings(widget)[0]]


def apply(root, theme='Light', scale=100):
    theme=theme if theme in tokens.THEMES else 'Light';scale=tokens.scale_value(scale)
    root._xc90_design=(theme,scale); c=tokens.THEMES[theme]; factor=scale/100
    s=ttk.Style(root)
    if 'clam' in s.theme_names(): s.theme_use('clam')
    families=font.families(root); base=font.nametofont('TkDefaultFont',root=root)
    fixed=font.nametofont('TkFixedFont',root=root)
    if not hasattr(root,'_xc90_default_families'):root._xc90_default_families=(base.actual('family'),fixed.actual('family'))
    family=tokens.resolve_family(families) or root._xc90_default_families[0]
    mono=tokens.resolve_family(families,tokens.MONO_PREFERENCE) or root._xc90_default_families[1]
    root._xc90_font_family=family
    if not hasattr(root,'_xc90_fonts'):root._xc90_fonts={}
    for name,pts in tokens.FONT_SIZES.items():
        key='XC90'+name
        spec=dict(family=mono if name=='Mono' else family,size=round(pts*factor),weight='bold' if name in ('Title','Heading','Value') else 'normal')
        if key in font.names(root):font.nametofont(key,root=root).configure(**spec)
        else:root._xc90_fonts[key]=font.Font(root=root,name=key,exists=False,**spec)
    for key in ('TkDefaultFont','TkTextFont','TkHeadingFont','TkMenuFont','TkFixedFont'):
        font.nametofont(key,root=root).configure(family=mono if key=='TkFixedFont' else family,size=round(11*factor),weight='bold' if key=='TkHeadingFont' else 'normal')
    height=font.nametofont('XC90Body',root=root).metrics('linespace')+round(8*factor)
    s.configure('.',background=c['bg'],foreground=c['text'],fieldbackground=c['surface'],font='XC90Body',focuscolor=c['focus'],bordercolor=c['border'],lightcolor=c['border'],darkcolor=c['border'],troughcolor=c['surface'],arrowcolor=c['text'])
    for k in ('TFrame','TLabel','TCheckbutton','TRadiobutton','TNotebook','TLabelframe','TLabelframe.Label','TButton','TNotebook.Tab','Treeview.Heading'):
        s.configure(k,background=c['bg'],foreground=c['text'])
    s.configure('TLabel',font='XC90Body');s.configure('TButton',font='XC90Body',padding=round(5*factor));s.configure('Treeview',background=c['surface'],fieldbackground=c['surface'],foreground=c['text'],font='XC90Body',rowheight=height)
    s.configure('Treeview.Heading',font='TkHeadingFont',background=c['alt']);s.configure('TEntry',fieldbackground=c['surface'],foreground=c['text']);s.configure('TCombobox',fieldbackground=c['surface'],foreground=c['text'])
    s.map('TCombobox',fieldbackground=[('readonly',c['surface'])],foreground=[('readonly',c['text'])]);s.map('Treeview',background=[('selected',c['selection'])],foreground=[('selected',c['text'])]);s.map('TButton',background=[('active',c['selection'])],foreground=[('disabled',c['disabled'])]);s.map('TNotebook.Tab',background=[('selected',c['selection'])])
    for k in ('muted','success','warning','error','live','replay','historical','synthetic','unverified','unknown'):
        s.configure('XC90.'+k+'.TLabel',foreground=c[k],background=c['bg'],font='XC90Small' if k not in ('error','warning','success') else 'XC90Body')
    s.configure('XC90.Value.TLabel',font='XC90Value');s.configure('XC90.Title.TLabel',font='XC90Title')
    root.option_add('*Toplevel.background',c['bg'])
    for cls in ('Text','Listbox','Entry'):
        for prop,val in (('background',c['surface']),('foreground',c['text']),('selectBackground',c['selection']),('selectForeground',c['text']),('insertBackground',c['text'])):root.option_add('*'+cls+'.'+prop,val)
    def walk(w):
        if isinstance(w,(tk.Text,tk.Listbox,tk.Entry)):
            try:w.configure(background=c['surface'],foreground=c['text'],selectbackground=c['selection'],selectforeground=c['text'],insertbackground=c['text'])
            except tk.TclError:pass
        if isinstance(w,(tk.Tk,tk.Toplevel)):w.configure(background=c['bg'])
        for child in w.winfo_children():walk(child)
        # Target graph canvases and widgets directly, not global bindings.
        w.event_generate('<<XC90ThemeChanged>>',when='tail')
    walk(root)
    return family


def badge_text(model):
    return ' · '.join(tokens.GLYPHS.get(b,'')+' '+b for b in model['badges'])


class ValueCard(ttk.Frame):
    def __init__(self,parent,title):
        super().__init__(parent,padding=4)
        ttk.Label(self,text=title,style='XC90.muted.TLabel').pack(anchor='w')
        self.value=ttk.Label(self,text='—',style='XC90.Value.TLabel');self.value.pack(anchor='w')
        self.detail=ttk.Label(self,text='? UNKNOWN · not sampled',wraplength=340,style='XC90.unknown.TLabel');self.detail.pack(anchor='w')

    def show(self,model,severity=None):
        self.value.configure(text=model['text'])
        key=next((b.lower() for b in ('WITHHELD','UNVERIFIED','STALE','SYNTHETIC','UNKNOWN','REPLAY','HISTORICAL','LIVE') if b in model['badges']),'unknown')
        key={'withheld':'warning','stale':'warning'}.get(key,key)
        if severity=='warning':key='warning'
        self.detail.configure(text=badge_text(model)+((' · '+model['reason']) if model['reason'] else ''),style='XC90.'+key+'.TLabel')


class StatusLine(ttk.Label):
    def __init__(self,parent,**kwargs):super().__init__(parent,style='XC90.muted.TLabel',**kwargs)
    def severity(self,state):
        if state not in ('muted','success','warning','error'):raise ValueError('Unknown status severity')
        self.configure(style='XC90.'+state+'.TLabel')


def graph_style(widget):
    c=palette(widget)
    return dict(background=c['surface'],grid=c['grid'],axis=c['muted'],title=c['text'],series=c['series'],gap=c['error'])


class ScrollViewport(ttk.Frame):
    """Keep legacy controls reachable at large text sizes; no workflow changes."""
    def __init__(self,parent,padding=0):
        super().__init__(parent)
        self.rowconfigure(0,weight=1);self.columnconfigure(0,weight=1)
        self.canvas=tk.Canvas(self,highlightthickness=0,background=palette(self)['bg'])
        self.canvas.grid(row=0,column=0,sticky='nsew')
        vertical=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        horizontal=ttk.Scrollbar(self,orient='horizontal',command=self.canvas.xview)
        vertical.grid(row=0,column=1,sticky='ns');horizontal.grid(row=1,column=0,sticky='ew')
        self.canvas.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        self.body=ttk.Frame(self.canvas,padding=padding)
        self.item=self.canvas.create_window(0,0,anchor='nw',window=self.body)
        self.body.bind('<Configure>',self.resize,add='+')
        self.canvas.bind('<Configure>',self.resize,add='+')
        self.canvas.bind('<<XC90ThemeChanged>>',self.retheme,add='+')
        # Root binding follows keyboard focus into a scrolled-out legacy control.
        self.top=self.winfo_toplevel()
        self.wheel_tag='XC90Wheel'+str(self)
        self.bindings=[(event,self.top.bind(event,callback,add='+')) for event,callback in (('<FocusIn>',self.reveal),('<Map>',self.install_wheel))]
        for sequence in ('<MouseWheel>','<Button-4>','<Button-5>'):
            self.bind_class(self.wheel_tag,sequence,self.wheel)
        self.install_wheel_widget(self.canvas);self.install_wheel_widget(self.body)
        self.bind('<Destroy>',self.cleanup,add='+')

    def owns(self,widget):
        p=widget
        while p is not None:
            if p is self:return True
            if isinstance(p,ScrollViewport):return False
            p=getattr(p,'master',None)
        return False

    def install_wheel_widget(self,widget):
        if not self.owns(widget):return
        tags=widget.bindtags()
        if self.wheel_tag not in tags:widget.bindtags((self.wheel_tag,)+tags)

    def install_wheel(self,event):
        if isinstance(event.widget,tk.Misc):self.install_wheel_widget(event.widget)

    def cleanup(self,event):
        if event.widget is self:
            for sequence,ident in self.bindings:
                try:self.top.unbind(sequence,ident)
                except tk.TclError:pass
            for sequence in ('<MouseWheel>','<Button-4>','<Button-5>'):
                try:self.unbind_class(self.wheel_tag,sequence)
                except tk.TclError:pass

    def wheel(self,event):
        widget=event.widget
        if not self.owns(widget):return
        delta=getattr(event,'delta',0)
        direction=-1 if getattr(event,'num',None)==4 or delta>0 else 1
        axis='x' if getattr(event,'state',0)&1 else 'y'
        # The private tag precedes native class bindings: scroll the innermost
        # text/table first, and the outer pane only when it reaches an edge.
        p=widget
        while p is not None and p is not self:
            if p is not self.canvas and isinstance(p,(tk.Text,tk.Listbox,ttk.Treeview,tk.Canvas)):
                view=getattr(p,axis+'view',None)
                scroll=getattr(p,axis+'view_scroll',None)
                if view and scroll:
                    first,last=view()
                    if (direction<0 and first>0) or (direction>0 and last<1):
                        scroll(direction,'units');return 'break'
            p=getattr(p,'master',None)
        getattr(self.canvas,axis+'view_scroll')(direction,'units')
        return 'break'

    def resize(self,event=None):
        if not self.winfo_exists():return
        width=max(self.body.winfo_reqwidth(),self.canvas.winfo_width())
        height=max(self.body.winfo_reqheight(),self.canvas.winfo_height())
        self.canvas.itemconfigure(self.item,width=width,height=height)
        self.canvas.configure(scrollregion=(0,0,width,height))

    def retheme(self,event=None):
        self.canvas.configure(background=palette(self)['bg']);self.resize()

    def reveal(self,event):
        widget=event.widget
        if not isinstance(widget,tk.Misc):return
        p=widget
        while p is not None and p is not self.body:p=getattr(p,'master',None)
        if p is None:return
        # Focus on a nested scrollable text/table should scroll the outer pane,
        # not change its internal selection or scrolling state.
        self.update_idletasks()
        for axis in ('x','y'):
            start=getattr(widget,'winfo_root'+axis)()-getattr(self.body,'winfo_root'+axis)()
            span=widget.winfo_width() if axis=='x' else widget.winfo_height()
            total=self.body.winfo_width() if axis=='x' else self.body.winfo_height()
            visible=self.canvas.winfo_width() if axis=='x' else self.canvas.winfo_height()
            view=getattr(self.canvas,axis+'view')
            first,last=view()
            if total<=visible:continue
            if span>=visible:view('moveto',max(0,start/total));continue
            if start<first*total:view('moveto',max(0,start/total))
            elif start+span>last*total:view('moveto',max(0,(start+span-visible)/total))
