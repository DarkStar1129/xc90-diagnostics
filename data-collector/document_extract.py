"""Targeted, local SQLCMD service-document export. No database or vehicle writes."""
import argparse, datetime, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
from sqlcmd_backend import run_query

FORMAT='xc90-service-documents-1'
MAX_ITEM=2*1024*1024
MAX_TOTAL=16*1024*1024
CHUNK=4096
VCC=re.compile(r'VCC-[A-Za-z0-9-]{1,48}',re.I)
GRAPHIC=re.compile(r'0900c8af[0-9a-f]{8}',re.I)
LOCAL=re.compile(r'(?:\.|localhost|\(local\))(?:\\[A-Za-z0-9_]+)?',re.I)
DIGITS='(SELECT 0 AS n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL SELECT 8 UNION ALL SELECT 9)'
NUMBERS='(SELECT a.n+10*b.n+100*c.n AS n FROM '+DIGITS+' a CROSS JOIN '+DIGITS+' b CROSS JOIN '+DIGITS+' c)'
PROFILE="EXISTS (SELECT 1 FROM DocumentProfile dp JOIN basedata.dbo.VehicleProfile vp ON vp.Id COLLATE DATABASE_DEFAULT=dp.profileId COLLATE DATABASE_DEFAULT JOIN basedata.dbo.VehicleModel m ON m.Id=vp.fkVehicleModel JOIN basedata.dbo.ModelYear y ON y.Id=vp.fkModelYear WHERE dp.fkDocument=d.Id AND UPPER(LTRIM(RTRIM(m.Description)))='XC90' AND LTRIM(RTRIM(y.Description))='2007')"

def fetch_blob(query,table,field,where,length):
    if not 0<length<=MAX_ITEM: raise ValueError('Binary size outside supported range')
    sql=("SELECT n.n AS chunk_index, CONVERT(varchar(max),SUBSTRING(CONVERT(varbinary(max),"+field+"),n.n*4096+1,4096),2) AS chunk_hex FROM "+table+" CROSS JOIN "+NUMBERS+" n WHERE "+where+" AND DATALENGTH("+field+")="+str(length)+" AND n.n*4096<"+str(length))
    chunks={}
    for idx,h in query(sql,['chunk_index','chunk_hex']):
        i=int(idx)
        if i in chunks or not 0<=i<(length+CHUNK-1)//CHUNK: raise ValueError('Duplicate or invalid chunk index')
        expected=min(CHUNK,length-i*CHUNK)
        if len(h)!=expected*2 or not re.fullmatch('[0-9a-fA-F]+',h): raise ValueError('Invalid chunk length or hex')
        chunks[i]=bytes.fromhex(h)
    if len(chunks)!=(length+CHUNK-1)//CHUNK: raise ValueError('Missing binary chunks')
    return b''.join(chunks[i] for i in range(len(chunks)))

