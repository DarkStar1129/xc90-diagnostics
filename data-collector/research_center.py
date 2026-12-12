"""Collector 0.7.4.1 graphical launcher. Fixed local tools, no shell or vehicle I/O."""
import os, re, sys, subprocess, threading, queue, datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parent
# field: label, kind, default
SERVER=('Local SQL instance','text',r'.\VIDA')
OUTPUT=('New output file (optional)','save','')
TASKS={
 'SQL-backed diagnostic intelligence':('catalog_intelligence.py',{'source':('VIDA vehicle log or capture ZIP','file',''),'catalog':('VIDA SQL research ZIP','file',''),'workbench':('Optional Workbench JSON','file',''),'session':('Session number (1-based)','text','1'),'readout':('Log readout number (1-based)','text','1'),'sql_readout':('SQL readout ID (optional, explicit)','text',''),'output':OUTPUT},'Offline transmission candidates, exact/fallback variants, historical faults, cross-checked freeze frames, retained TCM timelines and VIDA raw-shape inventory. No vehicle commands.'),
 'Volvo fault coverage':('fault_coverage.py',{'source':('VIDA vehicle log or capture ZIP','file',''),'catalog':('Optional VIDA SQL research ZIP','file',''),'workbench':('Optional Workbench JSON','file',''),'session':('Session number (1-based)','text','1'),'readout':('Readout number (1-based)','text','1'),'output':OUTPUT},'Offline semantic fault records and exact CarCom variant candidates. No vehicle commands.'),
 'Service recovery review':('service_recovery.py',{'archives':('Private service audits (multiple)','multi',''),'post_read':('Independent post-read (optional; one unresolved audit)','file',''),'output':OUTPUT},'Passive interrupted and unresolved audit review. No registry change or vehicle I/O.'),
 'ECM candidate audit acceptance':('ecm_acceptance.py',{'source':('Synthetic candidate audit JSONL','file',''),'external':('Original pre-report (optional)','file',''),'reference':('Independent driver log or capture ZIP (optional)','file',''),'output':OUTPUT},'Passive consistency and interruption review; no physical acceptance or vehicle commands.'),
 'Post-drive / service readiness':('postdrive.py',{'archives':('Workbench JSON reports (multiple)','multi',''),'output':OUTPUT},'Compare 1–8 recordings, exact fault masks, recorded voltage and TCM values. No live authorization.'),
 'Associate Workbench exports':('export_association.py',{'source':('Finalized Workbench capture ZIP','file',''),'folder':('Export directory (nonrecursive)','dir',''),'output':OUTPUT},'Find one matching hardware JSON/CSV pair by session time and exact sample fields. Private ZIP.'),
 'Check associated exports':('export_association.py',{'source':('Associated session ZIP','file','')},'Verify original capture, JSON and CSV hashes and matching sample fields.'),
 'Recorded REM / DIM':('recorded_body.py',{'source':('VIDA vehicle log or capture ZIP','file',''),'output':OUTPUT},'Offline semantic response review; identity and length gated. Private report.'),
 'Manufacturer service evidence':('manufacturer_service.py',{'source':('Original Mongoose TXT or capture ZIP','file',''),'output':OUTPUT},'Offline recognition of observed service acknowledgments and pending responses; no payload export or replay.'),
 'VIDA readout comparison':('readout_diff.py',{'source':('Before SQL research ZIP','file',''),'after':('After SQL ZIP (optional; same ZIP if blank)','file',''),'before_id':('Before readout ID','text',''),'after_id':('After readout ID','text',''),'output':OUTPUT},'Explicit historical readouts only; absence does not establish repair or complete ECU coverage.'),
 'Build active service bundle':('service_research.py',{'source':('Workbench operation audit JSONL','file',''),'external':('Original pre-service report','file',''),'after':('Optional post-service report','file',''),'output':OUTPUT},'Private ZIP; validates original pre-report hash, retains optional manually associated post-report. No vehicle commands.'),
 'DIM service reminder research':('service_research.py',{'source':('SQL research ZIP','file',''),'output':OUTPUT},'Offline DIM metadata and manual before/after reminder worksheet. No reset commands.'),
 'Review active service audit':('service_research.py',{'source':('Workbench active service JSONL or ZIP','file',''),'output':OUTPUT},'Offline structural and raw-field consistency review, not proof of origin or repair.'),
 'Service operation plan':('service_research.py',{'source':('SQL research ZIP','file',''),'operation':('Operation','choice:Engine DTC clear,Volvo module DTC clear,Service reminder reset','Service reminder reset'),'output':OUTPUT},'Offline procedure candidates and pre/post checklist; no reset or vehicle commands.'),
 'Compare service evidence':('service_research.py',{'source':('Before Workbench JSON','file',''),'after':('After Workbench JSON','file',''),'output':OUTPUT},'Compare matching generic fault responders in distinct hardware-labeled exports; not proof of service success.'),
 'Discover service dependencies':('document_extract.py',{'source':('Service ZIP','file','')},'Offline discovery of referenced graphics and documents. No SQL.'),
 'Extract referenced illustrations':('document_extract.py',{'server':SERVER,'source':('Verified service ZIP','file',''),'output':OUTPUT},'Explicitly retrieve discovered graphics only, maximum 12; no recursive extraction.'),
 'Verify completed worksheet':('guided_research.py',{'source':('Completed CSV','file','')},'Check worksheet format and reference values; not decoding validation.'),
 'Service title search':('guided_research.py',{'server':SERVER,'term':('Title keyword','text','blower'),'profile':('Exact profile ID (optional)','text',''),'output':OUTPUT},'Local SQLCMD title search; up to 500 matching document references, no contents.'),
 'Guided measurement worksheet':('guided_research.py',{'source':('SQL research ZIP','file',''),'module':('Module','choice:ECM,TCM,DEM,CCM,REM,BCM,SAS,PDM,IAM,ICM,DIM,UEM,SRS,PSM,DDM,AUD,MMM','CCM'),'workshop':('Historical workshop ID','text',''),'output':OUTPUT},'Offline research worksheet; existing VIDA read-only display only. No live approval.'),
 'Build unified session':('unified_session.py',{'source':('Original capture ZIP','file',''),'recordings':('Workbench JSONs (multiple)','multi',''),'output':OUTPUT},'Private bundle; explicitly associate recordings with capture. Not sanitized.'),
 'Check unified session':('unified_session.py',{'source':('Unified session ZIP','file','')},'Verify bundle hashes and review completeness.'),
 'Live capture':('collector.py',{'workbench':('Workbench log folder (optional)','dir',''),'exports':('Dedicated Workbench export folder (optional)','dir',''),'driver':('Driver log folder (optional)','dir',''),'interval':('Checkpoint seconds','text','30'),'minutes':('Maximum minutes','text','60'),'history':('Include recent history','bool',False)},'Graphical capture controls use the existing collector process. No vehicle commands.'),
 'VIDA SQL research':('vida_research.py',{'server':SERVER,'backend':('Backend','choice:sqlcmd,powershell','sqlcmd'),'ids':('Numeric variant IDs','text','2015,1323,416,1604,573,1267,1722'),'body':('Include 17 body candidates','bool',True),'service':('Include XC90 2007 service metadata','bool',True),'skip':('Exclude diagnostic history','bool',False),'bypass':('Allow reviewed bundled script (process only)','bool',False),'output':OUTPUT},'Disconnect vehicle; close VIDA and Workbench; leave SQL Server running. SQLCMD needs no script permission. PowerShell requires review and explicit process-only permission in this GUI.'),
 'Service documents':('document_extract.py',{'server':SERVER,'vcc':('VCC references (comma separated)','text',''),'graphic':('Graphic IDs (comma separated)','text',''),'profile':('Exact profile ID (optional)','text',''),'output':OUTPUT},'Explicit targets only; model/year filtering is not exact engine applicability. Private content.'),
 'Check capture / SQL archive':('archive_check.py',{'source':('Archive ZIP','file','')},'Verify archive integrity and report capture gaps.'),
 'Check service archive':('document_extract.py',{'source':('Service ZIP','file','')},'Verify targeted service document archive offline.'),
 'Trace index':('trace_index.py',{'source':('Mongoose TXT or ZIP','file',''),'compare':('Optional comparison file','file',''),'output':OUTPUT},'Build scoped replay fixture or compare trace counts.'),
 'Body variant review':('body_variants.py',{'source':('SQL research ZIP','file',''),'captures':('Capture ZIPs (multiple)','multi',''),'output':OUTPUT},'Catalog matches are candidates, not confirmed installed ECUs.'),
 'Coverage review':('research_coverage.py',{'archives':('Archive ZIPs (multiple)','multi',''),'evidence':('Evidence JSONs (optional)','multi',''),'aggregate':('Aggregate-only output','bool',True),'output':OUTPUT},'Compare up to 16 archives and eight evidence JSONs.'),
 'Environment health':('research_tools.py',{'server':SERVER,'output':OUTPUT},'Read-only environment checks. Does not load driver or modify Windows.'),
 'Sharing summary':('research_tools.py',{'source':('Capture or SQL ZIP','file',''),'output':OUTPUT},'Aggregate-only summary, not sanitization of original archive.'),
}

