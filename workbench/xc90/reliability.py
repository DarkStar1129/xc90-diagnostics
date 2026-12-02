"""Offline timeline, repair comparison, parts inventory and isolated replay checks."""
import json, hashlib, math, sys, subprocess, datetime, sqlite3
from pathlib import Path
from contextlib import closing
from statistics import mean
from . import event_analysis as ea
from .maintenance import db_open, miles, cents
from .knowledge import review_tables
from . import db_protection

SCHEMA='''CREATE TABLE IF NOT EXISTS reliability_parts (
 id INTEGER PRIMARY KEY, job_id INTEGER REFERENCES maintenance_jobs(id),
 part_number TEXT NOT NULL, description TEXT NOT NULL, brand TEXT NOT NULL,
 quantity INTEGER NOT NULL CHECK(quantity>=0), cost_cents INTEGER, notes TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reliability_recordings (
 job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id), role TEXT NOT NULL,
 digest TEXT NOT NULL, label TEXT NOT NULL, path TEXT NOT NULL,
 PRIMARY KEY(job_id,role));
CREATE TABLE IF NOT EXISTS reliability_backups (
 id INTEGER PRIMARY KEY, created TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL, bytes INTEGER NOT NULL);'''

def db(path):
    conn=db_open(path)
    try:conn.executescript(SCHEMA);return conn
    except Exception:conn.close();raise

def load_recording(path):
    profile=ea.load_export(path)
    # Read source classification from the same bytes (reject replacement during load).
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=profile['sha256']:raise ValueError('Recording changed during read')
    source=json.loads(raw).get('source','unknown')
    profile['source']=source if source in ('hardware','simulation') else 'unknown'
    profile['label']+=' ['+profile['source']+']'
    return profile


def gauge_fraction(value,low,high):
    if not all(math.isfinite(x) for x in (value,low,high)) or high<=low:raise ValueError('Gauge requires finite min < max')
    return max(0.,min(1.,(value-low)/(high-low)))


def timeline(profile,signal,max_gap=5):
    if not math.isfinite(max_gap) or max_gap<=0:raise ValueError('Gap must be positive')
    rows=ea.series(profile['samples']).get(signal,[])
    if not rows:return {'samples':[],'gaps':[],'stats':None,'duration':0}
    start=profile['samples'][0]['t'];points=[(r['t']-start,r['value']) for r in rows];values=[v for _,v in points]
    gaps=[(a[0],b[0]) for a,b in zip(points,points[1:]) if b[0]-a[0]>max_gap]
    return {'samples':points,'gaps':gaps,'stats':{'count':len(values),'first':values[0],'last':values[-1],'min':min(values),'max':max(values),'mean':mean(values)},'duration':points[-1][0]-points[0][0]}

def compare(a,b,max_gap=5):
    keys=sorted(set(ea.series(a['samples']))|set(ea.series(b['samples'])))
    result=[]
    for k in keys:
        x=timeline(a,k,max_gap);y=timeline(b,k,max_gap)
        # Unknown responder cannot prove equal ECU association.
        comparable=x['stats'] is not None and y['stats'] is not None and k[2] not in ('unknown responder','') and a.get('source','unknown')==b.get('source','unknown')=='hardware'
        result.append({'signal':k,'before':x['stats'],'after':y['stats'],'before_gaps':len(x['gaps']),'after_gaps':len(y['gaps']),'last_delta':y['stats']['last']-x['stats']['last'] if comparable else None,'note':'Same signal, unit and responder; operating conditions may differ' if comparable else 'Missing samples, responder identity or hardware source; delta withheld'})
    return result

def associate(path,job_id,role,source):
    if role not in ('Before','After'):raise ValueError('Invalid role')
    p=Path(source).resolve(strict=True);profile=load_recording(p)
    if profile['source']!='hardware':raise ValueError('Repair association requires a hardware-labeled recording')
    with closing(db(path)) as conn,conn:
        if not conn.execute('SELECT 1 FROM maintenance_jobs WHERE id=?',(job_id,)).fetchone():raise ValueError('Unknown job')
        conn.execute('INSERT OR REPLACE INTO reliability_recordings VALUES (?,?,?,?,?)',(job_id,role,profile['sha256'],profile['label'],str(p)))

def associations(path,job_id):
    with review_tables(path,"reliability_recordings") as conn:
        return [] if conn is None else conn.execute('SELECT role,digest,label,path FROM reliability_recordings WHERE job_id=? ORDER BY role',(job_id,)).fetchall()

