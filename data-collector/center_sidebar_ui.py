"""Optional group navigation for the existing Research Center form."""
import tkinter as tk
from tkinter import ttk, font
from tk_design import ScrollViewport, palette


class GroupSidebar:
    def __init__(self,root,viewport,names,choose,exit_sidebar,status,run_button=None):
        self.root=root;self.viewport=viewport;self.choose=choose;self.names=tuple(names);self.enabled=False
        self.bar=ttk.Frame(root,padding=6)
        self.caption=ttk.Label(self.bar,text='XC90 Research Center · local tools',font='XC90Heading');self.caption.pack(anchor='w')
        ttk.Label(self.bar,text='Private evidence · No vehicle commands').pack(anchor='w')
        self.exit=ttk.Button(self.bar,text='Exit sidebar',command=exit_sidebar);self.exit.pack(side='right')
        self.run=None
        if run_button is not None:
            self.run=ttk.Button(self.bar,text='Run task',command=run_button.invoke);self.run.pack(side='right',padx=4)
        self.status=ttk.Label(self.bar,textvariable=status,wraplength=300);self.status.pack(side='left',fill='x',expand=True)
        self.nav=ttk.Frame(root,padding=4)
        self.scroll=ScrollViewport(self.nav);self.scroll.pack(fill='both',expand=True)
        self.buttons={}
        for name in self.names:
            b=ttk.Button(self.scroll.body,text=name,command=lambda n=name:self.choose(n));b.pack(fill='x',pady=2);self.buttons[name]=b
        self.nav.bind('<<XC90ThemeChanged>>',lambda e:self.resize(),add='+')
        self.keys=[]
    def resize(self):
        f=font.nametofont('XC90Body',root=self.root)
        self.scroll.canvas.configure(width=min(340,max(f.measure(n) for n in self.names)+28))
        self.caption.configure(wraplength=max(100,self.root.winfo_width()-20))
        c=palette(self.nav);style=ttk.Style(self.root);style.configure('XC90.GroupSelected.TButton',background=c['selection'],foreground=c['text']);style.map('XC90.GroupSelected.TButton',background=[('active',c['selection']),('!disabled',c['selection'])])
    def show(self,enabled):
        if enabled==self.enabled:return
        self.enabled=enabled
        if enabled:
            self.resize();self.bar.pack(side='top',fill='x',before=self.viewport);self.nav.pack(side='left',fill='y',before=self.viewport)
            for i,n in enumerate(self.names,1):
                seq='<Control-Key-%d>'%i;self.keys.append((seq,self.root.bind(seq,lambda e,n=n:self.shortcut(n),add='+')))
        else:
            self.bar.pack_forget();self.nav.pack_forget()
            for seq,ident in self.keys:self.root.unbind(seq,ident)
            self.keys.clear()
    def shortcut(self,name):
        if self.enabled:self.choose(name);return 'break'
    def update(self,group,pending):
        if not self.enabled:return
        self.exit.configure(state='disabled' if pending else 'normal')
        if self.run is not None:self.run.configure(state='disabled' if pending else 'normal')
        for name,b in self.buttons.items():
            b.configure(state='disabled' if pending else 'normal',style='XC90.GroupSelected.TButton' if name==group else 'TButton')
