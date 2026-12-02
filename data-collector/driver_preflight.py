"""Advisory driver-log health check from checkpoint filesystem metadata only."""
import time, re
from pathlib import Path

def evaluate(files, limit, now=None):
    now=time.time() if now is None else now
    rows=[(p,s) for p,s in files.items() if re.fullmatch(r'MonProJLR_.*\.txt',Path(p).name,re.I)]
    if not rows:return {'state':'missing','warning':'No Mongoose debug log found; check logging after VIDA connects.','active_bytes':None}
    path,st=max(rows,key=lambda pair:pair[1][1]);size,mtime_ns,_=st
    age=max(0,now-mtime_ns/1e9);warnings=[]
    if age>30:warnings.append('No recent driver log activity (over 30 seconds); if VIDA is communicating, debug logging may be off. Idle is not proof of failure.')
    if size>=min(24*1024*1024,limit):warnings.append('Driver log nearing/exceeding capture size threshold; preserve original separately before tail-only capture.')
    return {'state':'stale' if age>30 else 'recent','active_bytes':size,'age_seconds':round(age,1),'tail_only_risk':size>limit,'warning':' '.join(warnings)}
