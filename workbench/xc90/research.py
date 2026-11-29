"""Offline VIDA evidence inventory. Raw observations never authorize live reads."""
import csv
import hashlib
import io
import re
from collections import Counter, defaultdict
from pathlib import Path
from .capture_archive import vehicle_log, MAX_LOG
from .vida_log import LINE, SESSION, REQUEST, RESPONSE

# Script identifiers and target associations observed in the Nov 27 capture.
PHASES = {'VCC-296220-1': ('ECM','10'), 'VCC-298011-1': ('TCM','18'),
          'VCC-246280-1': ('BCM','01'), 'VCC-236218-2': ('CEM','40'),
          'VCC-247820-1': ('SAS','32'), 'VCC-236163-3': ('REM','46'),
          'VCC-231980-3': ('PSM','2E'), 'VCC-247821-1': ('DEM','1A'),
          'VCC-240160-1': ('UEM','47'), 'VCC-236397-1': ('SRS','58'),
          'VCC-236000-1': ('DIM','51'), 'VCC-299087-1': ('IAM','75'),
          'VCC-236049-1': ('PDM','45'), 'VCC-236713-1': ('CCM','29')}
SCRIPT = re.compile(r"Running script: '(VCC-\d+-\d+) ([^']+)' title: '([^']+)'")
DTC = re.compile(r"Dtc Found, Ecu: '([A-Z0-9]+)', DTC: '([A-Z0-9]+)', SymptomId: '(\d+)'")
MISMATCH = re.compile(r"No diagnumber match in CarComDB diagnumber '([0-9 A-Z]+)'")


def inspect(lines, line_offset=0):
    phase = None
    pending = {}
    groups = defaultdict(lambda: {'count':0,'values':Counter()})
    stats = Counter(); targets = defaultdict(Counter); mismatches=Counter(); dtcs=set(); scripts=Counter(); identities=defaultdict(set)
    for n, line in enumerate(lines,1+line_offset):
        if SESSION.search(line):
            pending.clear(); phase=None; stats['sessions']+=1
        m=LINE.match(line)
        if not m: continue
        t,component,thread,level,msg=m.groups()
        script=SCRIPT.search(msg)
        if script and thread=='001':
            phase=PHASES.get(script[1]); scripts[script[1]+' '+script[2]+' '+script[3]]+=1
        for d in DTC.finditer(msg): dtcs.add(tuple(d.groups()))
        v=MISMATCH.search(msg)
        if v: mismatches[' '.join(v[1].split())]+=1
        req=REQUEST.search(msg)
        if req:
            ecu,request=(x.upper() for x in req.groups()); ecu=ecu.zfill(2)
            pending[thread]=(phase,ecu,request,n,t,False)
            stats['requests']+=1; targets[ecu]['requests']+=1
            continue
        if 'ParameterReadThread' in msg and 'PassThruWriteMsgs(' in msg and thread in pending:
            old=pending[thread]; pending[thread]=(*old[:-1],True)
        res=RESPONSE.search(msg)
        if not res: continue
        item=pending.get(thread)
        if not item: stats['orphan_responses']+=1; continue
        stage,ecu,request,start,when,parameter=item
        payload=res[1].upper()
        if len(payload)%2: stats['odd_responses']+=1; continue
        if len(payload)==6 and payload[:4] in ('7F'+request[:2],'7E'+request[:2]) and payload.endswith('78'):
            stats['pending_responses']+=1; continue
        pending.pop(thread)
        stats['paired_responses']+=1; targets[ecu]['paired']+=1
        if payload.startswith(('7F','7E')) and len(payload)==6:
            stats['negative_responses']+=1; targets[ecu]['negative']+=1; continue
        if request=='22F110' and payload.startswith('62F110'):
            value=bytes.fromhex(payload[6:]).rstrip(b'\x00')
            if re.fullmatch(rb'[0-9]{8} +[A-Z]{1,2}',value): identities[ecu].add(' '.join(value.decode('ascii').split()))
        # Only known script/target association, matching positive header, parameter thread.
        if not parameter or not stage or ecu!=stage[1]: continue
        if not ((len(request)==6 and request.startswith('22') and payload.startswith('62'+request[2:]) and len(payload)>6) or
                (len(request)==8 and request.startswith('A6') and request.endswith('01') and payload.startswith('E6'+request[2:6]) and len(payload)>6) or
                (len(request)==6 and request.startswith('A5') and request.endswith('01') and payload.startswith('E5'+request[2:4]) and len(payload)>4) or
                (len(request)==4 and request.startswith('B9') and payload.startswith('F9'+request[2:]) and len(payload)>4)): continue
        row=groups[(stage[0],ecu,request)]
        if not row['count']: row.update(first_line=start,first_time=when,first_response=payload)
        row['count']+=1; row['values'][payload]+=1
        row.update(last_line=n,last_time=t,last_response=payload)
    result=[]
    for (module,ecu,request),row in sorted(groups.items()):
        values=row.pop('values'); common,count=values.most_common(1)[0]
        result.append(dict(module=module,ecu=ecu,request=request,distinct=len(values),most_common=common,most_common_count=count,**row))
    return dict(stats=dict(stats),parameters=result,targets={k:dict(v) for k,v in sorted(targets.items())},
                identities={k:sorted(v) for k,v in sorted(identities.items())},mismatches=dict(mismatches),dtcs=sorted(dtcs),scripts=dict(scripts))


