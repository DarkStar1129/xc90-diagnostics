"""Private, manually associated diagnostic session bundles. No vehicle I/O."""
import hashlib, json, zipfile, io, re
from pathlib import Path
from datetime import datetime
try:
    from .capture_archive import latest_rows, reconstruct, read_member
except ImportError:
    from capture_archive import latest_rows, reconstruct, read_member
FORMAT='xc90-unified-session-1'
MAX_CAPTURE=128*1024*1024
MAX_RECORDING=32*1024*1024
MAX_TOTAL=192*1024*1024

def digest(raw): return hashlib.sha256(raw).hexdigest()
def bounded(path,limit):
    with Path(path).open('rb') as f: raw=f.read(limit+1)
    if len(raw)>limit: raise ValueError('Input exceeds size limit')
    return raw

def stamp(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('Timestamp lacks time zone')
    return t

def capture_info(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=latest_rows(z)
        if z.testzip(): raise ValueError('Capture CRC failed')
        s=json.loads(read_member(z,'session.json',1024*1024)); end=json.loads(read_member(z,'summary.json',4*1024*1024))
        start,finish=stamp(s['started']),stamp(end['ended'])
        if finish<start: raise ValueError('Invalid capture time range')
        warnings=[]; exports=set(); drivers=0
        for source,row in rows.items():
            reconstruct(z,row)
            name=re.split(r'[/\\]',source)[-1]
            if re.fullmatch(r'XC90-\d{8}-\d{6}\.(json|csv)',name,re.I): exports.add(name.rsplit('.',1)[1].lower())
            if name.startswith('MonProJLR_'): drivers+=1
            if row.get('tail_only') or row.get('changed_during_read'): warnings.append('Partial or unstable source snapshot')
        if not drivers: warnings.append('No recognized driver log')
        if end.get('errors'): warnings.append('Collector reported capture errors')
        if end.get('capture_warnings'): warnings.append('Original collector reported completeness warnings')
        ctx=s.get('test_context',{})
        return {'started':start.isoformat(),'ended':finish.isoformat(),'application':str(ctx.get('application','unknown'))[:80],'engine':str(ctx.get('engine','unknown'))[:80],'captured_exports':sorted(exports),'source_count':len(rows),'warnings':sorted(set(warnings))}

def recording_info(raw,capture):
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get('application')!='XC90 Workbench' or d.get('source')!='hardware': raise ValueError('Hardware-labeled Workbench JSON required')
    a,b=stamp(d['started_utc']),stamp(d['exported_utc'])
    if b<a: raise ValueError('Invalid recording time range')
    contained=stamp(capture['started'])<=a<=b<=stamp(capture['ended'])
    return {'started':a.isoformat(),'ended':b.isoformat(),'source':'hardware-labeled','time_contained':contained,'association':'Manual; timestamps do not establish vehicle identity'}

def describe(capture,recordings):
    info=capture_info(capture); rec=[recording_info(r,info) for r in recordings]; warnings=list(info['warnings'])
    if info['application'].lower()=='workbench':
        if 'json' not in info['captured_exports'] and not rec: warnings.append('Missing Workbench JSON')
        if 'csv' not in info['captured_exports']: warnings.append('Original capture lacks Workbench CSV; bundle does not attach CSV')
    if any(not r['time_contained'] for r in rec): warnings.append('Associated recording is not entirely inside capture time range')
    if len(set(digest(r) for r in recordings))!=len(recordings): raise ValueError('Duplicate recording')
    return {'capture':info,'recordings':rec,'warnings':warnings,'privacy':'Private original diagnostic data; not sanitized'}

def create(capture,recordings,output):
    if not 0<=len(recordings)<=4: raise ValueError('At most four recordings')
    raw=bounded(capture,MAX_CAPTURE); rs=[bounded(p,MAX_RECORDING) for p in recordings]
    if len(raw)+sum(map(len,rs))>MAX_TOTAL: raise ValueError('Bundle exceeds size limit')
    report=describe(raw,rs); files={'capture.zip':raw}; files.update({'recording-%02d.json'%i:r for i,r in enumerate(rs,1)})
    manifest={'format':FORMAT,'files':{n:digest(b) for n,b in files.items()},'review':report}
    with zipfile.ZipFile(output,'x',zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json',json.dumps(manifest,indent=2));
        for n,b in files.items(): z.writestr(n,b)
    return report

def inspect(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or not 2<=len(names)<=6 or sum(i.file_size for i in z.infolist())>MAX_TOTAL+1024*1024: raise ValueError('Invalid bundle bounds')
        m=json.loads(read_member(z,'manifest.json',1024*1024)); h=m['files']
        if m['format']!=FORMAT or not isinstance(h,dict) or set(names)!=set(h)|{'manifest.json'} or 'capture.zip' not in h: raise ValueError('Invalid bundle manifest')
        rs=sorted(set(h)-{'capture.zip'})
        if rs!=['recording-%02d.json'%i for i in range(1,len(rs)+1)]: raise ValueError('Unexpected bundle member')
        files={n:read_member(z,n,MAX_CAPTURE if n=='capture.zip' else MAX_RECORDING) for n in h}
        if any(digest(b)!=h[n] for n,b in files.items()): raise ValueError('Bundle hash mismatch')
        report=describe(files['capture.zip'],[files[n] for n in rs])
        if report!=m['review']: raise ValueError('Manifest review mismatch')
        return report

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('capture',nargs='?');p.add_argument('--recording',action='append',default=[]);p.add_argument('--output');p.add_argument('--check');a=p.parse_args()
    try:
        if a.check and not (a.capture or a.output or a.recording): r=inspect(a.check)
        elif a.capture and a.output and not a.check: r=create(a.capture,a.recording,a.output)
        else: p.error('Specify capture and --output, or --check only')
        print(json.dumps(r,indent=2))
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
