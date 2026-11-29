"""SQLite online snapshot and verified recovery to a NEW file, never replace active DB."""
import sqlite3, os, time
from contextlib import closing
from pathlib import Path

REQUIRED={'sessions','observations','definitions','capture_notes'}

def readonly(path):
    p=Path(path).resolve(strict=True)
    if not p.is_file() or p.suffix.lower()!='.sqlite3':raise ValueError('Select an existing .sqlite3 file')
    return sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=5)

def check(db):
    db.execute('PRAGMA query_only=ON')
    version=db.execute('PRAGMA user_version').fetchone()[0]
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if version!=1 or not REQUIRED<=tables:raise ValueError('Not a recognized Workbench research database')
    integrity=db.execute('PRAGMA integrity_check').fetchall()
    if integrity!=[('ok',)]:raise ValueError('SQLite integrity check failed')
    if db.execute('PRAGMA foreign_key_check').fetchone():raise ValueError('Foreign-key integrity check failed')
    return {'schema_version':version,'table_count':len(tables),'integrity':'ok'}

def verify(path):
    with closing(readonly(path)) as db:return check(db)

def copy_verified(source,dest):
    """Includes committed WAL content through SQLite backup API; refuses existing targets."""
    dest=Path(dest).absolute()
    if dest.suffix.lower()!='.sqlite3':raise ValueError('Destination must end in .sqlite3')
    if any(Path(str(dest)+s).exists() for s in ('','-wal','-shm','-journal')):raise FileExistsError('Choose an unused destination; no overwrite')
    with closing(readonly(source)) as src:
        # The copy itself is checked, including all committed data. Never mutate source.
        check(src)
        with dest.open('xb'):pass
        try:
            start=time.monotonic()
            def progress(status,remaining,total):
                if time.monotonic()-start>30:raise TimeoutError('Backup did not finish within 30 seconds')
            with closing(sqlite3.connect(str(dest),timeout=5)) as out:
                src.backup(out,pages=128,progress=progress,sleep=.05)
                out.execute('PRAGMA journal_mode=DELETE');out.commit();check(out)
            result=verify(dest);result['bytes']=dest.stat().st_size;return result
        except Exception:
            for s in ('','-wal','-shm','-journal'):
                try:Path(str(dest)+s).unlink()
                except FileNotFoundError:pass
            raise
