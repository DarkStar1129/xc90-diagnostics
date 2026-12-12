"""Offline release consistency check for the declared shared modules.

This is a packaging/drift check, not a signature or protection against tampering.
No imports of the checked modules, adapter access, or file modification.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

FORMAT = 'xc90-shared-modules-1'
CONTRACT = 'SHARED_MODULES.json'
# The only allowed paths are maintained here, not taken from an input manifest.
MODULES = (
    'capture_archive.py', 'catalog_intelligence.py', 'fault_coverage.py', 'ecm_acceptance.py', 'export_association.py',
    'manufacturer_service.py', 'postdrive.py', 'profile_filter.py',
    'recorded_body.py', 'runtime_preflight.py', 'service_evidence.py',
    'service_recovery.py', 'service_validation.py', 'trace_index.py',
    'unified_session.py', 'shared_integrity.py', 'test_shared_integrity.py', 'test_catalog_intelligence067.py', 'test_transmission_freeze068.py', 'transmission_timeline.py', 'test_timeline069.py', 'test_catalog_stream070.py',
)
ROOT_MODULES = ('runtime_preflight.py', 'shared_integrity.py')
DIVERGENT = ('body_variants.py', 'readout_diff.py', 'service_bundle.py')
LIMIT = 4 * 1024 * 1024


def relative_path(role, name):
    if role not in ('workbench', 'collector') or name not in MODULES:
        raise ValueError('Unknown package role or shared module')
    if role == 'collector' or name in ROOT_MODULES:
        return Path(name)
    return Path('tests' if name in ('test_shared_integrity.py', 'test_catalog_intelligence067.py', 'test_transmission_freeze068.py', 'test_timeline069.py', 'test_catalog_stream070.py') else 'xc90') / name


def read_source(root, relative, limit=LIMIT):
    p = Path(root)
    if p.is_symlink():
        raise ValueError('Symlink package root')
    for part in Path(relative).parts:
        p = p / part
        if p.is_symlink():
            raise ValueError('Symlink package member')
    if not p.is_file():
        raise ValueError('Missing package member')
    with p.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Oversized package member')
    return data


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate contract key')
        result[key] = value
    return result


def load_contract(root):
    data = json.loads(read_source(root, CONTRACT, 32768).decode('utf-8'),
                      object_pairs_hook=unique_object)
    if (not isinstance(data, dict) or set(data) != {'format', 'sha256', 'divergent'}
            or data['format'] != FORMAT or data['divergent'] != list(DIVERGENT)
            or not isinstance(data['sha256'], dict) or set(data['sha256']) != set(MODULES)
            or not all(isinstance(h, str) and re.fullmatch('[0-9a-f]{64}', h)
                       for h in data['sha256'].values())):
        raise ValueError('Invalid shared module contract')
    return data


def check_package(root, role):
    if role not in ('workbench', 'collector'):
        raise ValueError('Unknown package role')
    result = {'role': role, 'checked': 0, 'errors': [], 'ok': False}
    try:
        contract = load_contract(root)
    except (OSError, ValueError, TypeError):
        result['errors'].append('Missing or invalid shared module contract')
        return result
    for name in MODULES:
        try:
            actual = hashlib.sha256(read_source(root, relative_path(role, name))).hexdigest()
        except (OSError, ValueError):
            result['errors'].append(name + ': missing or unreadable')
            continue
        result['checked'] += 1
        if actual != contract['sha256'][name]:
            result['errors'].append(name + ': hash mismatch')
    result['ok'] = not result['errors'] and result['checked'] == len(MODULES)
    return result


def check_pair(workbench, collector):
    a = check_package(workbench, 'workbench')
    b = check_package(collector, 'collector')
    same_contract = False
    if a['ok'] and b['ok']:
        try:
            same_contract = load_contract(workbench) == load_contract(collector)
        except (OSError, ValueError, TypeError):
            pass
    return {'workbench': a, 'collector': b, 'same_contract': same_contract,
            'ok': a['ok'] and b['ok'] and same_contract}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('workbench', 'collector'), required=True)
    parser.add_argument('--peer', type=Path, help='Optional other extracted package directory')
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent
    if args.peer is not None:
        roots = (root, args.peer) if args.role == 'workbench' else (args.peer, root)
        result = check_pair(*roots)
    else:
        result = check_package(root, args.role)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
