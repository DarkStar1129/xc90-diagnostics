#!/usr/bin/env python3
"""Verify built ZIPs and run their standalone offline regression suites."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import release_builder as builder


def check_test_result(returncode, output, headless=False):
    if returncode: raise ValueError('Standalone regression failed')
    summary=re.findall(r'^OK(?: \(skipped=(\d+)\))?\s*$',output,re.M)
    if len(summary)!=1:raise ValueError('Missing or ambiguous unittest success summary')
    count=int(summary[0] or 0)
    reasons=re.findall(r" \.\.\. skipped (.+)$",output,re.M)
    if count != len(reasons):raise ValueError('Skip count mismatch')
    if count and (not headless or any(not re.fullmatch(r"['\"]Tk (?:runtime unavailable(?:: (?:tkinter|_tkinter))?|root unavailable)['\"]",r.strip()) for r in reasons)):
        raise ValueError('Unexpected skipped tests: '+str(count))
    print('Standalone skips: '+str(count),flush=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path,help='Directory produced by release_builder build')
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--require-gui',action='store_true',help='Require zero skips (default)')
    mode.add_argument('--headless',action='store_true',help='Allow only known Tk-unavailable skips')
    args=p.parse_args(argv)
    layout=builder.load_layout(builder.ROOT)
    packages=builder.prepare(builder.ROOT,layout)
    if builder.discrepancies(builder.ROOT,layout,packages):raise ValueError('Source drift; verify the exact built release checkout')
    directory=args.directory.resolve()
    expected_names={p['archive'] for p in layout['packages'].values()} | {'SHA256SUMS.txt'}
    if {p.name for p in directory.iterdir()} != expected_names or any(p.is_symlink() or not p.is_file() for p in directory.iterdir()):
        raise ValueError('Unexpected release output inventory')
    checks={}
    for line in (directory/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        if line.count('  ')!=1:raise ValueError('Malformed SHA256SUMS line')
        digest,name=line.split('  ',1)
        if not re.fullmatch(r'[0-9a-f]{64}',digest) or not name:raise ValueError('Malformed SHA256SUMS line')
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
        for role,pkg in layout['packages'].items():
            target=root/role
            env=os.environ.copy()
            for key in ('PYTHONPATH','PYTHONHOME','PYTHONSTARTUP'):env.pop(key,None)
            home=root/('home-'+role);home.mkdir()
            env.update(HOME=str(home),USERPROFILE=str(home),LOCALAPPDATA=str(home),APPDATA=str(home),PYTHONDONTWRITEBYTECODE='1')
            env['XC90_REQUIRE_TK']='0' if args.headless else '1'
            print('Standalone '+role+' — '+pkg['archive'],flush=True)
            subprocess.run([sys.executable,'-E','-s','-B','shared_integrity.py','--role',role],cwd=target,env=env,check=True)
            cmd=[sys.executable,'-E','-s','-B','-m','unittest','discover']
            if role=='workbench':cmd+=['-s','tests']
            # Verbose discovery exposes each skip reason; don't mistake a skipped GUI suite for acceptance.
            cmd.append('-v')
            result=subprocess.run(cmd,cwd=target,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
            print(result.stdout,flush=True)
            check_test_result(result.returncode,result.stdout,args.headless)

    print('Both extracted packages verified; standalone tests passed',flush=True)
    return 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except (OSError,ValueError,subprocess.CalledProcessError,zipfile.BadZipFile) as exc:
        print('Build verification failed: '+str(exc),file=sys.stderr);raise SystemExit(1)
