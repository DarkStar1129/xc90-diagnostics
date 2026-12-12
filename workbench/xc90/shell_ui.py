"""Optional presentation shell. One Application, original widgets, no new operations.
No timer, worker, session calls or direct registry submission in this renderer.
"""
import tkinter as tk
from tkinter import ttk, font
from .tk_design import ValueCard, palette, badge_text, ScrollViewport

WORKSPACES = ('Vehicle Overview', 'Diagnostics', 'Transmission', 'Sessions',
              'Offline Research', 'Settings', 'Legacy interface')
SHORT_NAMES = ('Overview', 'Diagnostics', 'Transmission', 'Sessions',
               'Research', 'Settings', 'Legacy')
TAB_INDEX = {'Diagnostics': 0, 'Transmission': 2, 'Sessions': 5, 'Offline Research': 5}


def may_switch(busy, connected, closing, pending):
    return not (busy or connected or closing or pending)


def mode_text(mode, session_present):
    if session_present:
        origin = {'simulation': 'SIMULATOR — fictional data', 'hardware': 'HARDWARE SESSION'}.get(mode.source, 'SESSION SOURCE UNKNOWN')
    else:
        origin = 'SIMULATOR SELECTED — fictional data' if mode.interface == 'simulator' else 'HARDWARE SELECTED — not connected'
    return origin + '  |  ' + mode.connection.capitalize()


