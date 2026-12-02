"""Local SQLite evidence library. No dependency on a vehicle transport."""
import json
import hashlib
import os
import re
import sqlite3
from pathlib import Path
from contextlib import closing

SCHEMA = '''CREATE TABLE IF NOT EXISTS sessions (
 digest TEXT PRIMARY KEY, started TEXT NOT NULL, source TEXT NOT NULL,
 partial INTEGER NOT NULL, line_count INTEGER NOT NULL, evidence TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS observations (
 digest TEXT NOT NULL REFERENCES sessions(digest), module TEXT NOT NULL,
 target TEXT NOT NULL, request TEXT NOT NULL, evidence TEXT NOT NULL,
 PRIMARY KEY(digest,module,target,request));
CREATE TABLE IF NOT EXISTS capture_notes (
 digest TEXT NOT NULL REFERENCES sessions(digest), note_digest TEXT NOT NULL, note TEXT NOT NULL,
 PRIMARY KEY(digest,note_digest));
CREATE TABLE IF NOT EXISTS definitions (
 module TEXT NOT NULL, target TEXT NOT NULL, request TEXT NOT NULL,
 name TEXT NOT NULL, unit TEXT NOT NULL, compatibility TEXT NOT NULL,
 interpretation TEXT NOT NULL, provenance TEXT NOT NULL,
 PRIMARY KEY(module,target,request));'''


def default_path():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'XC90 Workbench' / 'research.sqlite3'


def connect(path):
    p=Path(path)
    if p.suffix.lower() != '.sqlite3': raise ValueError('Knowledge library must end in .sqlite3')
    p.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(str(p),timeout=5)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        version=db.execute('PRAGMA user_version').fetchone()[0]
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0,1) or (version==0 and tables):
            raise ValueError('Unrecognized knowledge database; use a new path')
        if version==1 and not {'sessions','observations','definitions','capture_notes'} <= tables:
            raise ValueError('Incomplete knowledge database')
        if version==0:
            db.executescript('BEGIN;'+SCHEMA+'PRAGMA user_version=1; COMMIT;')
        with db:
            db.execute('INSERT OR IGNORE INTO definitions VALUES (?,?,?,?,?,?,?,?)',
                ('TCM','18','22D904','Transmission oil temperature','°C',
                 'Diagnostic 30774456 AB; software 31216194 AB only',
                 'Existing Workbench identity-gated D904 decoder; two-byte direct Celsius in validated range. No new live read.',
                 'TCM_PARAMETER_EVIDENCE.md; existing tcm_temperature.py; cold capture 29 C corroboration'))
        return db
    except Exception:
        db.close(); raise


def open_review(path):
    """Open existing research data without creating tables, seeding or updating it."""
    p=Path(path).resolve(strict=True)
    if not p.is_file() or p.suffix.lower()!='.sqlite3':raise ValueError('Select an existing .sqlite3 research library')
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=5)
    try:
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA user_version').fetchone()[0]!=1 or not {'sessions','observations','definitions','capture_notes'}<= {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}:
            raise ValueError('Not a recognized Workbench research library')
        return db
    except Exception:
        db.close();raise


from contextlib import contextmanager

@contextmanager
def review_tables(path,*tables):
    """Missing library/feature is empty; malformed existing library is an error."""
    if not Path(path).exists():
        yield None
        return
    with closing(open_review(path)) as db:
        yield db if all(has_table(db,t) for t in tables) else None

def has_table(db,name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone() is not None

def store(db,data):
    digest=data.get('session_sha256')
    if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):
        raise ValueError('Session digest required')
    # Immutable snapshots. Exact repeats are ignored, growing versions are retained
    # separately and never summed as independent sessions.
    with db:
        cursor=db.execute('INSERT OR IGNORE INTO sessions VALUES (?,?,?,?,?,?)',
            (digest,data['session_start'],data['source'],int(bool(data.get('partial'))),data['session_lines'],json.dumps(data,ensure_ascii=True)))
        notes={k:data[k] for k in ('source','conditions','capture_conditions_unassigned','capture_started','capture_context','capture_warning','capture_annotations') if k in data}
        raw=json.dumps(notes,sort_keys=True,ensure_ascii=True)
        db.execute('INSERT OR IGNORE INTO capture_notes VALUES (?,?,?)',(digest,hashlib.sha256(raw.encode()).hexdigest(),raw))
        if not cursor.rowcount: return False
        for row in data['parameters']:
            db.execute('INSERT INTO observations VALUES (?,?,?,?,?)',
                       (digest,row['module'],row['ecu'],row['request'],json.dumps(row,ensure_ascii=True)))
    return True


def seed(db):
    from .research import baseline
    return sum(store(db,d) for d in (baseline(False),baseline(True),
        *(json.loads(Path(__file__).with_name('nov28_'+state+'.json').read_text(encoding='utf-8')) for state in ('off','idle'))))


def render_library(db):
    sessions=db.execute('SELECT digest,started,source,partial,line_count FROM sessions ORDER BY started,line_count,digest').fetchall()
    keys=db.execute('SELECT DISTINCT module,target,request FROM observations ORDER BY module,target,request').fetchall()
    definitions=db.execute('SELECT * FROM definitions ORDER BY module,target,request').fetchall()
    lines=['LOCAL DIAGNOSTIC KNOWLEDGE LIBRARY — OFFLINE ONLY',
           '%d immutable snapshots; %d distinct module/target/request keys' % (len(sessions),len(keys)),
           'Overlapping or growing snapshots are retained, never added together as independent response counts.',
           'No library record can authorize a live diagnostic operation.', '', 'SESSION SNAPSHOTS:']
    for digest,start,source,partial,n in sessions:
        lines.append('%s | %d lines | %s | %s | %s' %(start,n,'partial' if partial else 'not flagged partial',source,digest[:16]))
        for (raw,) in db.execute('SELECT note FROM capture_notes WHERE digest=? ORDER BY note_digest',(digest,)):
            lines.append('  Capture provenance: '+raw)
    lines+=['','IDENTITY-GATED EXISTING DEFINITIONS:']
    for module,target,request,name,unit,compat,interpretation,provenance in definitions:
        lines.append('%s %s %s: %s (%s) | %s | %s | %s'%(module,target,request,name,unit,compat,interpretation,provenance))
    lines+=['','OBSERVED REQUEST KEYS (all others raw/unverified):']
    for module,target,request in keys:
        lines.append('%s %s %s'%(module,target,request))
        for digest,raw in db.execute('SELECT digest,evidence FROM observations WHERE module=? AND target=? AND request=? ORDER BY digest',(module,target,request)):
            row=json.loads(raw); lines.append('  %s | %d replies | %s | source lines %d-%d'%(digest[:16],row['count'],row['most_common'],row['first_line'],row['last_line']))
    return '\n'.join(lines)+'\n'


def save(path,data):
    with closing(connect(path)) as db:
        seed(db)
        added=store(db,data)
        return added,render_library(db)


def library(path):
    with closing(connect(path)) as db:
        seed(db)
        return render_library(db)
