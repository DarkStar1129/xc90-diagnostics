"""Offline capture/SQL archive preflight; no extraction, network, or vehicle commands."""
import argparse,csv,hashlib,io,json,re,zipfile
from pathlib import Path
from capture_archive import latest_rows,reconstruct,read_member,MAX_TOTAL
from vida_research import DATASETS,MAX_BYTES,coverage


def inspect(path):
    notes=[];errors=[]
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or len(names)>15000 or sum(i.file_size for i in infos)>MAX_TOTAL:
            raise ValueError('Duplicate names or archive exceeds safety limits')
        if z.testzip(): raise ValueError('ZIP CRC check failed')
        if 'manifest.json' in names:
            m=json.loads(read_member(z,'manifest.json',1024*1024));h=m.get('files',{})
            if m.get('format')!='xc90-vida-research-1' or not isinstance(h,dict) or set(names)!=set(h)|{'manifest.json'} or 'status.csv' not in h or sum(i.file_size for i in infos)>MAX_BYTES+1024*1024:raise ValueError('Invalid research manifest')
            counts={}; selected_data={}
            for name,digest in h.items():
                if name not in {k+'.csv' for k in DATASETS}:raise ValueError('Unexpected SQL dataset')
                raw=read_member(z,name,MAX_BYTES)
                if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Dataset digest mismatch: '+name)
                reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''));records=list(reader)
                if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or any(None in r or any(v is None for v in r.values()) for r in records):raise ValueError('Malformed CSV: '+name)
                counts[name[:-4]]=len(records)
                if name[:-4] in ('variants','configs','parameters','document_catalog','document_count','document_applicability','document_applicability_count','profile_descriptions'):selected_data[name[:-4]]=records
                if name=='status.csv': statuses=records
            seen=set();ok=0
            for row in statuses:
                k=row['dataset'];s=row['status'];n=int(row['rows'])
                if k in seen or k not in set(DATASETS)-{'status'}|{'history'} or s not in ('ok','error','skipped') or n<0:raise ValueError('Invalid SQL status')
                seen.add(k);notes.append('%s: %s (%d rows)'%(k,s,n))
                if s=='ok':
                    if counts.get(k)!=n:raise ValueError('Row-count mismatch: '+k)
                    ok+=1
                elif k in counts:raise ValueError('Unexpected dataset for failed/skipped query: '+k)
                if s=='error':errors.append(k+': '+row.get('error','')[:500])
            if set(counts)-{'status'}-seen:raise ValueError('Dataset missing status')
            if not ok:errors.append('No successful datasets; archive is diagnostic evidence only.')
            for key in ('variants','configs','parameters'):
                if not counts.get(key):notes.append('WARNING: no '+key+' rows')
            for row in coverage(selected_data,str(m.get('variant_ids') or '')):
                notes.append('Selected variant {variant_id}: {name}; {parameters} definition rows; {configs} configs (research only)'.format(**row))
                if not row['parameters'] or not row['configs']: notes.append('WARNING: selected variant '+row['variant_id']+' has incomplete definition/config coverage')
            if m.get('service_catalog_requested'):
                docs={r['document_id'] for r in selected_data.get('document_catalog',[])}
                apps=selected_data.get('document_applicability',[]); covered={r['document_id'] for r in apps}
                for name,col,actual in [('document_count','document_count',len(docs)),('document_applicability_count','row_count',len(apps))]:
                    rows=selected_data.get(name,[])
                    if len(rows)==1:
                        expected=int(rows[0][col]);notes.append('%s: %d exported / %d expected'%(name,actual,expected))
                        if actual!=expected:errors.append(name+': export coverage differs from database count')
                    else:notes.append('WARNING: '+name+' not available for independent coverage check')
                if docs-covered:errors.append('%d catalog documents without exported applicability rows'%len(docs-covered))
                if covered-docs:errors.append('%d applicability document IDs outside catalog'%len(covered-docs))
                if 'profile_descriptions' in selected_data:
                    descriptions={r['profile_id'] for r in selected_data['profile_descriptions'] if r.get('full_title') or r.get('engine_desc') or r.get('transmission_desc')}
                    notes.append('%d profile IDs without exported descriptions'%len({r['profile_id'] for r in apps}-descriptions))
            return dict(kind='VIDA SQL research',verified=True,complete=not errors,notes=notes,errors=errors)
        rows=latest_rows(z);session=json.loads(read_member(z,'session.json',1024*1024));context=session.get('test_context',{});app=context.get('application','unknown');notes.append('Application: '+str(app));notes.append('Latest source files: %d'%len(rows));suffixes=set();driver=False;vida=False
        for source,row in sorted(rows.items()):
            raw=reconstruct(z,row);name=re.split(r'[/\\]',source)[-1];notes.append('%s: %d bytes, hash OK'%(name,len(raw)))
            if re.fullmatch(r'XC90-\d{8}-\d{6}\.(json|csv)',name,re.I):suffixes.add(Path(name).suffix.lower())
            if re.match(r'MonProJLR_',name,re.I):driver=True
            if re.fullmatch(r'XC90(?: \(-16\))?_\d{4}_\d+\.log',name,re.I):
                vida=True
                text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
                if 'Starting new logsession:' not in text:errors.append(name+': headerless; possibly incomplete')
            if row.get('tail_only') or row.get('changed_during_read'):errors.append(name+': partial/unstable snapshot')
        if 'summary.json' not in names:errors.append('Session not finalized (summary.json missing)')
        else:
            s=json.loads(read_member(z,'summary.json',4*1024*1024));notes.append('Checkpoints: '+str(s.get('checkpoints','unknown')))
            if s.get('errors'):errors.append('Collector reported %s capture errors'%s['errors'])
            for warning in s.get('capture_warnings',[]):errors.append(str(warning))
        if str(app).lower()=='workbench':
            for ext in sorted({'.json','.csv'}-suffixes):errors.append('Missing Workbench '+ext+' export; attach separately')
        if str(app).lower()=='vida' and not vida:errors.append('Missing vehicle-specific VIDA log')
        if not driver:errors.append('No recognized MonProJLR driver log; attach separately if available')
        if session.get('archive_format') == 2 and 'summary.json' in names:
            from archive_verify import verify_archive
            historical = verify_archive(path)
            notes.append('Historical SHA-256 verification: %d payloads; %d capture records.' % (historical['payloads_verified'], historical['capture_records_verified']))
            if historical['partial_or_unstable_records']: errors.append('Historical partial/unstable records: %d' % historical['partial_or_unstable_records'])
            for ext in historical['missing_workbench_exports']:
                errors.append('Missing Workbench '+ext+' export; attach separately')
        else:
            notes.append('CRC verified for all members; SHA-256 verified for latest snapshots only. Historical verification unavailable for legacy or unfinished capture.')
        return dict(kind='Live capture',verified=True,complete=not errors,notes=notes,errors=list(dict.fromkeys(errors)))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',nargs='?',type=Path);a=p.parse_args()
    path=a.archive or Path(input('Archive path (ZIP): ').strip().strip('"'))
    try:r=inspect(path)
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,csv.Error) as e:p.exit(2,'Archive check failed: %s\n'%e)
    print(r['kind']+' | integrity verified | '+('no reported gaps' if r['complete'] else 'review warnings'))
    for line in r['notes']:print(line)
    for line in r['errors']:print('WARNING: '+line)
    print('Review raw logs/history for private information before sharing. A successful check is not proof of full capture.')
    if not r['complete']:p.exit(1)

if __name__=='__main__':main()
