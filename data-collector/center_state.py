"""Local GUI preferences: no source paths or bypass permissions in presets/history."""
import json, datetime, os
from pathlib import Path
from tempfile import NamedTemporaryFile
KEYS={'server','backend','ids','body','service','skip'}
def path_for(root):return Path(root)/'CenterSettings.json'
def load(path):
    p=Path(path)
    if not p.exists():return {'presets':{},'history':[],'theme':'Light'}
    if p.stat().st_size>256*1024:raise ValueError('Settings too large')
    d=json.loads(p.read_text(encoding='utf-8'))
    if not isinstance(d,dict) or not isinstance(d.get('presets'),dict) or not isinstance(d.get('history'),list):raise ValueError('Invalid center settings')
    return d

def save(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode='w',encoding='utf-8',dir=str(p.parent),delete=False) as f:
        tmp=Path(f.name);json.dump(data,f,indent=2)
    try:os.replace(str(tmp),str(p))
    finally:
        if tmp.exists():tmp.unlink()
def preset(data,name,values):
    name=name.strip()
    if not name or len(name)>60 or len(data['presets'])>=40 and name not in data['presets']:raise ValueError('Preset name or count limit')
    data['presets'][name]={k:values[k] for k in KEYS if k in values};return data

def record(data,task,code):
    data['history']=(data['history']+[{'task':task,'exit_code':code,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}])[-100:];return data