class ShellView:
    """Uses the original viewport and notebook; only visibility and tab change."""
    def __init__(self, app, viewport):
        self.app, self.viewport, self.root = app, viewport, app.root
        self.body = viewport.body
        self.original = [(w, w.pack_info()) for w in self.body.pack_slaves()]
        self.enabled = False
        self.workspace = WORKSPACES[0]
        self.controls = {}
        self.modebar = ttk.Frame(self.root, padding=(8,4))
        ttk.Label(self.modebar,text='XC90 WORKBENCH  /  2007 · 3.2 AWD',style='XC90.muted.TLabel').pack(anchor='w')
        self.mode_label = ttk.Label(self.modebar, font='XC90Heading', anchor='w')
        self.mode_label.pack(fill='x')
        self.chips = ttk.Label(self.modebar, anchor='w')
        self.chips.pack(fill='x')
        row = ttk.Frame(self.modebar); row.pack(fill='x')
        self.jobs_button = ttk.Button(row, text='Jobs: 0', command=self.show_jobs); self.jobs_button.pack(side='left')
        self.cancel = ttk.Button(row, text='Cancel jobs', command=app.cancel_offline); self.cancel.pack(side='left', padx=3)
        self._proxy(row, 'stop_button', 'Stop').pack(side='left', padx=3)
        self.switch = ttk.Button(row, text='Exit sidebar', command=app.toggle_sidebar); self.switch.pack(side='right')
        self.modebar.bind('<Configure>', self._wrap, add='+')
        self.nav = ttk.Frame(self.root, padding=(4,6))
        ttk.Label(self.nav, text='Workspaces', style='XC90.muted.TLabel').pack(anchor='w',pady=(0,4))
        self.nav_viewport=ScrollViewport(self.nav)
        self.nav_viewport.pack(fill='both',expand=True)
        self.nav_buttons = []
        for full, short in zip(WORKSPACES, SHORT_NAMES):
            b = ttk.Button(self.nav_viewport.body, text=short, command=lambda w=full:self.navigate(w));b.pack(fill='x',pady=2)
            self.nav_buttons.append(b)
        self.content = ttk.Frame(self.body, padding=4)
        self.title = ttk.Label(self.content, style='XC90.Title.TLabel');self.title.pack(anchor='w')
        self.info = ttk.Label(self.content, wraplength=500);self.info.pack(fill='x',pady=(2,8))
        self.overview = ttk.Frame(self.content)
        self.overview.pack(fill='x')
        self.voltage_grid=ttk.Frame(self.overview);self.voltage_grid.pack(fill='x',pady=3)
        self.cards = {};self.card_frames=[];self._card_columns=0
        for name,title in (('adapter','Adapter supply'),('ecu','ECM supply')):
            frame=ttk.Frame(self.voltage_grid,relief='solid',borderwidth=1,padding=6)
            c=ValueCard(frame,title);c.pack(fill='x');self.cards[name]=c;self.card_frames.append(frame)
        self.viewport.canvas.bind('<Configure>',self._overview_layout,add='+')
        self._overview_layout()
        ttk.Label(self.overview,textvariable=app.temperature_value,font='XC90Heading',wraplength=460).pack(anchor='w',pady=(8,0))
        ttk.Label(self.overview,textvariable=app.temperature_detail,wraplength=460).pack(anchor='w')
        ttk.Label(self.overview,textvariable=app.link,wraplength=460).pack(anchor='w',pady=(8,0))
        ttk.Label(self.overview,textvariable=app.recording_save_status,wraplength=460).pack(anchor='w')
        self.action_row=ttk.Frame(self.overview);self.action_row.pack(fill='x',pady=8)
        self.action_buttons=[self._proxy(self.action_row,k,t) for k,t in (('connect_button','Connect + identify'),('disconnect_button','Disconnect'),('hub_button','Integrated workspace'))]
        self._action_columns=0;self._overview_layout()
        ttk.Label(self.overview,textvariable=app.status,wraplength=460).pack(anchor='w')
        self.job_window=None;self.job_rows=None;self.job_snapshot=()
        self._last_jobs=None
        self._keys=[]
        # Theme events come from the existing shared design engine.
        self.modebar.bind('<<XC90ThemeChanged>>',lambda e:self._theme_changed(),add='+')

    def _theme_changed(self):
        self._nav_size();self._overview_layout();self.refresh()

    def _overview_layout(self,event=None):
        available=max(0,self.viewport.canvas.winfo_width()-32)
        f=font.nametofont('XC90Body',root=self.root)
        columns=2 if available>=max(560,2*(f.measure('Adapter supply')+70)) else 1
        if columns!=self._card_columns:
            self._card_columns=columns
            for i,frame in enumerate(self.card_frames):
                frame.grid_forget();frame.grid(row=i//columns,column=i%columns,sticky='nsew',padx=3,pady=3)
            for i in range(2):self.voltage_grid.columnconfigure(i,weight=1 if i<columns else 0)
        if hasattr(self,'action_buttons'):
            columns=3 if available>=sum(w.winfo_reqwidth()+12 for w in self.action_buttons) else 1
            if columns!=self._action_columns:
                self._action_columns=columns
                for i,w in enumerate(self.action_buttons):
                    w.grid_forget();w.grid(row=i//columns,column=i%columns,sticky='w',padx=3,pady=2)

    def _nav_style(self):
        c=palette(self.nav);style=ttk.Style(self.root)
        style.configure('XC90.NavSelected.TButton',background=c['selection'],foreground=c['text'])
        style.map('XC90.NavSelected.TButton',background=[('active',c['selection']),('!disabled',c['selection'])])


    def _nav_size(self):
        f=font.nametofont('XC90Body',root=self.root)
        self.nav_viewport.canvas.configure(width=max(f.measure(n) for n in SHORT_NAMES)+28)
        self._nav_style()

    def _proxy(self,parent,key,text):
        # Invoke the original command, never a replacement workflow.
        original=getattr(self.app,key)
        widget=ttk.Button(parent,text=text,command=original.invoke)
        self.controls.setdefault(key,[]).append(widget)
        return widget

    def _wrap(self,event=None):
        width=max(100,self.modebar.winfo_width()-20)
        self.mode_label.configure(wraplength=width);self.chips.configure(wraplength=width)

    def set_enabled(self, enabled):
        if enabled==self.enabled:return
        self.enabled=enabled
        if enabled:
            self.modebar.pack(side='top',fill='x',before=self.viewport)
            self._nav_size()
            self.nav.pack(side='left',fill='y',before=self.viewport)
            for i,w in enumerate(WORKSPACES,1):
                seq='<Control-Key-%d>'%i
                self._keys.append((seq,self.root.bind(seq,lambda e,w=w:self._shortcut(w),add='+')))
            self._keys.append(('<F6>',self.root.bind('<F6>',self._cycle_focus,add='+')))
            self.navigate(WORKSPACES[0]);self.refresh()
        else:
            self.navigate('Legacy interface')
            self.modebar.pack_forget();self.nav.pack_forget()
            if self.job_window is not None:
                if self.job_window.winfo_exists():self.job_window.destroy()
                self.job_window=None
            for seq,ident in self._keys:self.root.unbind(seq,ident)
            self._keys.clear()

    def _shortcut(self,w):
        if self.enabled:self.navigate(w);return 'break'

    def _cycle_focus(self,event):
        if not self.enabled:return
        current=self.root.focus_get()
        targets=[self.jobs_button,self.nav_buttons[WORKSPACES.index(self.workspace)],self.app.notebook if self.workspace in TAB_INDEX or self.workspace=='Legacy interface' else self.controls['connect_button'][0] if self.workspace=='Vehicle Overview' else self.app.choice]
        target=targets[(targets.index(current)+1)%len(targets)] if current in targets else targets[0]
        target.focus_set();return 'break'

    def navigate(self, workspace):
        if workspace not in WORKSPACES:raise ValueError('Unknown workspace')
        self.workspace=workspace
        # Same-parent visibility only. Never reparent or recreate a notebook.
        self.content.pack_forget()
        for w,_ in self.original:w.pack_forget()
        self.app.shell_legacy_visibility(workspace=='Legacy interface')
        if workspace=='Legacy interface':
            for w,info in self.original:w.pack(**info)
        elif workspace=='Settings':
            # Existing interface selector, theme and text size controls.
            for w,info in self.original:
                if w is not self.app.notebook:w.pack(**info)
        else:
            self.title.configure(text=workspace)
            self.info.configure(text={'Vehicle Overview':'Selected mode and existing diagnostic observations. No automatic requests.',
                'Diagnostics':'Existing diagnostic notebook. Experimental service controls remain in Legacy interface.',
                'Transmission':'Existing Volvo / TCM controls. Recorded reviews are available in Sessions.',
                'Sessions':'Existing session review, recording and export controls.',
                'Offline Research':'Existing offline research and review tools; no new operations.'}[workspace])
            if workspace=='Vehicle Overview':self.overview.pack(fill='x')
            else:self.overview.pack_forget()
            self.content.pack(fill='x')
            if workspace in TAB_INDEX:
                self.app.notebook.pack(fill='both',expand=True)
                self.app.notebook.select(TAB_INDEX[workspace])
        self.viewport.canvas.xview_moveto(0);self.viewport.canvas.yview_moveto(0)
        for w,b in zip(WORKSPACES,self.nav_buttons):
            b.configure(style='XC90.NavSelected.TButton' if w==workspace else 'TButton')
        self.nav_viewport.reveal(type('Focus',(),{'widget':self.nav_buttons[WORKSPACES.index(workspace)]})())
        self.refresh()

    def apply(self, state, mode, jobs):
        if not self.enabled:return
        for key,widgets in self.controls.items():
            if key not in state.enabled:raise ValueError('Unmapped shell control')
            # Includes the existing post-model Connect interlock.
            actual=str(getattr(self.app,key).cget('state'))
            for w in widgets:w.configure(state=actual)
        self.refresh(mode,jobs)

    def refresh(self, mode=None, jobs=None):
        if not self.enabled:return
        mode=mode or self.app.mode_status()
        jobs=tuple(self.app.offline.active()) if jobs is None else tuple(jobs)
        self.mode_label.configure(text=mode_text(mode,self.app.session is not None),foreground=palette(self.modebar)['warning' if mode.banner_kind=='simulator' else 'text'])
        # Same controller-generated models as the legacy voltage cards.
        models=self.app.shell_voltage_models()
        parts=[]
        for key,model in models.items():
            self.cards[key].show(model.display,severity='warning' if model.low_supply_advisory else None)
            parts.append(('Adapter' if key=='adapter' else 'ECM')+': '+model.display['text']+' '+badge_text(model.display))
        self.chips.configure(text='   |   '.join(parts))
        self.jobs_button.configure(text='Jobs: %d'%len(jobs))
        self.cancel.configure(state='normal' if jobs and not self.app.closing else 'disabled')
        self.switch.configure(state='normal' if may_switch(self.app.busy,self.app.connected,self.app.closing,jobs) else 'disabled')
        self.job_snapshot=jobs
        if self.job_window is not None and self.job_window.winfo_exists() and jobs!=self._last_jobs:self._render_jobs()

    def show_jobs(self):
        if self.job_window is not None and self.job_window.winfo_exists():self.job_window.lift();return
        self.job_window=tk.Toplevel(self.root);self.job_window.title('Offline work')
        self.job_rows=ttk.Frame(self.job_window,padding=8);self.job_rows.pack(fill='both',expand=True)
        self._render_jobs()

    def _render_jobs(self):
        self._last_jobs=self.job_snapshot
        for w in self.job_rows.winfo_children():w.destroy()
        if not self.job_snapshot:ttk.Label(self.job_rows,text='No active or pending offline jobs.').pack(anchor='w')
        for job in self.job_snapshot:
            line=ttk.Frame(self.job_rows);line.pack(fill='x',pady=3)
            ttk.Label(line,text=(job.title or job.kind)+' — '+job.state+'\n'+job.progress_text,wraplength=340).pack(side='left',fill='x',expand=True)
            ttk.Button(line,text='Cancel',command=lambda j=job.job_id:self.app.cancel_offline_job(j)).pack(side='right')
