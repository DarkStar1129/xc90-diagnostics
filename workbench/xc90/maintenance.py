"""Private, offline maintenance and repair records; no diagnostic transport dependency."""
import datetime as dt
import csv, html, json, sqlite3
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path
from .knowledge import connect, review_tables

STATUSES=('Planned','In progress','Completed','Deferred')
FIELDS=('title','system','status','service_date','mileage','cost','due_date','due_mileage','parts','notes')
SCHEMA='''CREATE TABLE IF NOT EXISTS maintenance_jobs (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, system TEXT NOT NULL, status TEXT NOT NULL,
 service_date TEXT, mileage INTEGER, cost_cents INTEGER, due_date TEXT, due_mileage INTEGER,
 parts TEXT NOT NULL, notes TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS maintenance_links (
 job_id INTEGER NOT NULL REFERENCES maintenance_jobs(id) ON DELETE CASCADE,
 role TEXT NOT NULL, source_kind TEXT NOT NULL, source_key TEXT NOT NULL, label TEXT NOT NULL,
 PRIMARY KEY(job_id,role,source_kind,source_key));'''

def db_open(path):
    db=connect(path)
    try: db.executescript(SCHEMA); return db
    except Exception: db.close();raise

def date_value(v):
    if not v:return None
    if not isinstance(v,str) or len(v)!=10:raise ValueError('Dates must be YYYY-MM-DD')
    return dt.date.fromisoformat(v).isoformat()

def miles(v):
    if v is None or v=='':return None
    if not str(v).isascii() or not str(v).isdigit() or len(str(v))>7:raise ValueError('Mileage must be a whole nonnegative number in miles')
    return int(v)

def cents(v):
    if v is None or v=='':return None
    try: d=Decimal(str(v))
    except InvalidOperation:raise ValueError('Cost must be USD, e.g. 45.25')
    if not d.is_finite() or not 0<=d<=1000000 or d!=d.quantize(Decimal('.01')):raise ValueError('Cost must be nonnegative USD with at most two decimal places')
    return int(d*100)

def validate(record):
    r={k:str(record.get(k) or '') for k in FIELDS}
    # Explicit zeros are not missing.
    for k in ('mileage','cost','due_mileage'):
        if record.get(k)==0:r[k]='0'
    title=r['title'].strip();system=r['system'].strip();status=r['status']
    if not title or len(title)>200 or len(system)>80 or status not in STATUSES:raise ValueError('Title, status, and system are required within field limits (system may be blank)')
    if len(r['parts'])>8000 or len(r['notes'])>16000:raise ValueError('Parts or notes exceed field limits')
    return (title,system,status,date_value(r['service_date']),miles(r['mileage']),cents(r['cost']),date_value(r['due_date']),miles(r['due_mileage']),r['parts'],r['notes'])

def save_job(path,record,job_id=None):
    values=validate(record)+(dt.datetime.now(dt.timezone.utc).isoformat(),)
    with closing(db_open(path)) as db,db:
        if job_id is None:
            return db.execute('INSERT INTO maintenance_jobs(title,system,status,service_date,mileage,cost_cents,due_date,due_mileage,parts,notes,updated) VALUES (?,?,?,?,?,?,?,?,?,?,?)',values).lastrowid
        cur=db.execute('UPDATE maintenance_jobs SET title=?,system=?,status=?,service_date=?,mileage=?,cost_cents=?,due_date=?,due_mileage=?,parts=?,notes=?,updated=? WHERE id=?',values+(job_id,))
        if cur.rowcount!=1:raise ValueError('Maintenance record no longer exists')
        return job_id

def jobs(path):
    with review_tables(path,"maintenance_jobs") as db:
        if db is None:return []
        db.row_factory=sqlite3.Row
        return [dict(r) for r in db.execute('SELECT * FROM maintenance_jobs ORDER BY id DESC')]

def due(record,today,current_miles=None):
    today=date_value(today);current_miles=miles(current_miles)
    if record['status']=='Completed':return 'Completed'
    date=record['due_date']; mileage=record['due_mileage']; checks=[]
    if date:checks.append(date<=today)
    if mileage is not None:checks.append(None if current_miles is None else mileage<=current_miles)
    if True in checks:return 'Due'
    if None in checks:return 'Mileage unknown'
    return 'Not due' if checks else 'Unscheduled'

