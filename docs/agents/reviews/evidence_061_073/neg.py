"""Claude scratch: verify_build negative cases on disposable copies."""
import sys, shutil, zipfile, hashlib, subprocess, os, tempfile, io
from pathlib import Path
RV=Path(os.environ.get('RV','.')).resolve();SRC=Path(os.environ['BUILD_DIR'])  # checkout root; release_builder output
WB='XC90-Workbench-0.1.61-Windows10.zip';CO='XC90-Diagnostic-Data-Collector-v0.7.3.zip'
def sums(d):
    (d/'SHA256SUMS.txt').write_text(''.join('%s  %s\n'%(hashlib.sha256((d/n).read_bytes()).hexdigest(),n) for n in sorted([WB,CO])),encoding='utf-8')
def rezip(d,name,mutate):
    src=zipfile.ZipFile(d/name);items=[(i,src.read(i)) for i in src.infolist()];src.close()
    items=mutate(items);buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for i,data in items:z.writestr(i,data)
    (d/name).write_bytes(buf.getvalue())
cases={
 'corrupt workbench zip':lambda d:(d/WB).write_bytes(b'broken'),
 'missing SHA256SUMS':lambda d:(d/'SHA256SUMS.txt').unlink(),
 'malformed SHA256SUMS line':lambda d:(d/'SHA256SUMS.txt').write_text('nonsense\n'),
 'checksum names unknown file':lambda d:(d/'SHA256SUMS.txt').write_text((d/'SHA256SUMS.txt').read_text()+'00  other.zip\n'),
 'duplicate checksum line':lambda d:(d/'SHA256SUMS.txt').write_text((d/'SHA256SUMS.txt').read_text()*2),
 'extra output file':lambda d:(d/'notes.txt').write_text('x'),
 'subdirectory in output':lambda d:(d/'sub').mkdir(),
 'symlinked archive':lambda d:((d/CO).unlink(),(d/CO).symlink_to(SRC/CO)),
 'missing collector archive':lambda d:(d/CO).unlink(),
 'not a zip, checksum rewritten':lambda d:((d/CO).write_bytes(b'PK not zip'),sums(d)),
 'extra zip member, checksum rewritten':lambda d:(rezip(d,WB,lambda it:it+[(it[0][0].filename.split('/')[0]+'/xc90/extra.py',b'x=1')]),sums(d)),
 'changed member content, checksum rewritten':lambda d:(rezip(d,CO,lambda it:[(i,(b if not i.filename.endswith('task_controller.py') else b+b'\n#x')) for i,b in it]),sums(d)),
 'missing member, checksum rewritten':lambda d:(rezip(d,WB,lambda it:[x for x in it if not x[0].filename.endswith('xc90/offline_registry.py')]),sums(d)),
 'path traversal member, checksum rewritten':lambda d:(rezip(d,CO,lambda it:it+[('../evil.py',b'x')]),sums(d)),
}
for name,mut in cases.items():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t)/'out';shutil.copytree(SRC,d)
        try:mut(d)
        except Exception as e:print('SETUP FAIL',name,e);continue
        p=subprocess.run([sys.executable,'tools/release/verify_build.py',str(d),'--headless'],cwd=RV,capture_output=True,text=True,timeout=300,env=dict(os.environ,DISPLAY=''))
        ran='Standalone collector' in p.stdout
        last=(p.stderr.strip().splitlines() or p.stdout.strip().splitlines() or [''])[-1]
        print('%-45s exit=%d tests_started=%s | %s'%(name,p.returncode,ran,last[:110]))
