#!/usr/bin/env python3
"""Verify built ZIPs and run their standalone offline regression suites."""
import argparse
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import release_builder as builder


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path,help='Directory produced by release_builder build')
    args=p.parse_args(argv)
    layout=builder.load_layout(builder.ROOT)
    packages=builder.prepare(builder.ROOT,layout)
    if builder.discrepancies(builder.ROOT,layout,packages):raise ValueError('Source drift; verify the exact built release checkout')
    directory=args.directory.resolve()
    checks={}
    for line in (directory/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1)
        if name in checks:raise ValueError('Duplicate checksum')
        checks[name]=digest
    if set(checks)!={p['archive'] for p in layout['packages'].values()}:raise ValueError('Unexpected checksum entries')
    with tempfile.TemporaryDirectory(prefix='xc90-verify-') as temp:
        root=Path(temp)
        for role,pkg in layout['packages'].items():
            archive=directory/pkg['archive'];raw=archive.read_bytes()
            if builder.digest(raw)!=checks[pkg['archive']]:raise ValueError('Archive SHA-256 mismatch: '+role)
            prefix=pkg['prefix']+'/'
            expected=packages[role]
            with zipfile.ZipFile(archive) as z:
                if z.namelist()!=[prefix+n for n in sorted(expected)] or z.testzip() is not None:
                    raise ValueError('Unexpected archive inventory: '+role)
                target=root/role;target.mkdir()
                for name,data in expected.items():
                    if z.read(prefix+name)!=data:raise ValueError('Archive content mismatch: '+role+'/'+name)
                    path=target/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
            env=os.environ.copy()
            for key in ('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP'):env.pop(key,None)
            home=root/('home-'+role);home.mkdir()
            env.update(HOME=str(home),USERPROFILE=str(home),LOCALAPPDATA=str(home),PYTHONDONTWRITEBYTECODE='1')
            print('Standalone '+role+' — '+pkg['archive'],flush=True)
            subprocess.run([sys.executable,'-E','-B','shared_integrity.py','--role',role],cwd=target,env=env,check=True)
            cmd=[sys.executable,'-E','-B','-m','unittest','discover']
            if role=='workbench':cmd+=['-s','tests']
            subprocess.run(cmd,cwd=target,env=env,check=True)
    print('Both extracted packages verified; standalone tests passed',flush=True)
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,subprocess.CalledProcessError,zipfile.BadZipFile) as exc:
        print('Build verification failed: '+str(exc),file=sys.stderr);raise SystemExit(1)