def load(path, session=None):
    path=Path(path)
    conditions = None
    capture_started=None; capture_context=None; annotations=[]; checkpoint_states=set()
    if path.suffix.lower()=='.zip':
        import json, zipfile
        from .capture_archive import read_member
        raw,name,partial=vehicle_log(path)
        with zipfile.ZipFile(path) as z:
            if 'session.json' in z.namelist():
                meta=json.loads(read_member(z,'session.json',1024*1024).decode('utf-8'))
                if isinstance(meta,dict) and isinstance(meta.get('conditions'),str):
                    conditions=' '.join(meta['conditions'].split())[:1000]
                if isinstance(meta,dict):
                    capture_started=meta.get('started'); capture_context=meta.get('test_context')
            for entry in sorted(z.namelist()):
                if re.fullmatch(r'checkpoints/\d{4,8}\.json',entry):
                    checkpoint=json.loads(read_member(z,entry,4*1024*1024).decode('utf-8'))
                    context=checkpoint.get('test_context') or {}
                    if isinstance(context,dict) and isinstance(context.get('engine'),str): checkpoint_states.add(context['engine'])
                    if checkpoint.get('annotation') or checkpoint.get('label') not in ('baseline','automatic','final'):
                        annotations.append({k:checkpoint.get(k) for k in ('time','label','test_context','annotation')})
    else:
        with path.open('rb') as f: raw=f.read(MAX_LOG+1)
        name=path.name; partial=False
    if len(raw)>MAX_LOG: raise ValueError('Log exceeds 32 MiB limit')
    text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
    if '\x00' in text: raise ValueError('Unsupported text log encoding')
    # A cumulative VIDA log is not one diagnostic session. Preserve absolute line numbers.
    lines=text.splitlines(keepends=True)
    boundaries=[(i, SESSION.search(line).group(1).strip()) for i,line in enumerate(lines) if SESSION.search(line)]
    if boundaries:
        choices=[stamp for _,stamp in boundaries]
        if session is not None and choices.count(session)!=1:
            raise ValueError('Session not unique or not found; available: '+', '.join(choices))
        index=choices.index(session) if session is not None else len(choices)-1
        start,stamp=boundaries[index]
        end=boundaries[index+1][0] if index+1<len(boundaries) else len(lines)
    else:
        if session is not None: raise ValueError('No named logsession in source')
        choices=[]; start=0; end=len(lines); stamp='unknown (no header)'
    selected=lines[start:end]
    # Ignore separator whitespace appended before the next session header.
    while selected and (not selected[-1].strip() or re.fullmatch(r'-+',selected[-1].strip())): selected.pop()
    end=start+len(selected)
    result=inspect(selected, start)
    result.update(session_start=stamp, available_sessions=choices, session_lines=len(selected),
                  session_sha256=hashlib.sha256(''.join(selected).replace('\r\n','\n').encode('utf-8')).hexdigest(),
                  line_start=start+1, line_end=end)
    if not result['stats'].get('requests'): raise ValueError('No VIDA diagnostic requests found')
    result.update(source=name,sha256=hashlib.sha256(raw).hexdigest(),partial=partial or not bool(boundaries))
    if capture_started is not None:
        from datetime import datetime
        result['capture_started']=capture_started
        try:
            overlaps=datetime.fromisoformat(stamp)>=datetime.fromisoformat(capture_started).replace(tzinfo=None)
        except (ValueError,TypeError): overlaps=False
        if not overlaps:
            result['capture_warning']='Selected VIDA session starts before the collector session; historical or already running. Capture conditions are not assigned to it.'
        if len(checkpoint_states)>1:
            result['capture_warning']=result.get('capture_warning','')+' Mixed engine states; use timestamped annotations, not one global engine state.'
        if conditions is not None and overlaps and len(checkpoint_states)<=1: result['conditions']=conditions
        elif conditions is not None: result['capture_conditions_unassigned']=conditions
        if capture_context is not None: result['capture_context']=capture_context
        result['capture_annotations']=annotations
    elif conditions is not None: result['capture_conditions_unassigned']=conditions
    return result


