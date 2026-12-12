"""Opt-in offline VIDA SQL export; does not load J2534 or modify VIDA."""
import argparse, csv, datetime, hashlib, json, os, re, subprocess, tempfile, zipfile
from pathlib import Path

DATASETS = ('databases','carcom_schema','session_schema','variants','configs','parameters','readouts','faults','freeze_frames','ecu_info','enum_values','fault_details','body_configs','freeze_frame_index','config_details','parameter_layout','fault_flags','linked_frames','counter_schema','status_identifiers','fault_counters','status_schema','service_schema','image_schema','vehicle_models','model_years','document_catalog','document_profiles','document_count','block_type_coverage','alternate_layouts','profile_join_check','basedata_profile_schema','document_applicability','document_applicability_count','profile_descriptions','alternate_parameters','status')
MAX_BYTES = 64*1024*1024

def package(directory, output, server, variant_ids, skip_history, backend='powershell',service_catalog=False):
    directory, output = Path(directory), Path(output)
    files = {}
    total = 0
    for name in DATASETS:
        p = directory / (name+'.csv')
        if p.is_file():
            total += p.stat().st_size
            if total > MAX_BYTES: raise ValueError('Export exceeds 64 MiB; narrow research scope')
            files[p.name] = p.read_bytes()
    if 'status.csv' not in files: raise ValueError('No status file: PowerShell export did not complete')
    manifest = {'format':'xc90-vida-research-1','collector_version':'0.7.1','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'server':server,'backend':backend,'variant_ids':variant_ids,'history_skipped':skip_history,'service_catalog_requested':service_catalog,'history_scope':'latest 100 readout IDs, may include other vehicles; not vehicle verified','files':{n:hashlib.sha256(b).hexdigest() for n,b in files.items()}}
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items(): z.writestr(n,b)
        z.writestr('manifest.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(output) as z:
        if z.testzip(): raise IOError('ZIP CRC check failed')
        for n,h in manifest['files'].items():
            if hashlib.sha256(z.read(n)).hexdigest()!=h: raise IOError('ZIP digest check failed')
    return manifest

def local_instances():
    import winreg
    names=set()
    for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL',0,winreg.KEY_READ|view) as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    name=winreg.EnumValue(key,i)[0]
                    if re.fullmatch(r'[A-Za-z0-9_]+',name): names.add('.' if name.upper()=='MSSQLSERVER' else '.\\'+name)
        except OSError: pass
    return sorted(names)

BODY_CANDIDATES = (3404,3281,1942,396,395,279,194,1173,1349,920,921,1152,1337,230,529,614,821)

def selection_ids(explicit, include_body=False):
    if explicit and not re.fullmatch(r'\d{1,9}(?:,\d{1,9}){0,49}',explicit):
        raise ValueError('Invalid numeric variant ID list')
    ids=list(dict.fromkeys([int(x) for x in explicit.split(',') if x]+(list(BODY_CANDIDATES) if include_body else [])))
    if len(ids)>50: raise ValueError('At most 50 distinct variant IDs')
    return ','.join(map(str,ids))

def coverage(data, variant_ids):
    """Report selected variant extraction coverage without treating IDs as installed."""
    from collections import Counter
    catalog={r['variant_id']:r for r in data.get('variants',[])}
    counts=Counter(r['variant_id'] for r in data.get('parameters',[]))
    config=Counter(r['variant_id'] for r in data.get('configs',[]))
    return [dict(variant_id=v, name=catalog.get(v,{}).get('ecu_name','not in exported catalog'),
                 parameters=counts[v],configs=config[v]) for v in dict.fromkeys(variant_ids.split(',')) if v]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend', choices=('powershell','sqlcmd'), default='powershell', help='Local SQL client backend')
    p.add_argument('--confirm-script',action='store_true',help='Ask before allowing the bundled PowerShell script in this process')
    p.add_argument('--discover',action='store_true',help='List local SQL instance names from registry; no SQL connection')
    p.add_argument('--allow-bundled-script',action='store_true',help='Opt in to process-only PowerShell execution-policy bypass for reviewed bundled script')
    p.add_argument('--server',default=r'.\VIDA',help='Local SQL instance only')
    p.add_argument('--variant-ids',default='',help='Optional comma-separated numeric variant IDs; added to observed identities')
    p.add_argument('--body-candidates',action='store_true',help='Include 17 logged/catalog body variant candidates; research only, not installed identities')
    p.add_argument('--service-catalog',action='store_true',help='Opt-in English ServiceRep metadata for XC90 2007; no document contents or images')
    p.add_argument('--skip-history',action='store_true',help='Exclude fault history and freeze frames')
    p.add_argument('--output',type=Path,help='New ZIP path')
    a=p.parse_args()
    if os.name!='nt': p.error('Run on the Windows VIDA PC; no vehicle necessary')
    print('Local SQL registry instances: '+(', '.join(local_instances()) or '(none discovered)'))
    if a.discover: return
    if not re.fullmatch(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',a.server,re.I): p.error('Local SQL instance required')
    try: a.variant_ids=selection_ids(a.variant_ids,a.body_candidates)
    except ValueError as exc: p.error(str(exc))
    if a.body_candidates: print('Including 17 historical body variant candidates, NOT confirmed installed modules.')
    root=Path(__file__).resolve().parent; output=a.output or root/'Research'/('XC90-VIDA-Research-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.zip')
    if output.exists(): p.error('Output already exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    print('Local SQL SELECT queries only. Close diagnostics and disconnect the vehicle. History can include other vehicles; review before sharing. No credentials or database dumps requested.')
    if a.confirm_script and a.backend=='powershell' and not a.allow_bundled_script:
        print('Review vida_export.ps1 first. Allow this bundled script for this PowerShell process only?')
        if input('Type YES to continue: ').strip()!='YES': p.exit(0,'Cancelled. No SQL queries executed.\n')
        a.allow_bundled_script=True
    with tempfile.TemporaryDirectory(prefix='xc90-sql-') as td:
        try:
            if a.backend=='sqlcmd':
                from sqlcmd_backend import export
                export(td,a.server,a.variant_ids,a.skip_history,service_catalog=a.service_catalog)
            else:
                exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
                cmd=[str(exe),'-NoProfile','-NonInteractive']
                if a.allow_bundled_script: cmd+=['-ExecutionPolicy','Bypass']
                cmd+=['-File',str(root/'vida_export.ps1'),'-OutDir',td,'-Server',a.server]
                if a.variant_ids: cmd+=['-VariantIds',a.variant_ids]
                if a.skip_history: cmd+=['-SkipHistory']
                if a.service_catalog: cmd+=['-ServiceCatalog']
                subprocess.run(cmd,check=True,timeout=1200)
            package(td,output,a.server,a.variant_ids,a.skip_history,a.backend,a.service_catalog)
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            p.exit(1,"SQL export did not complete: %s\nIf PowerShell policy blocked the script, review it and use --allow-bundled-script or --backend sqlcmd.\n"%exc)
    print('Research ZIP verified: '+str(output))
    with zipfile.ZipFile(output) as z:
        statuses=list(csv.DictReader(__import__('io').StringIO(z.read('status.csv').decode('utf-8-sig'),newline='')))
        data={k:list(csv.DictReader(__import__('io').StringIO(z.read(k+'.csv').decode('utf-8-sig'),newline=''))) for k in ('variants','parameters','configs') if k+'.csv' in z.namelist()}
    for row in statuses: print('{dataset}: {status} ({rows} rows)'.format(**row))
    for row in coverage(data,a.variant_ids): print('Variant {variant_id} | {name} | {parameters} definition rows | {configs} configs (research only)'.format(**row))
    if any(x['status']=='error' for x in statuses):
        print('PARTIAL EXPORT: inspect status.csv; send ZIP even if some queries failed.'); return 2
    return 0

if __name__=='__main__': raise SystemExit(main())
