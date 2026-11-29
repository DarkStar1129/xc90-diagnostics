#!/usr/bin/env python3
"""Static local fingerprint of vendor installer ZIPs; never executes or extracts files."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import zipfile


def inventory(path):
    path = Path(path)
    result = {'archive': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'members': []}
    with zipfile.ZipFile(path) as z:
        for member in z.infolist():
            if not member.filename.lower().endswith('.msi') or member.is_dir():
                continue
            if member.file_size > 64 * 1024 * 1024:
                raise ValueError('MSI exceeds 64 MiB inspection limit')
            b = z.read(member)
            if not b.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
                raise ValueError('MSI is not a compound document')
            version = re.search(rb'ProductNameJ2534 MongoosePro JLRProductVersion([0-9.]{4,24})', b)
            dlls = sorted({m.decode('ascii') for m in re.findall(rb'FunctionLibrary\[INSTALLLOCATION\]([A-Za-z0-9_.-]+\.dll)', b, re.I)})
            result['members'].append({'name': member.filename, 'size': member.file_size,
                'sha256': hashlib.sha256(b).hexdigest(), 'zip_timestamp': list(member.date_time),
                'product_version_marker': version.group(1).decode() if version else None,
                'function_library_markers': dlls, 'api_04_04_marker': b'PassThruSupport.04.04' in b,
                'signature_verified': False})
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', nargs='+')
    args = parser.parse_args()
    print(json.dumps([inventory(p) for p in args.archives], indent=2))
