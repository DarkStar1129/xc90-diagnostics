"""Discover recent Workbench exports in one explicitly selected directory.
Returns candidates only: caller must pass them to the existing capture pipeline.
No recursion, registry access, vehicle access, or automatic uploads.
"""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
import io
from pathlib import Path
import re
import stat

NAME = re.compile(r'XC90-\d{8}-\d{6}\.(json|csv)\Z', re.IGNORECASE)
CSV_HEADER = ['time_utc', 'source', 'address', 'pid', 'name', 'value', 'unit', 'elapsed_s', 'recording_id', 'sequence']
MAX_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 5000


def unsafe(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def valid_bytes(data, suffix):
    if not 0 < len(data) <= MAX_BYTES:
        return False
    text = data.decode('utf-8-sig')
    if suffix.lower() == '.json':
        obj = json.loads(text)
        return (isinstance(obj, dict) and obj.get('application') == 'XC90 Workbench'
                and obj.get('source') == 'hardware'
                and isinstance(obj.get('transport_diagnostics'), dict)
                and isinstance(obj.get('exported_utc'), str))
    if suffix.lower() == '.csv':
        reader = csv.reader(io.StringIO(text, newline=''), strict=True)
        return next(reader, None) == CSV_HEADER and all(len(row) == len(CSV_HEADER) for row in reader)
    return False


def valid_content(path):
    with path.open('rb') as f:
        return valid_bytes(f.read(MAX_BYTES + 1), path.suffix)


def discover(directory, started, *, ended=None, grace_seconds=0):
    """Use timezone-aware session bounds and file mtimes, not filename dates.

    An export with an unchanged timestamp cannot be reliably attributed to a
    session. A candidate is not proof of attribution; CSV lacks producer identity.
    Symlink checks are best effort, not a security boundary against concurrent
    adversarial filesystem changes. Use only trusted operator-selected folders.
    """
    ended = ended or datetime.now(timezone.utc)
    if started.tzinfo is None or ended.tzinfo is None or started > ended:
        raise ValueError('invalid session window')
    if type(grace_seconds) is not int or not 0 <= grace_seconds <= 60:
        raise ValueError('grace must be 0..60 seconds')
    directory = Path(directory).absolute()
    # Do not traverse an explicitly selected symlink/reparse root or ancestors.
    if any(unsafe(p.lstat()) for p in (directory, *directory.parents)):
        raise ValueError('linked directory not supported')
    if not directory.is_dir():
        raise ValueError('not a directory')
    earliest = (started - timedelta(seconds=grace_seconds)).timestamp()
    latest = (ended + timedelta(seconds=grace_seconds)).timestamp()
    candidates, rejected = [], {}
    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1
    for i, path in enumerate(directory.iterdir(), 1):
        if i > MAX_ENTRIES:
            raise ValueError('directory entry limit exceeded; use a dedicated export directory')
        if not NAME.fullmatch(path.name):
            continue
        try:
            before = path.lstat()
            if unsafe(before) or not stat.S_ISREG(before.st_mode):
                reject('not_regular'); continue
            if not earliest <= before.st_mtime <= latest:
                reject('outside_session'); continue
            if not 0 < before.st_size <= MAX_BYTES:
                reject('invalid_size'); continue
            valid = valid_content(path)
            after = path.lstat()
            if unsafe(after) or (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
                reject('changed_during_read'); continue
            if not valid:
                reject('unrecognized_content'); continue
            candidates.append(path)
        except (OSError, ValueError, UnicodeError, csv.Error, RecursionError):
            reject('unreadable_or_invalid')
    return sorted(candidates), rejected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory', type=Path)
    p.add_argument('--started', required=True, type=datetime.fromisoformat)
    p.add_argument('--ended', type=datetime.fromisoformat)
    a = p.parse_args()
    try:
        candidates, rejected = discover(a.directory, a.started, ended=a.ended)
    except (OSError, ValueError) as exc:
        p.exit(2, f'Discovery failed ({type(exc).__name__})\n')
    print(json.dumps({'candidates': [str(x) for x in candidates], 'rejected_counts': rejected,
                      'missing_suffixes': [s for s in ('.json', '.csv') if not any(x.suffix.lower() == s for x in candidates)],
                      'scope': 'candidates only; review before capture'}, indent=2))


if __name__ == '__main__':
    main()
