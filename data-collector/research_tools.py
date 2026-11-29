"""Read-only environment assessment and aggregate-only sharing report.
No raw trace, SQL rows, filenames, source identifiers or free text in sharing output.
"""
import argparse,csv,io,json,os,platform,re,shutil,struct,subprocess,sys,zipfile
from pathlib import Path
from collections import Counter
from archive_check import inspect
from vida_research import local_instances


def command(args,timeout=12):
    try:
        p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
        return {'ok':p.returncode==0,'output':p.stdout.decode('utf-8',errors='replace').strip()[:4000],'returncode':p.returncode}
    except (OSError,subprocess.SubprocessError):return {'ok':False,'output':'','returncode':None}


def pe_bits(path):
    try:
        with open(path,'rb') as f:
            if f.read(2)!=b'MZ':return None
            f.seek(60);offset=struct.unpack('<I',f.read(4))[0]
            if offset>1024*1024:return None
            f.seek(offset)
            if f.read(4)!=b'PE\0\0':return None
            return {0x14c:32,0x8664:64,0xaa64:64}.get(struct.unpack('<H',f.read(2))[0])
    except (OSError,struct.error):return None


def drivers():
    import winreg
    result=[]
    for view,bits in [(winreg.KEY_WOW64_32KEY,32),(winreg.KEY_WOW64_64KEY,64)]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\PassThruSupport.04.04',0,winreg.KEY_READ|view) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    name=winreg.EnumKey(key,i)
                    try:
                        with winreg.OpenKey(key,name,0,winreg.KEY_READ|view) as sub:
                            dll=winreg.QueryValueEx(sub,'FunctionLibrary')[0];p=Path(os.path.expandvars(dll));result.append({'registry_view_bits':bits,'dll_present':p.is_file(),'dll_bits':pe_bits(p),'mongoose_label':bool(re.search('mongoose',name,re.I))})
                    except (OSError,TypeError):result.append({'registry_view_bits':bits,'dll_present':False,'dll_bits':None,'mongoose_label':bool(re.search('mongoose',name,re.I))})
        except OSError:pass
    return result


def environment(server=r'.\VIDA'):
    if os.name!='nt':raise ValueError('Run environment assessment on the Windows VIDA laptop')
    if not re.fullmatch(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',server,re.I):raise ValueError('Local instance only')
    service='MSSQL$'+server.split('\\')[-1] if '\\' in server else 'MSSQLSERVER'
    status=command(['sc','query',service]);match=re.search(r'STATE\s*:\s*(\d+)',status['output'],re.I)
    root=Path(os.environ.get('SystemRoot',r'C:\Windows'));ps=root/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe';version=command([str(ps),'-NoProfile','-NonInteractive','-Command','$PSVersionTable.PSVersion.ToString()']);policy=command([str(ps),'-NoProfile','-NonInteractive','-Command','Get-ExecutionPolicy -List'])
    result={'format':'xc90-environment-health-1','windows_release':platform.release(),'windows_version':platform.version(),'python_version':platform.python_version(),'process_bits':struct.calcsize('P')*8,'local_sql_instances':local_instances(),'sql_service_running':match.group(1)=='4' if match else None,'powershell_version':version['output'] if version['ok'] else None,'powershell_policies':policy['output'] if policy['ok'] else None,'sqlcmd_available':bool(shutil.which('sqlcmd')),'j2534_registry_entries':drivers(),'free_disk_bytes':shutil.disk_usage(root.anchor).free,'vida_home_exists':Path(os.environ.get('VIDA_HOME',r'C:\VIDA')).is_dir(),'sql_checks':{}}
    exe=shutil.which('sqlcmd')
    if exe:
        from sqlcmd_backend import run_query
        for db in ('master','CarCom','DiagSwdlSession','servicerep_en-US','imagerepository'):
            try:run_query(exe,server,db,'SELECT 1 AS probe',['probe']);result['sql_checks'][db]='accessible'
            except (OSError,ValueError,subprocess.SubprocessError):result['sql_checks'][db]='query failed; inspect normal research status'
        try:result['sql_product_version']=run_query(exe,server,'master',"SELECT CONVERT(varchar(40),SERVERPROPERTY('ProductVersion')) AS version",['version'])[0][0]
        except (OSError,ValueError,IndexError,subprocess.SubprocessError):result['sql_product_version']=None
    return result


def sharing_summary(path):
    checked=inspect(path)
    result={'format':'xc90-aggregate-sharing-1','archive_kind':checked['kind'],'integrity_verified':checked['verified'],'no_reported_gaps':checked['complete'],'warning_count':len(checked['errors']),'privacy_notice':'Aggregate counts only. Original ZIP remains private and unchanged. Review even aggregate metadata before sharing.'}
    with zipfile.ZipFile(path) as z:
        if checked['kind']=='VIDA SQL research':
            from vida_research import DATASETS
            rows=list(csv.DictReader(io.StringIO(z.read('status.csv').decode('utf-8-sig'))));allowed=set(DATASETS)|{'history'}
            result['query_counts']={r['dataset']:{'status':r['status'],'rows':int(r['rows'])} for r in rows if r['dataset'] in allowed}
        else:
            # No path, notes, conditions, timestamps, VINs, SQL errors or filenames.
            from capture_archive import latest_rows
            result['latest_source_file_count']=len(latest_rows(z))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('environment','sharing-summary'));p.add_argument('archive',nargs='?',type=Path);p.add_argument('--server',default=r'.\VIDA');p.add_argument('--output',type=Path);a=p.parse_args()
    try:
        if a.mode=='environment':result=environment(a.server);default='environment_health.json'
        else:result=sharing_summary(a.archive or Path(input('Private capture or SQL ZIP: ').strip().strip('"')));default='privacy_summary.json'
        dest=a.output or Path.cwd()/default
        with dest.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2)
        print('New report: '+str(dest));print('Original source unchanged. Review before sharing.')
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(1,'Report failed: %s\n'%e)
if __name__=='__main__':main()
