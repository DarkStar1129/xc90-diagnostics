"""Read-only body-module candidate review from VIDA SQL exports and optional capture ZIPs.
Exact part/ID matches are candidates, never automatic selection or live permission.
"""
import argparse,csv,hashlib,io,json,re,zipfile
from collections import defaultdict
from pathlib import Path

BODY_NAMES={'central electronic module (d2)':'CEM','central electronic module (ggd)':'CEM','central electronic module (p1/p2 ggd)':'CEM','climate control unit':'CCM','combined instrument':'DIM','rear electronic module':'REM','upper electronic module':'UEM','driver door module':'DDM','passenger door module':'PDM','power seat module':'PSM','power seat module, left':'PSM','power seat module, right':'PSM','audio module':'AUD','integrated audio module (iam)':'IAM','airbag':'SRS','airbag (ggd)':'SRS','multimedia module':'MMM'}

def part(x):return re.sub(r'\s+','',str(x)).upper()
def candidates(data,lookups=()):
    catalog={r['variant_id']:r for r in data.get('variants',[]) if r.get('ecu_name','').casefold() in BODY_NAMES}
    configs=defaultdict(set)
    for c in data.get('body_configs',[]):
        if c.get('comm_address'):configs[c['variant_id']].add(c['comm_address'])
    evidence=defaultdict(set); problems=[]
    for e in data.get('ecu_info',[]):
        diag=part(e.get('diagnum',''));vid=e.get('variant_id','').strip();ecu=e.get('ecu','');workshop=e.get('workshop_id','')
        if not diag:continue
        hits=[v for v,r in catalog.items() if part(r['diagnum'])==diag]
        if vid and vid in hits:evidence[vid].add('History exact part + variant; ECU %s workshop %s (vehicle unverified)'%(ecu,workshop))
        elif vid and vid not in hits and (hits or ecu.upper() in set(BODY_NAMES.values())):problems.append('History conflict: %s diag %s variant %s workshop %s'%(ecu,e.get('diagnum'),vid,workshop))
        elif not vid:
            for v in hits:evidence[v].add('History exact part only; ECU %s workshop %s (vehicle unverified)'%(ecu,workshop))
    for diag,vid in lookups:
        vid=str(vid)
        if vid in catalog:
            if part(diag)==part(catalog[vid]['diagnum']):evidence[vid].add('VIDA logged exact lookup; module name from catalog, vehicle/session association unverified')
            else:problems.append('Logged lookup conflict: diag %s variant %s'%(diag,vid))
    rows=[]
    for vid,r in catalog.items():
        rows.append(dict(module=BODY_NAMES[r['ecu_name'].casefold()],variant_id=vid,diagnum=r['diagnum'],ecu_name=r['ecu_name'],addresses=', '.join(sorted(configs[vid])),state='Exact evidence candidate' if evidence[vid] else 'Catalog only',evidence=' | '.join(sorted(evidence[vid]))))
    return sorted(rows,key=lambda r:(r['state']!='Exact evidence candidate',r['module'],r['variant_id'])),sorted(set(problems))

def load_sql(path):
    # Use the normal archive validator so hashes and row counts are checked.
    from archive_check import inspect
    report=inspect(path)
    if report['kind']!='VIDA SQL research':raise ValueError('Expected VIDA research ZIP')
    with zipfile.ZipFile(path) as z:
        return {n[:-4]:list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'),newline=''))) for n in ('variants.csv','body_configs.csv','ecu_info.csv') if n in z.namelist()}

def capture_lookups(path):
    from capture_archive import latest_rows,reconstruct
    result=set()
    with zipfile.ZipFile(path) as z:
        for name,row in latest_rows(z).items():
            basename=re.split(r'[/\\]',name)[-1]
            if not re.fullmatch(r'(?:VIDA|XC90(?: \(-16\))?_\d{4}_\d+)\.log',basename,re.I):continue
            raw=reconstruct(z,row);text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
            for p,v in re.findall(r'general_GetEcuId, EcuId: ([0-9 A-Z]+), Result: (\d+)',text):result.add((' '.join(p.split()),v))
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('research',nargs='?');p.add_argument('--capture',action='append',default=[]);p.add_argument('--module',choices=sorted(set(BODY_NAMES.values())));p.add_argument('--output');a=p.parse_args()
    try:
        research=a.research or input('VIDA SQL research ZIP: ').strip().strip('"');data=load_sql(research);lookups=set()
        for path in a.capture:lookups.update(capture_lookups(path))
        rows,problems=candidates(data,lookups);rows=[r for r in rows if not a.module or r['module']==a.module];matched=[r for r in rows if r['state']=='Exact evidence candidate'];print('%d body catalog candidates; %d evidence-backed candidates'%(len(rows),len(matched)))
        for r in matched:print('{module} | {variant_id} | {diagnum} | {addresses} | {evidence}'.format(**r))
        for e in problems:print('REVIEW: '+e)
        if not matched:print('No exact body identity evidence. Catalog entries are not vehicle matches.')
        if a.output:
            with Path(a.output).open('x',encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['module','variant_id','diagnum','ecu_name','addresses','state','evidence']);writer.writeheader();writer.writerows(rows)
        print('Review module/part/vehicle association before passing selected IDs to --variant-ids. No variants auto-enabled.')
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,'Candidate review failed: %s\n'%e)
if __name__=='__main__':main()
