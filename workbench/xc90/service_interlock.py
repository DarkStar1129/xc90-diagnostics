"""Persistent, fail-closed service interlock. Local SQLite, no transport imports.
No API to resolve uncertain operations in this candidate. Do not delete/reset the registry.
SQLite guards cooperating processes on one local filesystem, not external tools or tampering.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from .service_recovery import read_audit, classify, MAX_AUDITS, MAX_AUDIT
from .ecm_acceptance import read_bounded

SCHEMA = """CREATE TABLE operations (
 token TEXT PRIMARY KEY, vehicle TEXT NOT NULL, operation TEXT NOT NULL,
 audit_digest TEXT NOT NULL, state TEXT NOT NULL,
 CHECK(state IN ('unresolved','verified','not sent')));
CREATE UNIQUE INDEX one_unresolved ON operations(vehicle) WHERE state='unresolved';
PRAGMA user_version=1;"""


def default_path():
    from .knowledge import default_path as knowledge_path
    return knowledge_path().with_name('service-interlock.sqlite3')


def valid_hash(s):
    return isinstance(s, str) and re.fullmatch('[a-f0-9]{64}', s) is not None


def path_for(t):
    if t._injected_driver:
        if t._test_service_registry is None:
            raise ValueError('Synthetic driver requires an explicit isolated service registry')
        return Path(t._test_service_registry)
    return default_path()


def initialize(path, audits=(), reviewed=False):
    """Exclusive explicit initialization, never automatic during prepare.
    Caller must review legacy audits first. Any invalid/uncertain legacy audit blocks initialization.
    No claim of complete history; absence of a file is not proof of no prior operation.
    """
    if reviewed is not True or len(audits) > MAX_AUDITS:
        raise ValueError('Explicit legacy-history review required')
    rows = [read_audit(p) for p in audits]
    if any(r['state'] == 'unresolved' for r in rows):
        raise ValueError('Unresolved legacy audit; independent resolution required before initialization')
    if len({r['audit_sha256'] for r in rows}) != len(rows):
        raise ValueError('Duplicate legacy audit')
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # Reserve the new path atomically. If initialization crashes, the invalid file remains
    # and later access refuses rather than silently starting with empty history.
    with p.open('xb'):
        pass
    db = sqlite3.connect(str(p), timeout=2)
    try:
        db.execute('PRAGMA synchronous=FULL')
        db.executescript('BEGIN IMMEDIATE;'+SCHEMA)
        with db:
            for r in rows:
                db.execute('INSERT INTO operations VALUES(?,?,?,?,?)',
                           (uuid.uuid4().hex, r['vehicle_hash'], r['operation'], r['audit_sha256'], r['state']))
    finally:
        db.close()


@contextmanager
def access(path, write=False):
    try:
        p = Path(path).resolve(strict=True)
        if not p.is_file():
            raise ValueError('Service registry must be an existing file')
        db = sqlite3.connect(p.as_uri()+('?mode=rw' if write else '?mode=ro'), uri=True, timeout=2)
    except (OSError, sqlite3.Error):
        raise ValueError('Service registry missing or unavailable; no service write permitted') from None
    try:
        if write:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
        else:
            db.execute('PRAGMA query_only=ON')
            db.execute('BEGIN')
        if db.execute('PRAGMA user_version').fetchone() != (1,) or db.execute('PRAGMA quick_check').fetchall() != [('ok',)]:
            raise ValueError('Service registry corrupt or incompatible')
        objects = {(r[0],r[1]) for r in db.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")}
        if objects != {('table','operations'),('index','one_unresolved')}:
            raise ValueError('Unrecognized service registry schema')
        expected_sql = {stmt.split()[2] if stmt.strip().startswith('CREATE TABLE') else 'one_unresolved': stmt.strip() for stmt in SCHEMA.split(';') if stmt.strip().startswith('CREATE')}
        actual_sql = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE name IN ('operations','one_unresolved')"))
        if actual_sql != expected_sql:
            raise ValueError('Service registry schema changed')
        rows = db.execute('SELECT token,vehicle,operation,audit_digest,state FROM operations LIMIT 10001').fetchall()
        if len(rows)>10000:
            raise ValueError('Service registry requires independent archive review')
        unresolved = set()
        for token, vehicle, op, digest, state in rows:
            if not isinstance(token,str) or not re.fullmatch('[a-f0-9]{32}',token) or not valid_hash(vehicle) or not valid_hash(digest) or op not in ('ecm','generic') or state not in ('unresolved','verified','not sent'):
                raise ValueError('Malformed service registry entry')
            if state == 'unresolved':
                if vehicle in unresolved:
                    raise ValueError('Conflicting unresolved entries')
                unresolved.add(vehicle)
        yield db
        if write:
            db.commit()
    except sqlite3.Error:
        raise ValueError('Service registry busy, corrupt or unavailable; no service write permitted') from None
    finally:
        db.close()


def _revision(db, vehicle):
    rows = db.execute('SELECT token,operation,audit_digest,state FROM operations WHERE vehicle=? ORDER BY token',(vehicle,)).fetchall()
    return hashlib.sha256(json.dumps(rows,separators=(',',':')).encode('ascii')).hexdigest()


def check(path, vehicle):
    if not valid_hash(vehicle):
        raise ValueError('Invalid vehicle fingerprint')
    with access(path) as db:
        if db.execute("SELECT 1 FROM operations WHERE vehicle=? AND state='unresolved'",(vehicle,)).fetchone():
            raise ValueError('Unresolved prior service operation; independent review required; no retry')
        return _revision(db, vehicle)


def reserve(path, vehicle, operation, audit_digest, expected_revision):
    if not valid_hash(vehicle) or not valid_hash(audit_digest) or not valid_hash(expected_revision) or operation not in ('ecm','generic'):
        raise ValueError('Invalid service reservation')
    token = uuid.uuid4().hex
    with access(path, True) as db:
        if db.execute("SELECT 1 FROM operations WHERE vehicle=? AND state='unresolved'",(vehicle,)).fetchone():
            raise ValueError('Unresolved prior service operation; no retry')
        if _revision(db, vehicle)!=expected_revision:
            raise ValueError('Service history changed after preparation; new preparation required')
        db.execute('INSERT INTO operations VALUES(?,?,?,?,?)',(token,vehicle,operation,audit_digest,'unresolved'))
    return token


def require_reservation(path, token, vehicle, operation):
    with access(path) as db:
        row = db.execute('SELECT vehicle,operation,state FROM operations WHERE token=?',(token,)).fetchone()
        if row != (vehicle,operation,'unresolved'):
            raise ValueError('Missing active service reservation')


def finalize(path, token, audit):
    # Audit must be durably finished, parseable and consistent. Unknown never closes.
    raw = read_bounded(audit, MAX_AUDIT)
    row = classify(raw)
    if 'armed' not in row['events'] or row['events'][-1] != 'finished':
        raise ValueError('Reservation cannot finalize without armed and finished evidence')
    first = hashlib.sha256(raw.splitlines(keepends=True)[0]).hexdigest()
    with access(path, True) as db:
        current = db.execute('SELECT vehicle,operation,state,audit_digest FROM operations WHERE token=?',(token,)).fetchone()
        if current != (row['vehicle_hash'],row['operation'],'unresolved',first):
            raise ValueError('Service reservation mismatch')
        if row['state'] in ('verified','not sent'):
            db.execute('UPDATE operations SET state=?,audit_digest=? WHERE token=?',(row['state'],row['audit_sha256'],token))
        return row['state']


def status(path):
    with access(path) as db:
        rows = db.execute('SELECT operation,state,COUNT(*) FROM operations GROUP BY operation,state ORDER BY operation,state').fetchall()
        unresolved = db.execute("SELECT operation,audit_digest FROM operations WHERE state='unresolved' ORDER BY token").fetchall()
    return {'format':'xc90-service-interlock-status-1','counts':[{'operation':op,'state':s,'count':n} for op,s,n in rows], 'unresolved':[{'operation':op,'prepared_audit_sha256':digest} for op,digest in unresolved], 'unlock_available':False,'live_authorized':False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=('initialize','status'))
    p.add_argument('--legacy-audit', action='append', default=[])
    p.add_argument('--history-reviewed', action='store_true')
    a = p.parse_args()
    try:
        if a.action == 'initialize':
            initialize(default_path(), a.legacy_audit, a.history_reviewed)
        print(json.dumps(status(default_path()), indent=2))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, AttributeError, OverflowError):
        p.exit(2,'Service registry unavailable or unresolved. Preserve evidence; do not reset.\n')


if __name__ == '__main__':
    main()
