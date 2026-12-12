"""Offline import of Collector 0.4 VIDA SQL research bundles.
Definitions are untrusted data, never executable and never a live-read allowlist.
"""
import csv
import hashlib
import io
import json
import re
import sqlite3
import zipfile
from collections import defaultdict, Counter
from contextlib import closing
from pathlib import Path
from .knowledge import connect, seed, open_review, has_table

MAX_BYTES=64*1024*1024
REQUIRED={
 'databases':('name',), 'carcom_schema':('TABLE_NAME','COLUMN_NAME','DATA_TYPE'),
 'session_schema':('TABLE_NAME','COLUMN_NAME','DATA_TYPE'),
 'variants':('variant_id','diagnum','ecu_name'),
 'configs':('variant_id','config_id','comm_address','can_address','address_size'),
 'parameters':('variant_id','block_id','identifier','parenttype','bit_offset','bits','datatype','scaling','unit','name','minrange','maxrange'),
 'readouts':('readout_id','workshop_id','captured_at','ecu_type'),
 'faults':('fault_id','readout_id','ecu','hex_value','status','description','permanent_status','mileage_km'),
 'freeze_frames':('fault_id','readout_id','name','value'),
 'status':('dataset','status','rows','error'),
 'ecu_info':('ecu_info_id','workshop_id','ecu','diagnum','partnum','variant_id','ecu_address','ecu_status'),
 'enum_values':('variant_id','block_id','identifier','compare_value','operator','label'),
 'fault_details':('fault_id','readout_id','symptom_id','is_active','time_first_set','calculate_using_counters'),
 'body_configs':('variant_id','diagnum','ecu_name','config_id','comm_address','can_address','address_size'),
 'freeze_frame_index':('frame_id','fault_id','readout_id','parameter_id','block_id'),
 'config_details':('variant_id', 'config_id', 'bus_id', 'protocol_id', 'bus_rate', 'physical_address', 'functional_address', 'can_tx', 'can_rx', 'priority', 'gateway_config_id'),
 'parameter_layout':('variant_id', 'block_id', 'parent_block_id', 'identifier', 'sort_order', 'excluded', 'composite', 'freeze_frame_flag'),
 'fault_flags':('fault_id', 'readout_id', 'show_always', 'ok_if_intermittent', 'is_active', 'calculate_using_counters'),
 'linked_frames':('frame_id', 'fault_id', 'readout_id', 'parameter_id', 'block_id', 'name', 'value'),
 'counter_schema':('TABLE_NAME', 'COLUMN_NAME', 'DATA_TYPE'),
 'status_identifiers':('fault_id', 'readout_id', 'identifier', 'value'),
 'fault_counters':('fault_id', 'readout_id', 'counter_name', 'value'),
 'status_schema':('TABLE_NAME', 'COLUMN_NAME', 'DATA_TYPE'),
 'service_schema':('TABLE_NAME', 'COLUMN_NAME', 'DATA_TYPE'),
 'image_schema':('TABLE_NAME', 'COLUMN_NAME', 'DATA_TYPE'),
 'vehicle_models':('model_id', 'name'),
 'model_years':('year_id', 'name'),
 'document_catalog':('document_id', 'vcc_number', 'title', 'path'),
 'document_profiles':('document_id', 'model_id', 'year_id'),
 'document_count':('document_count',),
 'block_type_coverage':('variant_id', 'parent_type', 'child_type', 'rows_found'),
 'alternate_layouts':('variant_id', 'block_id', 'parent_block_id', 'parenttype', 'child_type', 'bit_offset', 'bits', 'datatype', 'name', 'sort_order', 'excluded', 'composite'),
 'profile_join_check':('linked_rows', 'matched_rows'),
 'basedata_profile_schema':('TABLE_NAME', 'COLUMN_NAME', 'DATA_TYPE'),
 'document_applicability_count':('row_count',),
 'profile_descriptions':('profile_id','engine_id','transmission_id','engine_desc','transmission_desc','market_desc','full_title'),
 'alternate_parameters':('variant_id','block_id','parent_block_id','identifier','parenttype','bit_offset','bits','datatype','scaling','unit','name','minrange','maxrange'),
 'document_applicability':('document_id', 'profile_id', 'model_id', 'year_id', 'engine_id', 'transmission_id', 'chassis_from', 'chassis_to', 'market_id'),

}