def linked_profile(row):
    role,digest,label,path=row;profile=load_recording(path)
    if profile['sha256']!=digest:raise ValueError(role+' recording has changed; relink explicitly')
    return profile

def save_part(path,part,part_id=None):
    fields=[str(part.get(k,'')).strip() for k in ('part_number','description','brand','notes')]
    number,desc,brand,notes=fields
    if not desc or len(desc)>200 or len(number)>100 or len(brand)>100 or len(notes)>4000:raise ValueError('Invalid parts fields')
    qty=miles(part.get('quantity'))
    if qty is None:raise ValueError('Quantity required')
    cost=cents(part.get('cost'));job=part.get('job_id') or None
    with closing(db(path)) as conn,conn:
        if job is not None and not conn.execute('SELECT 1 FROM maintenance_jobs WHERE id=?',(job,)).fetchone():raise ValueError('Unknown repair job')
        values=(job,number,desc,brand,qty,cost,notes)
        if part_id is None:return conn.execute('INSERT INTO reliability_parts(job_id,part_number,description,brand,quantity,cost_cents,notes) VALUES (?,?,?,?,?,?,?)',values).lastrowid
        if conn.execute('UPDATE reliability_parts SET job_id=?,part_number=?,description=?,brand=?,quantity=?,cost_cents=?,notes=? WHERE id=?',values+(part_id,)).rowcount!=1:raise ValueError('Part not found')
        return part_id

def parts(path):
    with review_tables(path,"reliability_parts") as conn:
        if conn is None:return []
        conn.row_factory=sqlite3.Row;return [dict(r) for r in conn.execute('SELECT * FROM reliability_parts ORDER BY description,id')]

def hash_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def backup(path,dest):
    # Create ledger schema before snapshot. Record snapshot only after verified copy.
    with closing(db(path)):pass
    result=db_protection.copy_verified(path,dest);digest=hash_file(dest)
    with closing(db(path)) as conn,conn:conn.execute('INSERT INTO reliability_backups(created,path,sha256,bytes) VALUES (?,?,?,?)',(datetime.datetime.now(datetime.timezone.utc).isoformat(),str(Path(dest).resolve()),digest,result['bytes']))
    return {**result,'sha256':digest}

def backup_history(path):
    with review_tables(path,"reliability_backups") as conn:
        return [] if conn is None else conn.execute('SELECT id,created,path,sha256,bytes FROM reliability_backups ORDER BY id DESC').fetchall()

def verify_backup(row):
    _,created,path,digest,size=row
    if Path(path).stat().st_size!=size or hash_file(path)!=digest:raise ValueError('Backup bytes differ from ledger')
    return db_protection.verify(path)

def isolated_replay(profile,scenario='recorded',timeout=30):
    """Subprocess is strictly the existing Python fake-DLL simulator, never native DLL."""
    from .transport_replay import PROFILES,SCENARIOS,checked_trace,load_profile
    if profile not in PROFILES or scenario not in SCENARIOS:raise ValueError('Invalid simulation selection')
    cmd=[sys.executable,'-m','xc90.transport_replay','--profile',profile,'--scenario',scenario]
    result=subprocess.run(cmd,cwd=str(Path(__file__).resolve().parent.parent),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise ValueError('Simulator worker exited '+str(result.returncode)+': '+result.stderr.decode(errors='replace')[:500])
    if len(result.stdout)>8*1024*1024:raise ValueError('Simulator report exceeds limit')
    out=json.loads(result.stdout)
    if out.get('mode')!='OFFLINE SIMULATION' or out.get('scenario')!=scenario:raise ValueError('Unexpected worker report')
    expected=checked_trace(load_profile(profile));actual=out['results']
    if len(actual)!=len(expected):raise ValueError('Worker exchange count mismatch')
    # For the recorded path validate per-exchange responder counts, not only totals.
    mismatches=[]
    for idx,((cid,p,batches),r) in enumerate(zip(expected,actual)):
        if (r['target'],r['request'])!=('%08X'%cid,p.hex().upper()):mismatches.append(idx);continue
        if scenario=='recorded':
            count=len({rid for status,rs in batches for rid,payload in rs})
            if count!=r['reply_count']:mismatches.append(idx)
    return {'profile':profile,'scenario':scenario,'exchanges':len(actual),'matching_replies':out['matching_replies'],'mismatches':mismatches,'scope':'Offline worker only; recorded responder-count parity, not full bus conformance'}
