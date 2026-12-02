"""Advisory from fresh open-handle observations, not cached directory sizes."""
import time,re
from pathlib import Path

def evaluate(files,limit,now=None,previous=None):
    now=time.time() if now is None else now
    rows=[(p,s) for p,s in files.items() if re.fullmatch(r'MonProJLR_.*\.txt',Path(p).name,re.I)]
    if not rows:return {'state':'missing','warning':'No accessible Mongoose debug log observed; check logging after VIDA connects.','active_bytes':None}
    previous={} if previous is None else previous
    def changed(p,s):
        old=previous.get(p)
        return old is not None and (s[0]!=old[0] or (s[2] and old[2] and s[2]!=old[2]))
    path,st=max(rows,key=lambda pair:(changed(*pair),pair[1][1]))
    size,mtime_ns,inode=st;old=previous.get(path);age=max(0,now-mtime_ns/1e9);warnings=[]
    if old is not None and (size<old[0] or (inode and old[2] and inode!=old[2])):
        state='rotated/truncated';warnings.append('Driver log shrank or identity changed; retain original logs.')
    elif old is not None and size>old[0]:state='growing'
    elif old is None and previous:state='unknown';warnings.append('New driver log observed; growth not yet established.')
    elif age>30:
        state='stale';warnings.append('No observed growth and timestamp over 30 seconds old; if VIDA is communicating check logging. Idle is not proof of failure.')
    else:state='recent' if old is None else 'idle'
    if size>=min(24*1024*1024,limit):warnings.append('Driver log nearing/exceeding capture size threshold; preserve original separately before tail-only capture.')
    return {'state':state,'active_bytes':size,'age_seconds':round(age,1),'tail_only_risk':size>limit,'growth_bytes':None if old is None or state=='rotated/truncated' else size-old[0],'warning':' '.join(warnings)}