def build_args(task,values,root=ROOT,exe=sys.executable):
    if task not in TASKS:raise ValueError('Unknown task')
    script,fields,_=TASKS[task];v={k:values.get(k,spec[2]) for k,spec in fields.items()}
    cmd=[str(exe),'-u',str(Path(root)/script)]
    def one(k,required=False,directory=False):
        s=str(v.get(k,'')).strip()
        if not s:
            if required:raise ValueError(fields[k][0]+' required')
            return ''
        p=Path(s).expanduser().resolve(strict=True)
        if not (p.is_dir() if directory else p.is_file()):raise ValueError('Invalid path: '+s)
        return str(p)
    def multi(k,limit,required=False):
        paths=[str(Path(s.strip()).expanduser().resolve(strict=True)) for s in str(v.get(k,'')).split('|') if s.strip()]
        if len(paths)>limit or (required and not paths) or any(not Path(x).is_file() for x in paths):raise ValueError('Invalid selection for '+k)
        return paths
    def local():
        s=str(v['server']).strip()
        if not re.fullmatch(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',s,re.I):raise ValueError('Local SQL instance required')
        return ['--server',s]
    if task=='Live capture':
        for k,flag in [('workbench','--workbench'),('exports','--workbench-exports'),('driver','--driver-log')]:
            p=one(k,directory=True)
            if p:cmd.extend([flag,p])
        for k,low,high in [('interval',10,600),('minutes',1,180)]:
            n=int(v[k]);
            if not low<=n<=high:raise ValueError(k+' outside allowed range')
            cmd.extend(['--'+k,str(n)])
        if v['history']:cmd.append('--include-history')
    elif task=='VIDA SQL research':
        from vida_research import selection_ids
        ids=selection_ids(str(v['ids']).strip(),False); backend=v['backend']
        if backend not in ('powershell','sqlcmd'):raise ValueError('Unknown backend')
        cmd+=local()+['--backend',backend]
        if ids:cmd+=['--variant-ids',ids]
        for k,flag in [('body','--body-candidates'),('service','--service-catalog'),('skip','--skip-history')]:
            if v[k]:cmd.append(flag)
        if backend=='powershell' and v['bypass']:cmd.append('--allow-bundled-script')
    elif task=='Service recovery review':
        cmd+=multi('archives',128,True)
        p=one('post_read')
        if p:cmd+=['--post-read',p]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='ECM candidate audit acceptance':
        cmd+=[one('source',True)]
        for key in ('external','reference'):
            p=one(key)
            if p:cmd+=['--'+key,p]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Post-drive / service readiness':
        cmd+=multi('archives',8,True)
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Associate Workbench exports':
        cmd+=[one('source',True),'--folder',one('folder',True,directory=True)]
        if not str(v['output']).strip():raise ValueError('New ZIP output required')
    elif task=='Check associated exports':cmd+=['--check',one('source',True)]
    elif task in ('Manufacturer service evidence','Recorded REM / DIM'):
        cmd+=[one('source',True)]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='VIDA readout comparison':
        cmd+=[one('source',True)]
        a=one('after')
        if a:cmd+=['--after',a]
        for k in ('before_id','after_id'):
            if not re.fullmatch(r'\d{1,12}',str(v[k])):raise ValueError('Explicit numeric readout ID required')
            cmd+=['--'+k.replace('_','-'),str(v[k])]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Build active service bundle':
        cmd+=['--bundle-audit',one('source',True),'--external',one('external',True)]
        p=one('after')
        if p:cmd+=['--post-report',p]
        if not str(v['output']).strip():raise ValueError('New ZIP output required')
    elif task in ('DIM service reminder research','Review active service audit'):
        cmd+=['--sri' if task=='DIM service reminder research' else '--audit',one('source',True)]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Service operation plan':
        from service_evidence import OPERATIONS
        if v['operation'] not in OPERATIONS:raise ValueError('Unknown service operation')
        cmd+=['--plan',one('source',True),'--operation',v['operation']]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Compare service evidence':
        cmd+=['--before',one('source',True),'--after',one('after',True)]
        if not str(v['output']).strip():raise ValueError('New JSON output required')
    elif task=='Build unified session':
        cmd+=[one('source',True)]
        for p in multi('recordings',4):cmd+=['--recording',p]
        if not str(v['output']).strip():raise ValueError('New output file required')
    elif task=='Check unified session':cmd+=['--check',one('source',True)]
    elif task=='Service title search':
        from guided_research import search_sql
        profile=str(v['profile']).strip();search_sql(str(v['term']),profile or None);cmd+=local()+['--search',str(v['term'])]
        if profile:cmd+=['--profile-id',profile]
        if not str(v['output']).strip():raise ValueError('New output file required')
    elif task=='Guided measurement worksheet':
        from guided_research import MODULES
        if v['module'] not in MODULES or not re.fullmatch(r'\d{1,12}',str(v['workshop'])):raise ValueError('Explicit historical workshop ID required')
        cmd+=['--archive',one('source',True),'--module',v['module'],'--workshop',str(v['workshop'])]
        if not str(v['output']).strip():raise ValueError('New output file required')
    elif task=='Discover service dependencies':cmd+=['--dependencies',one('source',True)]
    elif task=='Extract referenced illustrations':cmd+=local()+['--graphics-from',one('source',True)]
    elif task=='Verify completed worksheet':cmd+=['--verify-worksheet',one('source',True)]
    elif task=='Service documents':
        from document_extract import VCC,GRAPHIC
        cmd+=local();n=0
        for k,pattern in [('vcc',VCC),('graphic',GRAPHIC)]:
            for s in str(v[k]).split(','):
                s=s.strip()
                if not s:continue
                if not pattern.fullmatch(s):raise ValueError('Invalid '+k+' reference')
                cmd+=['--'+k,s];n+=1
        if not 1<=n<=12:raise ValueError('Select 1–12 explicit references')
        if str(v['profile']).strip():
            if not re.fullmatch(r'[0-9a-fA-F]{16}',str(v['profile']).strip()):raise ValueError('Invalid exact profile ID')
            cmd+=['--profile-id',str(v['profile']).strip()]
    elif task=='Check service archive':cmd+=['--check',one('source',True)]
    elif task=='Check capture / SQL archive':cmd+=[one('source',True)]
    elif task=='Trace index':
        cmd+=[one('source',True)];p=one('compare')
        if p:cmd+=['--compare',p]
    elif task in ('Volvo fault coverage','SQL-backed diagnostic intelligence'):
        cmd+=[one('source',True)]
        for k in ('catalog','workbench'):
            p=one(k, task=='SQL-backed diagnostic intelligence' and k=='catalog')
            if p:cmd+=['--'+k,p]
        for k in ('session','readout'):
            if not re.fullmatch(r'[1-9][0-9]{0,5}',str(v[k])):raise ValueError('Positive index required')
            cmd+=['--'+k,str(v[k])]
        if task=='SQL-backed diagnostic intelligence' and str(v['sql_readout']).strip():
            if not re.fullmatch(r'[1-9][0-9]{0,11}',str(v['sql_readout']).strip()):raise ValueError('Explicit positive SQL readout ID required')
            cmd+=['--sql-readout',str(v['sql_readout']).strip()]
    elif task=='Body variant review':
        cmd+=[one('source',True)]
        for p in multi('captures',16):cmd+=['--capture',p]
    elif task=='Coverage review':
        cmd+=multi('archives',16,True)
        for p in multi('evidence',8):cmd+=['--evidence',p]
        if v['aggregate']:cmd.append('--aggregate')
    elif task=='Environment health':cmd+=['environment']+local()
    elif task=='Sharing summary':cmd+=['sharing-summary',one('source',True)]
    if 'output' in v:
        output=str(v['output']).strip()
        if not output and task in ('Environment health','Sharing summary'):
            output=str(Path(root)/('Reports')/(task.lower().replace(' ','-')+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json'))
        if output:
            p=Path(output).expanduser().resolve()
            if p.exists():raise FileExistsError('Output must be a new file')
            cmd+=['--output',str(p)]
    return cmd


def validate_sql_launch(values):
    """GUI launch guard only; presets may still save PowerShell without consent."""
    if values.get('backend', 'sqlcmd') == 'powershell' and not values.get('bypass', False):
        raise ValueError('PowerShell requires explicit process-only permission in this GUI. Select SQLCMD (no PowerShell script), or review vida_export.ps1 and tick Allow reviewed bundled script (process only). No system policy change is needed.')


def open_center(root):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, simpledialog
    import center_state as cs
    import task_groups as groups
    from task_controller import TaskSelection, plan_launch, save_extension, outcome
    from tk_design import apply,StatusLine,ScrollViewport
    from design_tokens import SCALES,scale_value
    groups.validate(TASKS)
    from capture_gui import open_capture,list_archives,verify_archive
    cfgpath=cs.path_for(ROOT)
    try:cfg=cs.load(cfgpath)
    except (ValueError,OSError):cfg={"presets":{},"history":[],"theme":"Light"}
    root.title('XC90 Diagnostic Research Center 0.7.4.1');root.geometry('980x720');root.minsize(750,550)
    apply(root,cfg.get('theme','Light'),scale_value(cfg.get('text_scale',100)))
    viewport=ScrollViewport(root,padding=12);viewport.pack(fill='both',expand=True);top=viewport.body
    title=ttk.Label(top,text='XC90 Diagnostic Research Center',style='XC90.Title.TLabel');title.pack(anchor='w')
    subtitle=ttk.Label(top,text='Local tools • Private evidence • No vehicle commands',style='XC90.muted.TLabel');subtitle.pack(anchor='w',pady=(0,8))
    navrow=ttk.Frame(top);navrow.pack(fill='x')
    group=tk.StringVar(value='VIDA SQL');group_selector=ttk.Combobox(navrow,textvariable=group,values=groups.names(),state='readonly',width=23);group_selector.pack(side='left',padx=(0,8))
    task=tk.StringVar(value='VIDA SQL research');selector=ttk.Combobox(navrow,textvariable=task,values=groups.tasks_for(group.get(),TASKS),state='readonly');selector.pack(side='left',fill='x',expand=True)
    description=tk.StringVar();ttk.Label(top,textvariable=description,wraplength=900).pack(anchor='w',pady=6)
    form=ttk.Frame(top);form.pack(fill='x');form.columnconfigure(1,weight=1);vars={}
    log=tk.Text(top,height=14,wrap='word',state='disabled');log.pack(fill='both',expand=True,pady=8)
    bar=ttk.Frame(top);bar.pack(fill='x');status=tk.StringVar(value='Ready');status_line=StatusLine(bar,textvariable=status);status_line.pack(side='left')
    active=[None];events=queue.Queue(maxsize=256); widgets=[];pending=[False]
    sidebar=None
    drain_timer=[None];destroyed=[False]
    def cancel_drain(event=None):
        if event is not None and event.widget is not root:return
        destroyed[0]=True
        if drain_timer[0] is not None:
            root.after_cancel(drain_timer[0]);drain_timer[0]=None
    root.bind('<Destroy>',cancel_drain,add='+')
    def sync_sidebar():
        if sidebar is not None:sidebar.update(group.get(),pending[0])
    def choose_sidebar_group(name):
        if pending[0]:return
        group.set(name);select_group()
    def toggle_sidebar():
        nonlocal sidebar
        if pending[0]:return
        if sidebar is None:
            from center_sidebar_ui import GroupSidebar
            sidebar=GroupSidebar(root,viewport,groups.names(),choose_sidebar_group,toggle_sidebar,status,button)
        sidebar.show(not sidebar.enabled)
        if sidebar.enabled:
            group_selector.pack_forget();title.pack_forget();subtitle.pack_forget()
        else:
            group_selector.pack(side='left',padx=(0,8),before=selector)
            title.pack(anchor='w',before=navrow);subtitle.pack(anchor='w',pady=(0,8),before=navrow)
        sidebar_toggle.configure(text='Exit sidebar' if sidebar.enabled else 'Try sidebar')
        sync_sidebar()

    def append(s):
        log.configure(state='normal');log.insert('end',s);lines=int(log.index('end-1c').split('.')[0]);
        if lines>4000:log.delete('1.0',str(lines-3000)+'.0')
        if log.count('1.0','end','chars')[0]>500000:log.delete('1.0','end-400000c')
        log.see('end');log.configure(state='disabled')
    def choose(k,kind):
        if kind=='multi':p=filedialog.askopenfilenames(parent=root);s='|'.join(p)
        elif kind=='dir':s=filedialog.askdirectory(parent=root)
        elif kind=='save':
            ext=save_extension(task.get())
            s=filedialog.asksaveasfilename(parent=root,defaultextension=ext)
        else:s=filedialog.askopenfilename(parent=root)
        if s:vars[k].set(s)
    def render(*_):
        for w in form.winfo_children():w.destroy()
        vars.clear();widgets.clear();_,fields,desc=TASKS[task.get()];description.set(desc)
        for i,(k,(label,kind,default)) in enumerate(fields.items()):
            v=tk.BooleanVar(value=default) if kind=='bool' else tk.StringVar(value=default);vars[k]=v
            ttk.Label(form,text=label).grid(row=i,column=0,sticky='w',padx=(0,10),pady=2)
            if kind=='bool':w=ttk.Checkbutton(form,variable=v)
            elif kind.startswith('choice:'):w=ttk.Combobox(form,textvariable=v,values=kind[7:].split(','),state='readonly')
            else:w=ttk.Entry(form,textvariable=v)
            w.grid(row=i,column=1,sticky='ew',pady=2);widgets.append(w)
            if kind in ('multi','file','save','dir'):
                b=ttk.Button(form,text='Browse',command=lambda k=k,kind=kind:choose(k,kind));b.grid(row=i,column=2,padx=5);widgets.append(b)
    def select_group(event=None):
        if pending[0]:return
        selection=TaskSelection(group.get(),task.get()).choose_group(group.get());selector.configure(values=selection.task_names)
        if task.get()!=selection.task:task.set(selection.task);render()
        sync_sidebar()
    def select_task(name):
        selection=TaskSelection(group.get(),task.get()).choose_task(name);group.set(selection.group);selector.configure(values=selection.task_names)
        task.set(selection.task);render();sync_sidebar()
    def worker(cmd):
        try:
            p=subprocess.Popen(cmd,cwd=str(ROOT),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False,bufsize=0,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            active[0]=p
            import codecs,locale
            decoder=codecs.getincrementaldecoder(locale.getpreferredencoding(False))(errors='replace')
            while True:
                data=p.stdout.read(4096)
                if not data:break
                events.put(('text',decoder.decode(data)))
            events.put(('text',decoder.decode(b'',final=True)));p.stdout.close();events.put(('done',p.wait()))
        except Exception as e:events.put(('error',str(e)))
    def remember(t,code):
        try:cs.save(cfgpath,cs.record(cfg,t,code))
        except (OSError,ValueError) as e:append('Could not save task history: '+str(e)+'\n')
    def capture_finished(code):
        events.put(('done',code))
    def save_preset():
        if pending[0] or task.get()!='VIDA SQL research':return
        name=simpledialog.askstring('Save SQL preset','Preset name (bypass and output path excluded):',parent=root)
        if name is None:return
        try:
            values={k:v.get() for k,v in vars.items()};build_args(task.get(),dict(values,output='',bypass=False));cs.save(cfgpath,cs.preset(cfg,name,values))
        except (ValueError,OSError) as e:messagebox.showerror('Preset',str(e),parent=root)
    def load_preset():
        if pending[0]:return
        name=simpledialog.askstring('Load preset','Available: '+', '.join(sorted(cfg['presets'])),parent=root)
        if name not in cfg['presets']:return
        select_task('VIDA SQL research')
        for k,v in cfg['presets'][name].items():
            if k in cs.KEYS and k in vars:vars[k].set(v)
        vars['bypass'].set(False)
    def show_history():
        w=tk.Toplevel(root);w.title('Local task history');t=tk.Text(w,width=75,height=20);t.pack(fill='both',expand=True);t.insert('end','\n'.join(str(x) for x in cfg['history']) or 'No tasks');t.configure(state='disabled')
    def browse_archives():
        if pending[0]:return
        files=list_archives(ROOT/'Sessions');w=tk.Toplevel(root);w.title('Private capture archives');lst=tk.Listbox(w,width=85,height=15);lst.pack(fill='both',expand=True)
        for p in files:lst.insert('end',p.name)
        def select():
            if pending[0]:return
            if not lst.curselection():return
            select_task('Check capture / SQL archive');vars['source'].set(str(files[lst.curselection()[0]]));w.destroy()
        ttk.Button(w,text='Select for verification',command=select).pack()
    def theme():
        apply(root,cfg.get('theme','Light'),scale_value(cfg.get('text_scale',100)))
    def toggle_theme():
        themes=('Light','Dark','Legacy');old=cfg.get('theme','Light');cfg['theme']=themes[(themes.index(old)+1)%len(themes)] if old in themes else 'Light';theme()
        try:cs.save(cfgpath,cfg)
        except OSError as e:append(str(e)+'\n')
    def change_scale():
        old=scale_value(cfg.get('text_scale',100));cfg['text_scale']=SCALES[(SCALES.index(old)+1)%len(SCALES)];theme()
        try:cs.save(cfgpath,cfg)
        except OSError as e:append(str(e)+'\n')
    def run():
        if pending[0]:return
        try:
            t=task.get();values={k:v.get() for k,v in vars.items()}
            plan=plan_launch(t,values,os.name);cmd=list(plan.command)
            if 'sql_private' in plan.confirmations:
                if not messagebox.askyesno('Local SQL research','Vehicle disconnected, VIDA and Workbench closed? SQL output is private. Continue?',parent=root):return
            if 'powershell_bypass' in plan.confirmations and not messagebox.askyesno('PowerShell permission','Have you reviewed vida_export.ps1? Allow process-only execution policy bypass?',parent=root):return
            if plan.output_parent:Path(plan.output_parent).mkdir(parents=True,exist_ok=True)
            append('\n--- '+t+' ---\n');pending[0]=True;selector.configure(state='disabled');group_selector.configure(state='disabled');button.configure(state='disabled');status_line.severity('muted');status.set('Running '+t+'…');sync_sidebar()
            if t=='Live capture':
                open_capture(root,cmd,capture_finished)
                append('Graphical capture window opened. Finish there to finalize.\n')
            else:threading.Thread(target=worker,args=(cmd,),daemon=True).start()
        except (ValueError,OSError) as e:
            pending[0]=False;selector.configure(state='readonly');group_selector.configure(state='readonly');button.configure(state='normal');status.set('Ready');sync_sidebar();messagebox.showerror('Cannot start',str(e),parent=root)
    def drain():
        drain_timer[0]=None
        if destroyed[0]:return
        for _ in range(40):
            try:kind,value=events.get_nowait()
            except queue.Empty:break
            if kind=='text':append(value)
            else:
                remember(task.get(),value if kind=='done' else 2)
                active[0]=None;pending[0]=False;selector.configure(state='readonly');group_selector.configure(state='readonly');button.configure(state='normal')
                sync_sidebar();result=outcome(kind,value);status.set(result.message);status_line.severity(result.severity);append('\n'+result.message+'\n')
        if not destroyed[0]:drain_timer[0]=root.after(100,drain)
    def close():
        if pending[0]:messagebox.showinfo('Task running','Finish the current task first. Live capture: use Finish capture in its window.',parent=root);return
        cancel_drain();root.destroy()
    nav=ttk.Frame(top);nav.pack(fill='x')
    for label,fn in [('Save SQL preset',save_preset),('Load preset',load_preset),('Task history',show_history),('Session archives',browse_archives),('Theme',toggle_theme),('Text size',change_scale)]:ttk.Button(nav,text=label,command=fn).pack(side='left',padx=2)
    layout_row=ttk.Frame(root,padding=(12,4));layout_row.pack(fill='x',before=viewport)
    sidebar_toggle=ttk.Button(layout_row,text='Try sidebar',command=toggle_sidebar);sidebar_toggle.pack(side='left')
    theme()
    button=ttk.Button(bar,text='Run selected task',command=run);button.pack(side='right');selector.bind('<<ComboboxSelected>>',render);group_selector.bind('<<ComboboxSelected>>',select_group);root.protocol('WM_DELETE_WINDOW',close);render();drain_timer[0]=root.after(100,drain);return root

if __name__=='__main__':
    import tkinter as tk
    app=tk.Tk();open_center(app);app.mainloop()
