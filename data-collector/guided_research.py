"""Targeted local service-title search and offline guided measurement worksheet.
No J2534, no new live requests, no service content or image retrieval.
"""
import argparse,csv,hashlib,json,os,re,shutil,zipfile,math,datetime
from pathlib import Path
from collections import defaultdict
from sqlcmd_backend import run_query
from archive_check import inspect
from research_coverage import read_sql

MODULES=('ECM','TCM','DEM','CCM','REM','BCM','SAS','PDM','IAM','ICM','DIM','UEM','SRS','PSM','DDM','AUD','MMM')

def search_sql(term,profile_id=None):
    if not 2<=len(term.strip())<=100 or any(ord(c)<32 for c in term):raise ValueError('Enter a title keyword of 2–100 characters')
    q=next(q for q in json.loads(Path(__file__).with_name('sql_templates.json').read_text()) if q['name']=='document_catalog')
    # UTF-16LE hex literal; no interpolation of user-provided SQL syntax or wildcard pattern.
    literal='CONVERT(nvarchar(200),0x'+term.strip().encode('utf-16-le').hex()+')'
    sql=q['sql'].replace('TOP 20000','TOP 501').replace(' ORDER BY document_id',' AND CHARINDEX('+literal+',d.title)>0 ORDER BY document_id')
    if profile_id:
        from profile_filter import PROFILE_ID
        if not PROFILE_ID.fullmatch(profile_id):raise ValueError('Invalid exact profile ID')
        sql=sql.replace(' ORDER BY document_id'," AND UPPER(dp.profileId)='"+profile_id.upper()+"' ORDER BY document_id")
    return sql,q['columns']

def worksheet(data,module,workshop):
    if module not in MODULES or not re.fullmatch(r'\d{1,12}',workshop):raise ValueError('Choose a module and explicit historical workshop ID')
    part=lambda p:re.sub(r'\s+','',p).upper()
    ids=[r for r in data.get('ecu_info',[]) if r['ecu']==module and r['workshop_id']==workshop and r['diagnum'].strip() and part(r['diagnum'])==part(r['variant_id'])]
    if len(ids)!=1:raise ValueError('No unique exact historical ECU identity; review VIDA identification first')
    hits={r['variant_id'] for r in data.get('variants',[]) if part(r['diagnum'])==part(ids[0]['diagnum'])}
    if len(hits)!=1:raise ValueError('No unique catalog association')
    vid=next(iter(hits)); rows=[];seen=set()
    for r in data.get('parameters',[]):
        name=r['name'].strip();unit=r['unit'].strip()
        if r['variant_id']!=vid or r['parenttype']!='REID' or not name or not unit or re.search(r'key|immobili|security|password|pin code|crash|activation|programming',name,re.I):continue
        k=(name,unit)
        if k in seen:continue
        seen.add(k);rows.append(dict(module=module,variant_id=vid,workshop_id=workshop,measurement=name,unit=unit,vida_value='',observed_at='',conditions='',notes=''))
    return rows[:30]

def write_csv(path,columns,rows):
    with Path(path).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(rows)

def verify_worksheet(path):
    columns=['module','variant_id','workshop_id','measurement','unit','vida_value','observed_at','conditions','notes']
    if Path(path).stat().st_size>1024*1024:raise ValueError('Worksheet exceeds 1 MiB')
    result={'complete':0,'blank':0,'invalid':[],'note':'Format check only; does not prove sample identity or validate decoding.'};seen=set()
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=columns:raise ValueError('Unexpected worksheet columns')
        for i,r in enumerate(reader,2):
            if i>1001:raise ValueError('Worksheet exceeds 1000 rows')
            try:
                if None in r or any(v is None for v in r.values()):raise ValueError('Malformed row')
                k=tuple(r[c] for c in columns[:5])
                if k in seen:raise ValueError('Duplicate measurement')
                seen.add(k)
                if r['module'] not in MODULES or not re.fullmatch(r'\d{1,12}',r['workshop_id']) or not re.fullmatch(r'\d{1,9}',r['variant_id']) or not r['measurement'].strip() or not r['unit'].strip():raise ValueError('Invalid identity or unit')
                if not r['vida_value'].strip():result['blank']+=1;continue
                if not math.isfinite(float(r['vida_value'])):raise ValueError('Nonfinite value')
                datetime.datetime.fromisoformat(r['observed_at'].replace('Z','+00:00'))
                if 'T' not in r['observed_at'] or not r['conditions'].strip():raise ValueError('Timestamp and conditions required')
                result['complete']+=1
            except (ValueError,TypeError) as e:result['invalid'].append({'row':i,'error':str(e)})
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--search');g.add_argument('--archive');g.add_argument('--verify-worksheet');p.add_argument('--profile-id');p.add_argument('--server',default=r'.\VIDA');p.add_argument('--module',choices=MODULES,default='CCM');p.add_argument('--workshop',default='');p.add_argument('--output');a=p.parse_args()
    try:
        if a.verify_worksheet:
            report=verify_worksheet(a.verify_worksheet);print(json.dumps(report,indent=2));return 2 if report['invalid'] else 0
        if not a.output:raise ValueError('New output file required')
        if Path(a.output).exists():raise ValueError('Output already exists')
        if a.search is not None:
            if os.name!='nt' or not re.fullmatch(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',a.server,re.I):raise ValueError('Use the local Windows VIDA installation')
            exe=shutil.which('sqlcmd')
            if not exe:raise ValueError('SQLCMD not available')
            q,cols=search_sql(a.search,a.profile_id);result=run_query(exe,a.server,'servicerep_en-US',q,cols);write_csv(a.output,cols,[dict(zip(cols,r)) for r in result[:500]])
            print('%d title rows exported%s; model/year only, not exact applicability.'%(min(len(result),500),' (more results exist; refine search)' if len(result)>500 else ''))
        else:
            if inspect(a.archive)['kind']!='VIDA SQL research':raise ValueError('Expected SQL research ZIP')
            with zipfile.ZipFile(a.archive) as z:data=read_sql(z)
            rows=worksheet(data,a.module,a.workshop);cols=['module','variant_id','workshop_id','measurement','unit','vida_value','observed_at','conditions','notes'];write_csv(a.output,cols,rows)
            print('%d candidate comparison rows. Use existing VIDA read-only display only, stationary in safe conditions; skip unavailable fields. Do not run actuators or change programming. Match units, time and conditions; no live approval.'%len(rows))
        print('Private output: '+a.output)
    except (ValueError,OSError,KeyError,zipfile.BadZipFile) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':raise SystemExit(main())