def collect(server,refs,graphics,output,runner=run_query,exe=None,profile_id=None):
    if profile_id is not None and not re.fullmatch(r'[0-9A-Fa-f]{16}',profile_id):raise ValueError('Invalid profile ID')
    if not LOCAL.fullmatch(server): raise ValueError('Local SQL instance required')
    if not refs and not graphics: raise ValueError('Specify at least one exact VCC or graphic ID')
    if len(refs)+len(graphics)>12 or any(not VCC.fullmatch(x) for x in refs) or any(not GRAPHIC.fullmatch(x) for x in graphics): raise ValueError('Invalid IDs or more than 12 targets')
    exe=exe or shutil.which('sqlcmd')
    if not exe: raise ValueError('SQLCMD not found on PATH; use the existing VIDA SQLCMD installation')
    if Path(output).exists(): raise FileExistsError(str(output))
    items=[]; files={}; total=0
    for kind,ids in [('document',refs),('graphic',graphics)]:
        for ref in dict.fromkeys(x.upper() for x in ids):
            entry={'kind':kind,'reference':ref,'status':'error'}
            try:
                if kind=='document':
                    db='servicerep_en-US'; table='Document d';field='d.XmlContent';where="UPPER(d.vccNumber)='"+ref+"' AND "+PROFILE
                    if profile_id:where+=" AND EXISTS (SELECT 1 FROM DocumentProfile pp WHERE pp.fkDocument=d.Id AND UPPER(pp.profileId)='"+profile_id.upper()+"')"
                    cols=['document_id','vcc_number','title','path','size_bytes']
                    sql='SELECT TOP 2 CONVERT(nvarchar(128),d.Id) AS document_id,d.vccNumber AS vcc_number,d.title AS title,d.path AS path,DATALENGTH('+field+') AS size_bytes FROM '+table+' WHERE '+where
                else:
                    db='imagerepository';table='dbo.LocalizedGraphics g';field='g.imageData';where="UPPER(CONVERT(nvarchar(128),g.fkGraphic))='"+ref+"'"
                    cols=['size_bytes'];sql='SELECT TOP 2 DATALENGTH('+field+') AS size_bytes FROM '+table+' WHERE '+where
                query=lambda sql,columns:runner(exe,server,db,sql,columns)
                rows=query(sql,cols)
                if len(rows)!=1: raise ValueError('Expected exactly one matching row; found %d (limit 2)'%len(rows))
                meta=dict(zip(cols,rows[0])); size=int(meta.pop('size_bytes'))
                if kind=='document' and meta['vcc_number'].upper()!=ref: raise ValueError('Unexpected document reference')
                if total+size>MAX_TOTAL: raise ValueError('Total binary export limit exceeded')
                blob=fetch_blob(query,table,field,where,size)
                if kind=='graphic' and not blob.startswith((b'GIF87a',b'GIF89a',b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')): raise ValueError('Unrecognized graphic format')
                name='%s-%02d.bin'%(kind,len(items)); files[name]=blob;total+=len(blob)
                entry.update(meta);entry.update(status='ok',member=name,sha256=hashlib.sha256(blob).hexdigest(),size=len(blob),applicability=('Exact profile membership '+profile_id if profile_id else 'XC90 2007 model/year only') if kind=='document' else 'explicit graphic ID; association unverified')
            except (OSError,ValueError,TypeError,IndexError,RuntimeError, subprocess.SubprocessError) as exc:
                entry['error']=str(exc)[:1000]
            items.append(entry); print('%s %s: %s'%(kind,ref,entry['status']))
    manifest={'format':FORMAT,'collector_version':'0.6.0','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'items':items}
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest,ensure_ascii=True,indent=2))
        for name,blob in files.items():z.writestr(name,blob)
    with zipfile.ZipFile(output) as z:
        if z.testzip() or any(z.read(n)!=b for n,b in files.items()):raise IOError('Archive verification failed')
    return manifest

def check_bundle(path):
    """Offline integrity only; never render or decompress nested document content."""
    with zipfile.ZipFile(path) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        if len(names)>13 or len(names)!=len(set(names)) or 'manifest.json' not in names or sum(i.file_size for i in infos)>MAX_TOTAL+128*1024:raise ValueError('Invalid archive size or member list')
        if z.getinfo('manifest.json').file_size>128*1024:raise ValueError('Manifest too large')
        m=json.loads(z.read('manifest.json'))
        if not isinstance(m,dict) or m.get('format')!=FORMAT or not isinstance(m.get('items'),list) or not 1<=len(m['items'])<=12:raise ValueError('Unrecognized service manifest')
        seen=set();expected={'manifest.json'};ok=0;failed=0
        for item in m['items']:
            if not isinstance(item,dict):raise ValueError('Invalid item')
            k=item.get('kind');r=item.get('reference');status=item.get('status');pattern={'document':VCC,'graphic':GRAPHIC}.get(k)
            if not pattern or not isinstance(r,str) or not pattern.fullmatch(r) or (k,r.upper()) in seen:raise ValueError('Invalid/duplicate reference')
            seen.add((k,r.upper()))
            if status=='error':failed+=1;continue
            n=item.get('member','')
            if status!='ok' or not isinstance(n,str) or not re.fullmatch(k+r'-[0-9]{2}\.bin',n) or n in expected or n not in names:raise ValueError('Invalid member')
            expected.add(n);size=z.getinfo(n).file_size
            if not 0<size<=MAX_ITEM or size!=item.get('size') or hashlib.sha256(z.read(n)).hexdigest()!=item.get('sha256'):raise ValueError('Size or hash mismatch')
            ok+=1
        if expected!=set(names):raise ValueError('Unexpected archive member')
        return {'format':FORMAT,'integrity':'passed','successful_items':ok,'failed_items':failed,'complete':failed==0}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--server',default=r'.\VIDA');p.add_argument('--vcc',action='append',default=[]);p.add_argument('--graphic',action='append',default=[]);p.add_argument('--output',type=Path);p.add_argument('--check',type=Path,help='Offline service archive integrity check; no SQL connection');p.add_argument('--profile-id');p.add_argument('--dependencies',type=Path,help='Discover references offline from verified service ZIP');p.add_argument('--graphics-from',type=Path,help='Explicit opt-in: extract referenced graphics from verified service ZIP, max 12');a=p.parse_args()
    if a.dependencies:
        from document_dependencies import plan
        try:print(json.dumps(plan(a.dependencies),indent=2));return 0
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError) as exc:print(str(exc),file=sys.stderr);return 1
    if a.graphics_from:
        from document_dependencies import plan
        try:
            report=plan(a.graphics_from)
            if any('error' in r for r in report['references']):raise ValueError('Document dependency decoding incomplete')
            a.graphic=list(dict.fromkeys(a.graphic+report['graphics']))
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError) as exc:print(str(exc),file=sys.stderr);return 1
    if a.check:
        try:
            report=check_bundle(a.check);print(json.dumps(report,indent=2));return 0 if report['complete'] else 2
        except (OSError,ValueError,TypeError,zipfile.BadZipFile,RuntimeError) as exc:print('Check failed: '+str(exc),file=sys.stderr);return 1
    out=a.output or Path('Research')/('XC90-Service-Documents-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.zip')
    try:
        out.parent.mkdir(parents=True,exist_ok=True);m=collect(a.server,a.vcc,a.graphic,out,profile_id=a.profile_id);print('Private document archive: '+str(out));return 0 if all(x['status']=='ok' for x in m['items']) else 2
    except (ValueError,OSError) as exc:print('Extraction failed: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
