"""Associate a Workbench capture with matching JSON and CSV exports in a selected folder.
Private, bounded, nonrecursive, no vehicle access. Does not modify source files.
"""
import argparse,csv,io,json,re,stat,zipfile
from pathlib import Path
try:
    from .unified_session import capture_info, bounded, digest, stamp, MAX_CAPTURE, MAX_RECORDING, MAX_TOTAL
    from .capture_archive import read_member
except ImportError:
    from unified_session import capture_info, bounded, digest, stamp, MAX_CAPTURE, MAX_RECORDING, MAX_TOTAL
    from capture_archive import read_member

FORMAT='xc90-associated-session-1'
NAME=re.compile(r'^XC90-\d{8}-\d{6}\.(json|csv)$',re.I)
FIELDS=('time_utc','source','address','pid','name','value','unit','elapsed_s','recording_id','sequence')
MAX_CSV=8*1024*1024

def json_info(raw,capture):
    d=json.loads(raw)
    if d.get('application')!='XC90 Workbench' or d.get('source')!='hardware':raise ValueError('Hardware-labeled Workbench report required')
    start,end=stamp(d['started_utc']),stamp(d['exported_utc'])
    if not stamp(capture['started'])<=start<=end<=stamp(capture['ended']):raise ValueError('JSON recording not contained within capture times')
    samples=d.get('samples',[])
    if not isinstance(samples,list) or not 1<=len(samples)<=100000:raise ValueError('No bounded sample list')
    by_seq={}
    for r in samples:
        if type(r.get('sequence')) is not int or r['sequence'] in by_seq or r.get('source')!='hardware' or not start<=stamp(r['time_utc'])<=end:raise ValueError('Invalid, duplicate or out-of-session sample')
        by_seq[r['sequence']]=r
    return d,by_seq

def csv_match(raw,rows):
    r=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
    if tuple(r.fieldnames or ())!=FIELDS:raise ValueError('Unexpected CSV header')
    seen=set()
    for x in r:
        if None in x or any(v is None for v in x.values()):raise ValueError('Malformed CSV row')
        if not re.fullmatch(r'[1-9]\d{0,12}',x['sequence']):raise ValueError('Invalid sample sequence')
        n=int(x['sequence']);a=rows.get(n)
        if n in seen or a is None:raise ValueError('Duplicate or unmatched sample sequence')
        for key in FIELDS:
            v=a.get(key);expected='' if v is None else str(v)
            if x[key]!=expected:raise ValueError('CSV field differs from matching JSON sample: '+key)
        seen.add(n)
        if len(seen)>100000:raise ValueError('CSV row limit exceeded')
    if not seen:raise ValueError('CSV has no data rows')
    return len(seen)

def describe(capture,report,table):
    info=capture_info(capture)
    if info['application'].casefold()!='workbench':raise ValueError('Capture must be labeled Workbench')
    d,rows=json_info(report,info);n=csv_match(table,rows)
    return {'capture':info,'recording_started':d['started_utc'],'recording_ended':d['exported_utc'],'json_samples':len(rows),'csv_samples_matched':n,'json_only_samples':len(rows)-n,'association':'Contained timestamps and exact CSV sample fields; not authentication or proof of physical identity.','privacy':'Private originals; do not publish.'}

def discover(capture,folder):
    info=capture_info(capture)
    if info['application'].casefold()!='workbench':raise ValueError('Capture must be labeled Workbench')
    root=Path(folder)
    if not root.is_dir():raise ValueError('Select an export directory')
    js=[];cs=[]
    for i,p in enumerate(root.iterdir(),1):
        if i>5000:raise ValueError('Directory entry limit; select a smaller folder')
        if not NAME.fullmatch(p.name):continue
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:continue
        if p.suffix.lower()=='.json':js.append(p)
        else:cs.append(p)
    if len(js)+len(cs)>128:raise ValueError('Too many export candidates; use explicit selection')
    matches=[]
    # Bound total file reads; prefilter CSV from the candidate JSON by actual contents.
    consumed=0;budget=128*1024*1024
    for j in js:
        try:
            raw=bounded(j,MAX_RECORDING);consumed+=len(raw)
            if consumed>budget:raise RuntimeError('Discovery read budget exceeded; use explicit selection')
            _,rows=json_info(raw,info)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
        for c in cs:
            try:
                table=bounded(c,MAX_CSV);consumed+=len(table)
                if consumed>budget:raise RuntimeError('Discovery read budget exceeded; use explicit selection')
                csv_match(table,rows)
            except (OSError,ValueError,KeyError,TypeError,AttributeError,csv.Error):continue
            matches.append((j,c,raw,table))
            if len(matches)>1:raise ValueError('Multiple matching export pairs; select explicit JSON and CSV')
    if len(matches)!=1:raise ValueError('No unique matching export pair; save both exports and try explicit selection')
    return matches[0][2:]

def create(capture,output,folder=None,report=None,table=None):
    cap=bounded(capture,MAX_CAPTURE)
    if folder is not None and report is None and table is None:j,c=discover(cap,folder)
    elif folder is None and report is not None and table is not None:j,c=bounded(report,MAX_RECORDING),bounded(table,MAX_CSV)
    else:raise ValueError('Select one folder or an explicit JSON/CSV pair')
    if sum(map(len,(cap,j,c)))>MAX_TOTAL:raise ValueError('Bundle size limit exceeded')
    review=describe(cap,j,c);files={'capture.zip':cap,'workbench.json':j,'workbench.csv':c}
    m=dict(format=FORMAT,files={n:digest(b) for n,b in files.items()},review=review)
    # Exclusive output; clean only an output we created if packaging fails.
    with Path(output).open('xb') as f:
        try:
            with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
                z.writestr('manifest.json',json.dumps(m,indent=2,allow_nan=False))
                for n,b in files.items():z.writestr(n,b)
        except BaseException:
            f.close();Path(output).unlink();raise
    return review

def inspect(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist();limits={'capture.zip':MAX_CAPTURE,'workbench.json':MAX_RECORDING,'workbench.csv':MAX_CSV}
        if len(names)!=4 or set(names)!=set(limits)|{'manifest.json'} or sum(i.file_size for i in z.infolist())>MAX_TOTAL+1024*1024:raise ValueError('Invalid associated bundle members')
        m=json.loads(read_member(z,'manifest.json',1024*1024));files={n:read_member(z,n,k) for n,k in limits.items()}
        if m.get('format')!=FORMAT or m.get('files')!={n:digest(b) for n,b in files.items()}:raise ValueError('Bundle hashes differ')
        review=describe(files['capture.zip'],files['workbench.json'],files['workbench.csv'])
        if m.get('review')!=review:raise ValueError('Stored review differs')
        return review

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('capture',nargs='?');p.add_argument('--folder');p.add_argument('--json');p.add_argument('--csv');p.add_argument('--output');p.add_argument('--check');a=p.parse_args()
    try:
        if a.check and not any((a.capture,a.folder,a.json,a.csv,a.output)):r=inspect(a.check)
        elif a.capture and a.output and not a.check:r=create(a.capture,a.output,a.folder,a.json,a.csv)
        else:p.error('Specify capture and output or --check')
        print(json.dumps(r,indent=2,allow_nan=False))
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,AttributeError,zipfile.BadZipFile,csv.Error) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