def evidence_options(path):
    """Only offer existing exact identifiers. User association is not vehicle verification."""
    from .investigation import records,load_imports
    opts=[]
    with review_tables(path,'sessions') as db:
        if db is None:return []
        for digest,start in db.execute('SELECT digest,started FROM sessions ORDER BY started DESC'):
            opts.append(('snapshot',digest,'VIDA snapshot '+start+' '+digest[:12]))
        tables={x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'service_items' in tables:
            for bundle,ref,metadata in db.execute("SELECT bundle,reference,metadata FROM service_items WHERE kind='document' ORDER BY reference"):
                m=json.loads(metadata);opts.append(('document',json.dumps([bundle,ref]),ref+' '+str(m.get('title',''))+' '+bundle[:12]))
    for digest,manifest,data in load_imports(path):
        for r in records(data):
            if r['ambiguous']:continue
            f=r['fault'];opts.append(('fault',json.dumps([digest,f['readout_id'],f['fault_id']]),r['code']+' readout '+f['readout_id']+' '+digest[:12]))
    return opts

def add_link(path,job_id,role,kind,key):
    if role not in ('Before','After','Reference'):raise ValueError('Invalid association role')
    matches=[label for k,v,label in evidence_options(path) if (k,v)==(kind,key)]
    if len(matches)!=1:raise ValueError('Evidence not present or ambiguous')
    with closing(db_open(path)) as db,db:
        db.execute('INSERT OR IGNORE INTO maintenance_links VALUES (?,?,?,?,?)',(job_id,role,kind,key,matches[0]))

def links(path,job_id):
    with review_tables(path,'maintenance_links') as db:
        return [] if db is None else db.execute('SELECT role,source_kind,source_key,label FROM maintenance_links WHERE job_id=? ORDER BY role,label',(job_id,)).fetchall()

def remove_link(path,job_id,role,kind,key):
    with closing(db_open(path)) as db,db:db.execute('DELETE FROM maintenance_links WHERE job_id=? AND role=? AND source_kind=? AND source_key=?',(job_id,role,kind,key))

def import_csv(path,source):
    """Exact template only; all rows validate before atomic insert. No inferred spreadsheet mappings."""
    source=Path(source)
    if source.stat().st_size>2*1024*1024:raise ValueError('CSV exceeds 2 MiB')
    with source.open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f)
        if tuple(rd.fieldnames or ())!=FIELDS:raise ValueError('Use the maintenance CSV template with exact column names')
        rows=[]
        for r in rd:
            if len(rows)>=2000 or None in r or any(v is None for v in r.values()):raise ValueError('Malformed or oversized CSV')
            rows.append(validate(r))
    with closing(db_open(path)) as db,db:
        # Exact duplicate records are skipped, including within one import.
        existing={tuple(r) for r in db.execute('SELECT title,system,status,service_date,mileage,cost_cents,due_date,due_mileage,parts,notes FROM maintenance_jobs')}
        added=0
        for r in rows:
            if r in existing:continue
            db.execute('INSERT INTO maintenance_jobs(title,system,status,service_date,mileage,cost_cents,due_date,due_mileage,parts,notes,updated) VALUES (?,?,?,?,?,?,?,?,?,?,?)',r+(dt.datetime.now(dt.timezone.utc).isoformat(),));existing.add(r);added+=1
        return added,len(rows)-added

def template(path):
    with Path(path).open('x',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerow(FIELDS)

def report(path,dest,today,current_miles=None):
    def esc(x):return html.escape('' if x is None else str(x))
    rows=jobs(path);parts=['<!doctype html><html><head><meta charset="utf-8"><title>XC90 maintenance</title><style>body{font:14px Arial;margin:2em}article{border-top:1px solid #bbb;break-inside:avoid;padding:10px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style></head><body><h1>XC90 maintenance and repair records</h1><p>Private, user-entered records. Mileage in miles; costs in USD. Evidence associations are user-selected, not proof of repair outcome.</p><p>As of '+esc(today)+'; odometer '+esc(current_miles if current_miles not in ('',None) else 'unknown')+'</p>']
    for r in rows:
        cost='' if r['cost_cents'] is None else format(Decimal(r['cost_cents'])/100,'.2f')
        parts.append('<article><h2>'+esc(r['title'])+'</h2><p>'+esc(r['system'])+' | '+esc(r['status'])+' | '+esc(due(r,today,current_miles))+'</p><p>Service date: '+esc(r['service_date'])+' | Miles: '+esc(r['mileage'])+' | Cost USD: '+esc(cost)+'</p><p>Due date: '+esc(r['due_date'])+' | Due miles: '+esc(r['due_mileage'])+'</p><h3>Parts / consumables</h3><pre>'+esc(r['parts'])+'</pre><h3>Notes / verification</h3><pre>'+esc(r['notes'])+'</pre><ul>')
        parts.extend('<li>'+esc(role+' — '+label)+'</li>' for role,kind,key,label in links(path,r['id']));parts.append('</ul></article>')
    parts.append('</body></html>')
    with Path(dest).open('x',encoding='utf-8') as f:f.write('\n'.join(parts))