def render(data):
    p=data['parameters']; stats=data['stats']; counts=Counter(); ids=Counter()
    for row in p: counts[row['module']]+=row['count']; ids[row['module']]+=1
    lines=['OFFLINE VIDA EVIDENCE — NOT A CURRENT VEHICLE SCAN', 'Source: '+data.get('source','saved evidence'),
           'SHA-256: '+data.get('sha256','not recorded'), 'Partial/unstable snapshot: '+str(data.get('partial',False)), 'Conditions: '+data.get('conditions','not recorded in this view'),
           'Selected session: '+data.get('session_start','bundled historical session'), 'Available sessions: '+', '.join(data.get('available_sessions',[])),
           'No transport opened. Candidate names/scaling remain unverified; no live requests added.', '',
           'Requests: %d | Same-thread response pairs: %d | Negative pairs: %d' % (stats.get('requests',0),stats.get('paired_responses',0),stats.get('negative_responses',0)),
           'Same-thread pairs are not proof of a positive response. Unpaired requests may be incomplete or time out.',
           'Matched live reads: %d across %d candidate identifiers' % (sum(counts.values()),len(p))]
    if data.get('capture_warning'): lines.append('Capture warning: '+data['capture_warning'])
    for event in data.get('capture_annotations',[]):
        lines.append('Capture checkpoint (not a decoded value): '+str(event))
    for module in sorted(counts): lines.append('%s: %d responses / %d identifiers' %(module,counts[module],ids[module]))
    lines+=['','Observed diagnostic identities (positive F110 replies only):']
    for ecu,values in data['identities'].items(): lines.append('0x%s: %s' %(ecu,', '.join(values)))
    lines+=['','CarCom variant lookup warnings (not proof of module absence):']
    for part,count in sorted(data['mismatches'].items()): lines.append('%s: %d warnings' %(part,count))
    lines+=['','Logged DTCs (status/cause not established):']
    for module,code,symptom in data['dtcs']: lines.append('%s-%s | symptom ID %s' %(module,code,symptom))
    lines+=['','Raw parameter inventory (offline only; no guessed labels/units):']
    for r in p: lines.append('%s %s %s | %d replies / %d unique | sample %s | lines %d-%d' %(r['module'],r['ecu'],r['request'],r['count'],r['distinct'],r['most_common'],r['first_line'],r['last_line']))
    return '\n'.join(lines)+'\n'


def export_csv(data,path,protected=()):
    from .review import save_text
    out=io.StringIO(newline=''); fields=['module','ecu','request','count','distinct','first_line','last_line','first_time','last_time','first_response','last_response','most_common','most_common_count']
    writer=csv.DictWriter(out,fieldnames=fields); writer.writeheader(); writer.writerows(data['parameters']); save_text(path,out.getvalue(),protected)


def baseline(cold=False):
    import json
    return json.loads(Path(__file__).with_name('nov27_cold_evidence.json' if cold else 'nov27_evidence.json').read_text(encoding='utf-8'))
