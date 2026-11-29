"""Compare private research archives offline. Aggregate mode excludes raw records, paths and IDs."""
import argparse, csv, hashlib, io, json, re, zipfile
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from archive_check import inspect
from capture_archive import latest_rows, read_member, MAX_TOTAL
from vida_research import coverage
from body_variants import candidates, capture_lookups, part
from document_extract import check_bundle

MAX_ARCHIVES=16

def hash_file(path):
    if Path(path).stat().st_size>MAX_TOTAL:raise ValueError('Archive exceeds file size limit')
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def read_sql(z):
    return {n[:-4]:list(csv.DictReader(io.StringIO(z.read(n).decode('utf-8-sig'),newline=''))) for n in z.namelist() if n.endswith('.csv')}

def identify(path):
    with zipfile.ZipFile(path) as z:
        if 'manifest.json' in z.namelist():
            return json.loads(read_member(z,'manifest.json',1024*1024)).get('format')
    return 'capture'

def load_evidence(path):
    if Path(path).stat().st_size>16*1024*1024:raise ValueError('Evidence JSON exceeds limit')
    d=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(d,dict) or not isinstance(d.get('parameters'),list) or not isinstance(d.get('identities'),dict):raise ValueError('Expected Workbench VIDA research evidence JSON, not a live report')
    if len(d['parameters'])>10000:raise ValueError('Too many observation rows')
    return d

def observed_coverage(data,evidence):
    """Only exact same-snapshot identity + address + REID. No promotion to live."""
    ids=defaultdict(set); configs=defaultdict(set); params=defaultdict(set)
    for r in data.get('variants',[]):ids[part(r['diagnum'])].add(r['variant_id'])
    types={r['DATA_TYPE'].lower() for r in data.get('carcom_schema',[]) if r['TABLE_NAME'].lower()=='t121_config' and r['COLUMN_NAME'].lower()=='commaddress'}
    for r in data.get('configs',[]):
        a=r['comm_address'].strip()
        if a.lower().startswith('0x'): base=16
        elif types & {'int','smallint','tinyint','bigint','numeric','decimal'} and re.fullmatch(r'\d+',a):base=10
        elif types & {'varchar','nvarchar','char','nchar'} and re.fullmatch(r'[0-9A-Fa-f]{1,4}',a):base=16
        else:continue
        try:configs[r['variant_id']].add('%02X'%int(a,base))
        except ValueError:continue
    for r in data.get('parameters',[]):
        if r['parenttype'].upper()=='REID':params[r['variant_id']].add(re.sub('^0X','',r['identifier'].upper()).zfill(4))
    results=[]
    for e in evidence:
        groups=defaultdict(Counter);missing=[];seen=set()
        for r in e['parameters']:
            module,target,request=(r[k] for k in ('module','ecu','request'))
            key=(module,target,request)
            if key in seen:continue
            seen.add(key);g=groups[module];g['observed']+=1
            ident=next((m for p in (r'22([0-9A-F]{4})',r'A6([0-9A-F]{4})01',r'A5([0-9A-F]{2})01',r'B9([0-9A-F]{2})') for m in [re.fullmatch(p,request.upper())] if m),None)
            if not ident:g['unsupported_request_shape']+=1;continue
            parts=e['identities'].get(target,[])
            if not parts:g['no_same_snapshot_identity']+=1;continue
            vids={v for p in parts for v in ids[part(p)] if target.upper().zfill(2) in configs[v]}
            if len(parts)!=1 or len(vids)!=1:g['identity_or_address_unresolved']+=1;continue
            v=next(iter(vids))
            if ident[1].zfill(4) in params[v]:g['metadata_matched']+=1
            else:g['definition_not_exported']+=1;missing.append({'module':module,'variant_id':v,'identifier':ident[1]})
        results.append({'modules':dict(groups),'missing_definitions':missing,'partial':bool(e.get('partial'))})
    return results

