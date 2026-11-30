"""Bounded private evidence bundle; validates original pre-report against audit hash."""
import hashlib,json,zipfile
from pathlib import Path
from .service_validation import review_audit_bytes,review_audit

FORMAT='xc90-active-service-bundle-1'
LIMIT=32*1024*1024


def _read(path,limit):
    with Path(path).open('rb') as f:b=f.read(limit+1)
    if not b or len(b)>limit:raise ValueError('Empty or oversized evidence file')
    return b


def build_bundle(audit,external,output,after=None):
    raw=_read(audit,1024*1024);review=review_audit_bytes(raw)
    if 'armed' not in review['events']:raise ValueError('Bundle requires armed-operation audit; preparation alone is not an attempted operation')
    before=_read(external,LIMIT)
    if hashlib.sha256(before).hexdigest()!=review['external_evidence_sha256'] or len(before)!=review['external_evidence_size']:raise ValueError('Selected external pre-report does not match the audit')
    files={'operation.jsonl':raw,'before.bin':before};names={'operation.jsonl':Path(audit).name,'before.bin':Path(external).name}
    if after:
        files['after.bin']=_read(after,LIMIT);names['after.bin']=Path(after).name
        if files['after.bin']==before:raise ValueError('Post-report must not duplicate pre-report')
    if sum(map(len,files.values()))>LIMIT:raise ValueError('Combined evidence exceeds 32 MiB')
    m={'format':FORMAT,'files':{n:{'size':len(b),'sha256':hashlib.sha256(b).hexdigest(),'original_name':names[n]} for n,b in files.items()},'note':'Private source files. Post-report manually associated, not authenticated or interpreted.'}
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(m,indent=2));[z.writestr(n,b) for n,b in files.items()]
    return check_bundle(output)


def check_bundle(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();names=[x.filename for x in infos]
        if len(names)!=len(set(names)) or set(names) not in ({'manifest.json','operation.jsonl','before.bin'},{'manifest.json','operation.jsonl','before.bin','after.bin'}) or sum(x.file_size for x in infos)>LIMIT+65536:raise ValueError('Invalid bundle members or size')
        if z.getinfo('manifest.json').file_size>65536 or z.getinfo('operation.jsonl').file_size>1024*1024:raise ValueError('Oversized metadata')
        m=json.loads(z.read('manifest.json'))
        if not isinstance(m,dict):raise ValueError('Invalid bundle manifest')
        meta=m.get('files')
        if m.get('format')!=FORMAT or not isinstance(meta,dict) or set(meta)!=set(names)-{'manifest.json'}:raise ValueError('Invalid bundle manifest')
        files={}
        for n,x in meta.items():
            if not isinstance(x,dict) or type(x.get('size')) is not int:raise ValueError('Invalid evidence metadata')
            b=z.read(n)
            if not b or len(b)!=x['size'] or hashlib.sha256(b).hexdigest()!=x['sha256']:raise ValueError('Evidence hash mismatch: '+n)
            files[n]=b
        if sum(map(len,files.values()))>LIMIT:raise ValueError('Evidence exceeds aggregate limit')
        r=review_audit_bytes(files['operation.jsonl'])
        if 'armed' not in r['events'] or meta['before.bin']['sha256']!=r['external_evidence_sha256'] or meta['before.bin']['size']!=r['external_evidence_size']:raise ValueError('Pre-report is not associated with the audit')
        if files.get('after.bin')==files['before.bin']:raise ValueError('Duplicate post-report')
    r['bundle']={'integrity':'passed','files':meta,'post_report_present':'after.bin' in files,'note':'File integrity and recorded pre-report association only; optional post-report manually associated.'};return r


def review_input(path):
    return check_bundle(path) if zipfile.is_zipfile(path) else review_audit(path)
