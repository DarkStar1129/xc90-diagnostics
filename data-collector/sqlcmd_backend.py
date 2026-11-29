"""Alternative local SQLCMD client; fixed SELECT templates, hex-encoded Unicode rows.
No PowerShell, no credentials, no SQL modifications. SQL Server 2008 R2 target.
"""
import csv
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

SELECTION="REPLACE(LTRIM(RTRIM(v.identifier)),' ','') IN ('30788964AA','30774456AB','30667559AA','30759356AB','31327408A','30710733AC','31394163AA')"
HISTORY={'readouts','faults','freeze_frames','ecu_info','fault_details','freeze_frame_index','fault_flags','linked_frames','counter_schema','status_identifiers','fault_counters','status_schema'}

def wire_query(sql,columns):
    # Hex encoding avoids SQLCMD delimiter, newline, localization and NULL ambiguity.
    if not all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',c) for c in columns): raise ValueError('Invalid column aliases')
    fields=["ISNULL(CONVERT(varchar(max),CONVERT(varbinary(max),CONVERT(nvarchar(max),q.[%s]%s)),2),'~')"%(c,',126' if c=='captured_at' else '') for c in columns]
    return "SET NOCOUNT ON; SELECT 'XC90ROW|'+"+"+'|'+".join(fields)+"+'|END' AS xc90_wire FROM ("+sql+") AS q;\nGO\n"

def parse_rows(text,n):
    rows=[]
    for line in text.splitlines():
        line=line.strip()
        if not line or line=='xc90_wire' or re.fullmatch(r'-+',line): continue
        if not line.startswith('XC90ROW|') or not line.endswith('|END'): raise ValueError('Missing SQLCMD row framing')
        fields=line[len('XC90ROW|'):-len('|END')].split('|')
        if len(fields)!=n: raise ValueError('Unexpected SQLCMD output or wrapped row')
        row=[]
        for field in fields:
            if field=='~': row.append('');continue
            if not re.fullmatch(r'(?:[0-9A-Fa-f]{4})*',field): raise ValueError('Invalid SQLCMD hex text')
            row.append(bytes.fromhex(field).decode('utf-16-le'))
        rows.append(row)
    return rows

def run_query(exe,server,db,sql,columns):
    if db not in ('master','CarCom','DiagSwdlSession','servicerep_en-US','imagerepository','basedata'): raise ValueError('Unexpected database')
    with tempfile.TemporaryDirectory(prefix='xc90-sqlcmd-') as td:
        p=Path(td); query=p/'query.sql'; output=p/'result.txt'
        query.write_text(wire_query(sql,columns),encoding='ascii')
        cmd=[exe,'-S',server,'-E','-d',db,'-b','-r','1','-l','5','-t','90','-y','0','-w','65535','-u','-i',str(query),'-o',str(output)]
        result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
        if result.returncode: raise ValueError('sqlcmd exit %s: %s'%(result.returncode,result.stderr.decode('utf-8',errors='replace')[:1000]))
        if output.stat().st_size>64*1024*1024: raise ValueError('SQLCMD output too large')
        return parse_rows(output.read_text(encoding='utf-16'),len(columns))

def export(directory,server,variant_ids='',skip_history=False,runner=run_query,service_catalog=False):
    if not re.fullmatch(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',server,re.I): raise ValueError('Local SQL instance required')
    if variant_ids and not re.fullmatch(r'\d{1,9}(?:,\d{1,9}){0,49}',variant_ids): raise ValueError('Invalid variant IDs')
    exe=shutil.which('sqlcmd')
    if not exe: raise ValueError('sqlcmd not on PATH')
    directory=Path(directory); status=[]; selection=SELECTION
    if variant_ids: selection='('+selection+' OR v.id IN ('+variant_ids+'))'
    templates=json.loads(Path(__file__).with_name('sql_templates.json').read_text(encoding='utf-8'))
    where=None
    if skip_history: status.append(('history','skipped',0,'Requested by operator'))
    else:
        try:
            cohort=runner(exe,server,'DiagSwdlSession','SELECT TOP 100 Id FROM DtcReadout ORDER BY Id DESC',['Id'])
            ids=[str(int(r[0])) for r in cohort];where='r.Id IN ('+','.join(ids)+')' if ids else '1=0'
        except (OSError,ValueError,subprocess.SubprocessError) as exc: status.append(('history','error',0,str(exc)))
    for q in templates:
        name=q['name']
        if q.get('service') and not service_catalog: continue
        if name in HISTORY and where is None: continue
        sql=q['sql'].replace('$selection',selection).replace('$where',where or '1=0')
        try:
            rows=runner(exe,server,q['db'],sql,q['columns'])
            with (directory/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(q['columns']);w.writerows(rows)
            status.append((name,'ok',len(rows),''));print('%s : %d rows'%(name,len(rows)))
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            path=directory/(name+'.csv')
            if path.exists(): path.unlink()
            status.append((name,'error',0,str(exc)));print(name+' failed: '+str(exc))
    with (directory/'status.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(('dataset','status','rows','error'));w.writerows(status)