def load(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist(); names=[x.filename for x in infos]
        if len(names)!=len(set(names)) or len(names)>len(REQUIRED)+1 or sum(x.file_size for x in infos)>MAX_BYTES+1024*1024:
            raise ValueError('Duplicate entries or oversized research archive')
        if 'manifest.json' not in names or z.getinfo('manifest.json').file_size>1024*1024: raise ValueError('Missing or oversized manifest')
        manifest=json.loads(z.read('manifest.json'))
        if not isinstance(manifest,dict) or manifest.get('format')!='xc90-vida-research-1': raise ValueError('Not a VIDA research archive')
        hashes=manifest.get('files')
        if not isinstance(hashes,dict) or 'status.csv' not in hashes or set(names)!=set(hashes)|{'manifest.json'}: raise ValueError('Manifest/file mismatch')
        datasets={}
        for name,digest in hashes.items():
            key=name[:-4]
            if key not in REQUIRED or name!=key+'.csv': raise ValueError('Unexpected research entry')
            raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=digest: raise ValueError('SHA-256 mismatch: '+name)
            reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
            if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or not set(REQUIRED[key])<=set(reader.fieldnames): raise ValueError('Missing/duplicate columns: '+name)
            rows=[]
            for row in reader:
                if None in row or any(v is None for v in row.values()): raise ValueError('Malformed CSV: '+name)
                optional={'status_identifiers':('name','description'),'fault_counters':('text_id',)}.get(key,())
                rows.append({k:row[k] for k in REQUIRED[key]+tuple(k for k in optional if k in row)})
            datasets[key]=rows
        status={}
        for row in datasets['status']:
            key=row['dataset']; state=row['status']
            if key in status or key not in set(REQUIRED)-{'status'}|{'history'} or state not in ('ok','error','skipped') or not re.fullmatch(r'\d+',row['rows']): raise ValueError('Invalid export status')
            status[key]=row
            if state=='ok' and (key not in datasets or len(datasets[key])!=int(row['rows'])): raise ValueError('Row-count mismatch: '+key)
            if state!='ok' and key in datasets: raise ValueError('Unexpected data for failed dataset: '+key)
        if any(k not in status for k in datasets if k!='status'): raise ValueError('Dataset lacks status')
        digest=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
        return digest,manifest,datasets

def norm_part(v): return re.sub(r'\s+','',v).upper()

def norm_id(v):
    v=v.strip().upper()
    if v.startswith('0X'): v=v[2:]
    if not re.fullmatch(r'[0-9A-F]{1,4}',v): return None
    return int(v,16)

def request_id(request):
    # Only ordinary identifier read families already observed by research.py.
    if re.fullmatch(r'22[0-9A-F]{4}',request): return int(request[2:],16)
    if re.fullmatch(r'A6[0-9A-F]{4}01',request): return int(request[2:6],16)
    if re.fullmatch(r'A5[0-9A-F]{2}01',request): return int(request[2:4],16)
    if re.fullmatch(r'B9[0-9A-F]{2}',request): return int(request[2:],16)
    return None

def match(db,datasets, *, cancel=None):
    from .catalog_intelligence import check_cancel
    check_cancel(cancel)
    # Exact diagnostic identity must be observed in the SAME log snapshot.
    # Unknown body variants, different buses, and same-ID duplicates remain ambiguous.
    variants=defaultdict(set); configs=defaultdict(list); params=defaultdict(list)
    for v in datasets.get('variants',[]):
        check_cancel(cancel)
        variants[norm_part(v['diagnum'])].add(v['variant_id'])
    for c in datasets.get('configs',[]):
        check_cancel(cancel)
        configs[c['variant_id']].append(c)
    for p in datasets.get('parameters',[]):
        check_cancel(cancel)
        ident=norm_id(p['identifier'])
        if p['parenttype'].upper()=='REID' and ident is not None: params[(p['variant_id'],ident)].append(p)
    numeric_types={'int','smallint','tinyint','bigint','numeric','decimal'}
    numeric_address=any(r['TABLE_NAME'].lower()=='t121_config' and r['COLUMN_NAME'].lower()=='commaddress' and r['DATA_TYPE'].lower() in numeric_types for r in datasets.get('carcom_schema',[]))
    text_address=any(r['TABLE_NAME'].lower()=='t121_config' and r['COLUMN_NAME'].lower()=='commaddress' and r['DATA_TYPE'].lower() in ('varchar','nvarchar','char','nchar') for r in datasets.get('carcom_schema',[]))
    def address_matches(c,target):
        s=c['comm_address'].strip()
        try:
            if s.lower().startswith('0x'): return int(s,16)==int(target,16)
            if numeric_address and re.fullmatch(r'\d+',s): return int(s)==int(target,16)
            # Actual VIDA 2014D schema: varchar commAddress is hexadecimal.
            if text_address and re.fullmatch(r'[0-9A-Fa-f]{1,4}',s): return int(s,16)==int(target,16)
        except ValueError: pass
        return False
    results=[]
    for digest,raw in db.execute('SELECT digest,evidence FROM sessions ORDER BY started,digest'):
        check_cancel(cancel)
        data=json.loads(raw); identities=data.get('identities',{})
        for row in data['parameters']:
            check_cancel(cancel)
            target,request=row['ecu'],row['request']; ident=request_id(request)
            parts=identities.get(target,[])
            ids=set().union(*(variants.get(norm_part(p),set()) for p in parts)) if parts else set()
            candidate=[]
            if ident is not None:
                for vid in sorted(ids):
                    for p in params.get((vid,ident),[]): candidate.append((vid,p))
            scoped={v for v in ids if any(address_matches(c,target) for c in configs.get(v,[]))}
            # Multiple data fields per identifier are expected, not ambiguity by themselves.
            # Address and variant are only metadata corroboration, not proof of service/layout.
            chosen=[p for vid,p in candidate if vid in scoped]
            if len(parts)==1 and len(scoped)==1 and chosen:
                state='identity/address candidate'; definitions=chosen
            elif candidate: state='ambiguous metadata candidate'; definitions=[p for _,p in candidate]
            elif not parts: state='no same-target identity'; definitions=[]
            else: state='no matching exported definition'; definitions=[]
            results.append({'digest':digest,'module':row['module'],'target':target,'request':request,'state':state,'parts':parts,'definitions':definitions})
    return results

SCHEMA='''CREATE TABLE IF NOT EXISTS vida_db_imports(digest TEXT PRIMARY KEY, manifest TEXT NOT NULL, datasets TEXT NOT NULL);
'''

def ingest(path,db_path):
    digest,manifest,data=load(path)
    with closing(connect(db_path)) as db:
        seed(db)
        with db:
            db.execute(SCHEMA)
            cursor=db.execute('INSERT OR IGNORE INTO vida_db_imports VALUES(?,?,?)',(digest,json.dumps(manifest,ensure_ascii=True),json.dumps(data,ensure_ascii=True)))
        return bool(cursor.rowcount),render(db,manifest,data,match(db,data))

def render(db,manifest,data,matches):
    lines=['VIDA DATABASE INTELLIGENCE — OFFLINE / UNVERIFIED METADATA',
           'No database record enables a live diagnostic operation. Formulas are displayed as text here; use Definition audit for offline provisional decoding.',
           'History scope: '+str(manifest.get('history_scope','unknown; not vehicle verified')),
           'Fault records may belong to other vehicles. Raw status is not interpreted.', '', 'EXPORT STATUS']
    for r in data['status']: lines.append('{dataset}: {status} ({rows} rows) {error}'.format(**r))
    lines+=['','ECU VARIANT MATCHING (same-session identity, identifier and explicit address evidence)']
    counts=Counter(r['state'] for r in matches)
    for s,n in sorted(counts.items()): lines.append('%s: %d snapshot observations'%(s,n))
    for r in matches:
        lines.append('%s %s %s | %s | %s | %s'%(r['module'],r['target'],r['request'],r['state'],','.join(r['parts']),r['digest'][:12]))
        for d in r['definitions']:
            lines.append('  variant {variant_id} block {block_id}: {name} [{unit}] | offset {bit_offset} bits; length {bits}; {datatype}; formula {scaling}'.format(**d))
    lines+=['','EXPORTED DEFINITIONS BY VARIANT (metadata only)']
    vmap={r['variant_id']:r for r in data.get('variants',[])}
    for vid,n in sorted(Counter(r['variant_id'] for r in data.get('parameters',[])).items()):
        v=vmap.get(vid,{})
        lines.append('%s | %s | %s | %d fields'%(vid,v.get('diagnum','unknown'),v.get('ecu_name','unknown'),n))
    lines+=['','HISTORICAL ECU IDENTIFICATION (review before selecting variants; not current identity)']
    for r in data.get('ecu_info',[]):
        lines.append('{ecu} | diagnostic {diagnum} | part {partnum} | variant {variant_id} | raw address {ecu_address} | workshop {workshop_id} | status {ecu_status}'.format(**r))
    if not data.get('ecu_info'): lines.append('No ECU history metadata in this import (optional 0.4.1 dataset).')
    from .body_variants import candidates
    body, conflicts = candidates(data)
    lines.append('Body variant catalog candidates: %d (not vehicle-confirmed)' % len(body))
    for b in body:
        if b['state'] == 'Exact evidence candidate':
            lines.append('  {module} | variant {variant_id} | {diagnum} | {evidence}'.format(**b))
    for warning in conflicts: lines.append('  REVIEW: '+warning)
    lines.append('Freeze-frame index rows: %d (raw linkage metadata)' % len(data.get('freeze_frame_index',[])))
    lines.append('Enumerated value rows: %d (raw labels/operators; search metadata to review)'%len(data.get('enum_values',[])))
    lines+=['','EXPORTED FAULT HISTORY (unverified vehicle association)']
    readouts={r['readout_id']:r for r in data.get('readouts',[])}
    freezes=defaultdict(list)
    for f in data.get('freeze_frames',[]): freezes[(f['readout_id'],f['fault_id'])].append(f)
    faultgroups=defaultdict(list)
    for f in data.get('faults',[]): faultgroups[f['readout_id']].append(f)
    for rid in sorted(set(readouts)|set(faultgroups),key=lambda x:(len(x),x)):
        lines.append('Readout %s | %s | %d exported fault rows'%(rid,readouts.get(rid,{}).get('captured_at','timestamp unavailable'),len(faultgroups[rid])))
        for f in faultgroups[rid]:
            lines.append('  {ecu} {hex_value} | {description} | raw status={status}; permanent={permanent_status}; km={mileage_km}'.format(**f))
            for fr in freezes.get((rid,f['fault_id']),[]):
                from .definition_engine import freeze_warning
                lines.append('    {name}: {value}'.format(**fr)+freeze_warning(fr))
            for extra in data.get('fault_details',[]):
                if (extra['readout_id'],extra['fault_id'])==(rid,f['fault_id']): lines.append('    Extra raw status: '+str(extra))
    orphans=sum(len(v) for k,v in freezes.items() if not any(f['fault_id']==k[1] for f in faultgroups.get(k[0],[])))
    if orphans: lines.append('Unlinked freeze-frame rows retained in raw import: %d'%orphans)
    return '\n'.join(lines)+'\n'

def library(path, *, cancel=None):
    from .catalog_intelligence import check_cancel
    check_cancel(cancel)
    if not Path(path).exists():return 'No VIDA SQL research imports. Import a research ZIP first.\n'
    with closing(open_review(path)) as db:
        if not has_table(db,'vida_db_imports'):return 'No VIDA SQL research imports. Import a research ZIP first.\n'
        rows=db.execute('SELECT digest,manifest,datasets FROM vida_db_imports ORDER BY rowid').fetchall()
        if not rows: return 'No VIDA SQL research imports. Run Collector 0.4.0 START_VIDA_RESEARCH.bat first.\n'
        sections=[]
        for digest,m,d in rows:
            check_cancel(cancel)
            data=json.loads(d); sections.append('IMPORT '+digest+'\n'+render(db,json.loads(m),data,match(db,data,cancel=cancel)))
        return '\n'.join(sections)


def search(path,query, *, cancel=None):
    """Search the local SQL exports, including variants without any captured identity."""
    from .catalog_intelligence import check_cancel
    check_cancel(cancel)
    query=query.strip().casefold()
    if not query or len(query)>200: raise ValueError('Enter a search term of 1–200 characters')
    lines=['VIDA SQL METADATA SEARCH — OFFLINE / UNVERIFIED', 'Search: '+query, 'At most 300 matching rows; formulas are inert text.','']
    count=0
    if not Path(path).exists():return '\n'.join(lines+['0 matching rows'])+'\n'
    with closing(open_review(path)) as db:
        if not has_table(db,'vida_db_imports'):return '\n'.join(lines+['0 matching rows'])+'\n'
        for digest,raw in db.execute('SELECT digest,datasets FROM vida_db_imports ORDER BY rowid DESC'):
            check_cancel(cancel)
            data=json.loads(raw); variants={v['variant_id']:v for v in data.get('variants',[])}
            for k in ('variants','configs','parameters','enum_values','ecu_info','body_configs','config_details','parameter_layout','counter_schema'):
                for r in data.get(k,[]):
                    check_cancel(cancel)
                    v=variants.get(r.get('variant_id',''),{}); values=' | '.join(str(x) for x in r.values())
                    context=' '.join(v.values())
                    if query not in (values+' '+context).casefold(): continue
                    lines.append('%s | %s | %s | %s'%(digest[:12],k,context,values));count+=1
                    if count>=300: return '\n'.join(lines+['Result limit reached; refine search.'])+'\n'
    return '\n'.join(lines+['%d matching rows'%count])+'\n'
