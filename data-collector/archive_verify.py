"""Offline verifier for Collector archive format 2. Never extracts archive paths.
Checks internal consistency, not authenticity, completeness, or vehicle state.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, BadZipFile

EVIDENCE = re.compile(r'evidence/([a-f0-9]{64})/[A-Za-z0-9_.-]+\Z')
CHECKPOINT = re.compile(r'checkpoints/(\d{4,})\.json\Z')
MAX_BYTES = 256 * 1024 * 1024
MAX_CHAIN_BYTES = 512 * 1024 * 1024
MAX_MEMBERS = 10000
MAX_JSON = 16 * 1024 * 1024


def _verify_archive(path):
    def fail(message):
        raise ValueError(message)

    with ZipFile(path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) > MAX_MEMBERS or len(set(names)) != len(names):
            fail('member limit or duplicate member')
        if sum(i.file_size for i in infos) > MAX_BYTES:
            fail('uncompressed size limit exceeded')
        if any(i.is_dir() or i.flag_bits & 1 for i in infos):
            fail('directory or encrypted member not supported')
        index = {i.filename: i for i in infos}
        def read_json(n):
            if n not in index or index[n].file_size > MAX_JSON:
                fail('missing or oversized metadata')
            return json.loads(z.read(n))
        session = read_json('session.json')
        read_json('environment.json')
        summary = read_json('summary.json')
        if session.get('archive_format') != 2:
            fail('unsupported archive format')
        payloads = {n: EVIDENCE.fullmatch(n).group(1) for n in names if EVIDENCE.fullmatch(n)}
        checkpoints = sorted((int(CHECKPOINT.fullmatch(n).group(1)), n) for n in names if CHECKPOINT.fullmatch(n))
        allowed = {'session.json', 'environment.json', 'summary.json'} | set(payloads) | {n for _, n in checkpoints}
        if set(names) != allowed:
            fail('unexpected member')
        if not checkpoints or [s for s, _ in checkpoints] != list(range(1, len(checkpoints)+1)):
            fail('checkpoint sequence gap')
        if summary.get('checkpoints') != len(checkpoints):
            fail('checkpoint summary mismatch')
        # Stream rather than extract or trust path strings. ZIP CRC is checked by ZipFile.
        def add(h, n):
            with z.open(n) as f:
                for chunk in iter(lambda: f.read(65536), b''):
                    h.update(chunk)
        for n, expected in payloads.items():
            h = hashlib.sha256()
            add(h, n)
            if h.hexdigest() != expected:
                fail('payload hash mismatch')
        if summary.get('unique_payloads') != len(payloads) or summary.get('unique_bytes') != sum(index[n].file_size for n in payloads):
            fail('payload summary mismatch')
        seen = set()
        incomplete = 0
        captures = 0
        work = 0
        for sequence, n in checkpoints:
            cp = read_json(n)
            if cp.get('sequence') != sequence:
                fail('checkpoint metadata sequence mismatch')
            for row in cp['files']:
                if row.get('status') != 'captured':
                    continue
                parts = row.get('archive_parts')
                if not isinstance(parts, list) or not 1 <= len(parts) <= 512 or any(not isinstance(p, str) or p not in payloads for p in parts):
                    fail('missing or invalid chain member')
                if row.get('storage') == 'snapshot':
                    if len(parts) != 1 or row.get('archive_path') != parts[0]:
                        fail('invalid snapshot reference')
                elif row.get('storage') != 'append-chain' or row.get('archive_path') is not None:
                    fail('invalid storage type')
                size = sum(index[p].file_size for p in parts)
                if size > 32 * 1024 * 1024:
                    fail('snapshot size limit exceeded')
                work += size
                if work > MAX_CHAIN_BYTES:
                    fail('chain verification work limit exceeded')
                if size != row.get('captured_bytes'):
                    fail('chain byte count mismatch')
                h = hashlib.sha256()
                for part in parts:
                    add(h, part)
                if h.hexdigest() != row.get('sha256'):
                    fail('chain hash mismatch')
                seen.update(parts)
                captures += 1
                if row.get('tail_only') or row.get('changed_during_read') or row.get('offset') != 0 or size != row.get('source_size'):
                    incomplete += 1
        if seen != set(payloads):
            fail('unreferenced evidence member')
        missing = summary.get('missing_workbench_exports', [])
        warnings = summary.get('capture_warnings', [])
        if not isinstance(missing, list) or not isinstance(warnings, list):
            fail('invalid capture summary')
        return {'schema': 'xc90-archive-verification-1', 'integrity': 'pass',
                'producer_version': session.get('version'), 'checkpoints': len(checkpoints),
                'payloads_verified': len(payloads), 'capture_records_verified': captures,
                'partial_or_unstable_records': incomplete, 'capture_warning_count': len(warnings),
                'reported_collection_errors': summary.get('errors'),
                'missing_workbench_exports': [s for s in ('.json', '.csv') if s in missing],
                'completeness': 'not established', 'authenticity': 'not established'}


def verify_archive(path):
    try:
        return _verify_archive(path)
    except (KeyError, TypeError, AttributeError, RecursionError, OverflowError) as exc:
        raise ValueError('invalid archive metadata') from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    a = p.parse_args()
    try:
        report = verify_archive(a.archive)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, BadZipFile, RuntimeError, NotImplementedError) as exc:
        p.exit(2, f'Archive verification failed ({type(exc).__name__})\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
