"""Bounded read-only collector archive reader. No extraction or vehicle access."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

MAX_LOG = 32 * 1024 * 1024
MAX_TOTAL = 256 * 1024 * 1024

def read_member(z, name, limit):
    info = z.getinfo(name)
    if info.file_size > limit:
        raise ValueError('Archive member exceeds limit: ' + name)
    return z.read(info)

def latest_rows(z):
    infos = z.infolist()
    if len(infos) > 15000 or sum(i.file_size for i in infos) > MAX_TOTAL:
        raise ValueError('Archive exceeds inspection limits')
    names = [i.filename for i in infos]
    if len(set(names)) != len(names):
        raise ValueError('Duplicate archive names')
    checkpoints = sorted((n for n in names if re.fullmatch(r'checkpoints/\d{4,8}\.json', n)), key=lambda n:int(n.split('/')[1].split('.')[0]))
    if not checkpoints:
        raise ValueError('No collector checkpoints found')
    latest = {}
    for name in checkpoints:
        data = json.loads(read_member(z, name, 4*1024*1024).decode('utf-8'))
        for row in data['files']:
            if row.get('status') == 'captured':
                latest[row['source']] = row
    return latest

def reconstruct(z, row):
    parts = row.get('archive_parts') or [row.get('archive_path')]
    if not isinstance(parts, list) or not 1 <= len(parts) <= 512:
        raise ValueError('Invalid evidence chain')
    buf = bytearray()
    for part in parts:
        if not isinstance(part, str) or not re.fullmatch(r'evidence/[0-9a-f]{64}/[A-Za-z0-9_.-]+', part):
            raise ValueError('Invalid evidence path')
        raw = read_member(z, part, MAX_LOG-len(buf))
        if hashlib.sha256(raw).hexdigest() != part.split('/')[1]:
            raise ValueError('Evidence chunk hash mismatch')
        buf.extend(raw)
    if len(buf) != row['captured_bytes'] or hashlib.sha256(buf).hexdigest() != row['sha256']:
        raise ValueError('Reconstructed snapshot hash mismatch')
    return bytes(buf)

def vehicle_log(path):
    """Pick only the vehicle-specific VIDA log, not generic duplicate VIDA.log."""
    with zipfile.ZipFile(path) as z:
        candidates = [(p,r) for p,r in latest_rows(z).items() if re.fullmatch(r'XC90(?: \(-16\))?_\d{4}_\d+\.log', re.split(r'[/\\]',p)[-1], re.I)]
        if len(candidates) != 1:
            raise ValueError('Expected exactly one vehicle-specific XC90 log; recover a selected file manually.')
        source,row = candidates[0]
        return reconstruct(z,row), re.split(r'[/\\]',source)[-1], bool(row.get('tail_only') or row.get('changed_during_read'))

def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--recover', metavar='FOLDER', type=Path)
    args=parser.parse_args()
    with zipfile.ZipFile(args.archive) as z:
        rows=latest_rows(z)
        if args.recover:
            args.recover.mkdir(parents=True,exist_ok=False)
        for i,(source,row) in enumerate(sorted(rows.items()),1):
            print('{}: {} ({} bytes{})'.format(i,source,row['captured_bytes'],', partial' if row.get('tail_only') or row.get('changed_during_read') else ''))
            if args.recover:
                name=re.sub(r'[^A-Za-z0-9_.-]','_',re.split(r'[/\\]',source)[-1])[:100]
                with (args.recover / ('%04d_' % i + name)).open('xb') as f: f.write(reconstruct(z,row))

if __name__=='__main__': main()