def analyze(paths,evidence=(),aggregate=False):
    if not 1<=len(paths)<=MAX_ARCHIVES:raise ValueError('Select 1–16 archives')
    reports=[];unique={};sql=[];captures=[];lookup=set();issues=0
    for idx,p in enumerate(paths,1):
        r={'archive':idx}
        if not aggregate:r['file']=str(p)
        try:
            digest=hash_file(p)
            if digest in unique:r.update(kind='duplicate archive',duplicate_of=unique[digest]);reports.append(r);continue
            fmt=identify(p)
            if fmt=='xc90-service-documents-1':
                v=check_bundle(p);r.update(kind='service documents',verified=True,complete=v['complete'],successful_items=v['successful_items'],failed_items=v['failed_items']);
                if not aggregate:
                    with zipfile.ZipFile(p) as z:r['items']=[{k:i.get(k) for k in ('kind','reference','status')} for i in json.loads(z.read('manifest.json'))['items']]
            else:
                v=inspect(p);r.update(kind=v['kind'],verified=True,complete=v['complete'],warning_count=len(v['errors']))
                if not aggregate:r['warnings']=v['errors'];r['notes']=v['notes']
                with zipfile.ZipFile(p) as z:
                    if fmt=='xc90-vida-research-1':
                        d=read_sql(z);m=json.loads(z.read('manifest.json'));s={x['dataset']:{'status':x['status'],'rows':int(x['rows'])} for x in d['status']};c=coverage(d,str(m.get('variant_ids') or ''));r['queries']=s;r['selected_variant_count']=len(c);r['variants_missing_parameters']=sum(not x['parameters'] for x in c);r['variants_missing_configs']=sum(not x['configs'] for x in c);r['complete']=r['complete'] and not(r['variants_missing_parameters'] or r['variants_missing_configs']);sql.append((idx,d,r))
                        if not aggregate:r['variant_coverage']=c
                    else:
                        rows=latest_rows(z);full={x['sha256'] for x in rows.values()};chunks={n.split('/')[1] for x in rows.values() for n in (x.get('archive_parts') or [x.get('archive_path')]) if n and n.startswith('evidence/')};captures.append((idx,full,chunks));r['latest_files']=len(rows)
                if fmt=='capture':lookup.update(capture_lookups(p))
            unique[digest]=idx
        except (OSError,ValueError,KeyError,TypeError,IndexError,zipfile.BadZipFile,csv.Error) as exc:
            r.update(kind='invalid',verified=False,complete=False)
            if not aggregate:r['error']=str(exc)[:500]
        if not r.get('complete'):issues+=1
        reports.append(r)
    overlap=[]
    for (a,fa,ca),(b,fb,cb) in combinations(captures,2):
        if fa&fb or ca&cb:overlap.append({'archives':[a,b],'identical_latest_contents':len(fa&fb),'shared_content_chunks':len(ca&cb)})
    for idx,data,r in sql:
        rows,problems=candidates(data,lookup);matched=[x for x in rows if x['state']=='Exact evidence candidate'];r['body_candidate_count']=len(matched);r['identity_conflicts']=len(problems)
        oc=observed_coverage(data,evidence)
        if aggregate:
            totals=Counter()
            for s in oc:
                for c in s['modules'].values():totals.update(c)
            r['observation_counts']=dict(totals)
        else:
            r['body_candidates']=matched;r['identity_conflict_details']=problems;r['observed_coverage']=oc
            exported={x['variant_id'] for x in data.get('parameters',[])};r['candidate_extraction_targets']=[x['variant_id'] for x in matched if x['variant_id'] not in exported]
    comparisons=[]
    for (a,da,ra),(b,db,rb) in combinations(sql,2):
        qa,qb=ra['queries'],rb['queries'];changed=[k for k in sorted(set(qa)|set(qb)) if qa.get(k)!=qb.get(k)]
        comparisons.append({'archives':[a,b],'changed_dataset_count':len(changed),**({} if aggregate else {'changed_datasets':changed})})
    return {'format':'xc90-coverage-1','aggregate_only':aggregate,'archives':reports,'archives_with_gaps_or_errors':issues,'capture_overlap':overlap,'sql_comparisons':comparisons,'notes':['Shared file/chunk hashes indicate duplicate content, not proof of independent or identical sessions. Never add response counts across overlapping captures.','Body variants and observation matches are research candidates only. No automatic vehicle association or live permissions.','Aggregate reports omit raw records, paths, fault descriptions and identifiers; not a sanitized source archive.' ]}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archives',nargs='*',type=Path);p.add_argument('--evidence',action='append',default=[],type=Path);p.add_argument('--aggregate',action='store_true');p.add_argument('--output',type=Path);a=p.parse_args()
    try:
        paths=a.archives or [Path(input('Private archive path: ').strip().strip('"'))]
        if len(a.evidence)>8:raise ValueError('At most eight observation JSON files')
        r=analyze(paths,[load_evidence(x) for x in a.evidence],a.aggregate)
        if a.output:
            with a.output.open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,ensure_ascii=True)
        print(json.dumps(r,indent=2,ensure_ascii=True));return 1 if r['archives_with_gaps_or_errors'] else 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,'Coverage review failed: %s\n'%e)
if __name__=='__main__':raise SystemExit(main())
