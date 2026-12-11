"""Offline retained transmission evidence; no vehicle or database access."""
import math
from collections import Counter

if __package__:
    from . import fault_coverage as coverage
else:
    import fault_coverage as coverage

DIDS = ('D904','D905','D906','DA00','DA40','DA10')
RESEARCH = DIDS + ('DA07','D912','E310','DF04')
OPERATIONS = ('Identification','TCM oil candidate (raw)','TCM parameter snapshot (raw)')
LIMIT = 10000


def _list(value):
    if not isinstance(value,list) or len(value)>LIMIT or any(not isinstance(x,dict) for x in value):
        raise ValueError('Invalid or oversized recording records')
    return value


def _sequence(op):
    n=op.get('operation_sequence')
    if type(n) is not int or n<=0: raise ValueError('Invalid operation sequence')
    return n


def _finite(value):
    return type(value) in (int,float) and 0<=value<=1e9 and math.isfinite(value)


def retained_timeline(data,report,associated,engine):
    """Deduplicate only byte-equivalent copies; reject ambiguous evidence. Times are sweep starts."""
    result={'offline_only':True,'live_authorized':False,'runs':[],'snapshots':[],
            'duplicate_copies':0,'dropped_older_runs':None,'state':'withheld: evidence association gate',
            'limitations':'Elapsed times are recorded sweep starts, not simultaneous ECU readings. Gaps and missing values are not interpolated. Candidate values are not operating limits.'}
    if not associated or not isinstance(report,dict) or report.get('application')!='XC90 Workbench' or report.get('source')!='hardware': return result
    qualified={'D904':engine.d904_definition_ok(data)}
    qualified.update({did:engine.extra_definition_ok(data,did) for did in DIDS[1:]})
    result['definition_qualified']=qualified
    dropped=report.get('dropped_older_tcm_recordings',0)
    if type(dropped) is int and dropped>=0: result['dropped_older_runs']=dropped
    try:
        recent={}; ring={}; memberships={}; metadata={}; run_order=[]
        for op in _list(report.get('volvo_diagnostics',[])):
            if op.get('target')!='18' or op.get('operation') not in OPERATIONS: continue
            seq=_sequence(op)
            if seq in recent: raise ValueError('Duplicate recent sequence')
            recent[seq]=op
        total=len(recent)
        for run in _list(report.get('tcm_recordings',[])):
            rid=run.get('id')
            if type(rid) is not int or rid<=0 or rid in metadata or run.get('source')!='hardware' or run.get('operation') not in OPERATIONS[1:]: raise ValueError('Invalid run metadata')
            metadata[rid]=run; run_order.append(rid); previous_seq=0; previous_time=-1
            for op in _list(run.get('captures',[])):
                total+=1
                if total>LIMIT: raise ValueError('Too many retained operations')
                seq=_sequence(op); t=op.get('recording_elapsed_s')
                if (seq in ring or seq<=previous_seq or op.get('tcm_recording_id')!=rid or op.get('target')!='18' or op.get('operation')!=run['operation'] or op.get('source')!='hardware' or not _finite(t) or t<previous_time): raise ValueError('Ambiguous run order or membership')
                previous_seq=seq; previous_time=t; ring[seq]=op; memberships[seq]=rid
                if seq in recent:
                    if recent[seq]!=op: raise ValueError('Conflicting copies of retained operation')
                    result['duplicate_copies']+=1
            duration=run.get('actual_duration_s')
            if duration is not None and (not _finite(duration) or previous_time>duration): raise ValueError('Invalid recording duration')
        merged=dict(recent); merged.update(ring)
        # Orphan ring copies may remain after run eviction. Treat as isolated snapshots,
        # never attach them to a guessed run or plot them on another run's axis.
        per_run={rid:[] for rid in run_order}; identity_ok=False
        for seq,op in sorted(merged.items()):
            if op['operation']=='Identification': identity_ok=engine.checked_identity(op); continue
            responses=_list(op.get('responses',[])); rows=[]
            for did in DIDS:
                hits=[r for r in responses if isinstance(r.get('request'),str) and ''.join(r['request'].split()).upper()=='22'+did]
                row={'did':did,'value':None,'state':'not recorded in sweep'}
                if hits:
                    row['state']='withheld: identity, definition or response gate'
                    if len(hits)==1 and identity_ok and qualified[did] and op.get('source')=='hardware' and op.get('status')=='read complete' and hits[0].get('status')=='raw reply captured' and hits[0].get('response_id')=='18DAF118':
                        try:
                            raw=bytes.fromhex(hits[0].get('response',''))
                            if did=='D904':
                                decoded=engine.decode_d904(raw); row.update(value=decoded['celsius'],unit='°C',state=decoded['state'])
                            else: row.update(engine.decode_extra(did,raw))
                        except (ValueError,TypeError): row['state']='withheld: invalid reply shape, value or enumeration'
                rows.append(row)
            sweep={'sequence':seq,'values':rows}
            if seq in memberships:
                sweep['elapsed_s']=op['recording_elapsed_s']; per_run[memberships[seq]].append(sweep)
            else:
                sweep['orphan_recording_copy']=op.get('tcm_recording_id') is not None
                result['snapshots'].append(sweep)
        for rid in run_order:
            sweeps=per_run[rid]; values={did:[r['value'] for s in sweeps for r in s['values'] if r['did']==did and r['value'] is not None] for did in DIDS}
            result['runs'].append({'id':rid,'sweeps':sweeps,'series_summary':{did:{'count':len(v),'minimum':min(v) if v else None,'maximum':max(v) if v else None} for did,v in values.items()}})
        result['state']='offline retained recording and snapshot review'
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
        result.update(state='withheld: ambiguous or invalid retained recording evidence',runs=[],snapshots=[],duplicate_copies=0)
    return result


def vida_inventory(text,session_index):
    """Count exact TCM semantic requests in one explicit VIDA session. Raw shape only."""
    rows={did:{'attempts':0,'missing':0,'negative':0,'malformed':0,'positive_lengths':Counter()} for did in RESEARCH}
    pending={}; session=0
    def finish(thread):
        if thread in pending: rows[pending.pop(thread)]['missing']+=1
    for line in text.splitlines():
        if line.startswith('Starting new logsession:'):
            for thread in list(pending): finish(thread)
            session+=1
            if session>session_index: break
            continue
        if session!=session_index: continue
        m=coverage.LINE.fullmatch(line)
        if not m: continue
        component,thread,level,msg=m.groups()
        if component.strip()!='DiagConnection' or level!='VehCom': continue
        q=coverage.REQ.fullmatch(msg.strip())
        if q:
            finish(thread)
            target,request=q.groups()
            if target.zfill(2)=='18' and request.startswith('22') and request[2:] in rows:
                did=request[2:]; rows[did]['attempts']+=1; pending[thread]=did
            continue
        r=coverage.RESP.fullmatch(msg.strip())
        if not r or thread not in pending: continue
        did=pending[thread]
        try: raw=bytes.fromhex(r[1])
        except ValueError: raw=b''
        if raw==b'\x7f\x22\x78': continue
        pending.pop(thread); row=rows[did]
        if len(raw)==3 and raw[:2]==b'\x7f\x22': row['negative']+=1
        elif raw[:3]==bytes.fromhex('62'+did): row['positive_lengths'][len(raw)-3]+=1
        else: row['malformed']+=1
    for thread in list(pending): finish(thread)
    for row in rows.values(): row['positive_lengths']={str(k):v for k,v in sorted(row['positive_lengths'].items())}
    return {'scope':'selected VIDA session; semantic thread pairing; no engineering-unit decoding or ECU identity assertion', 'session_index':session_index,'parameters':rows}


def series_segments(run,did):
    """Return contiguous valid plotted points, including singleton segments; no gap bridging."""
    if did not in DIDS: raise ValueError('Unknown parameter')
    segments=[]; current=[]; previous=None
    for sweep in run['sweeps']:
        if previous is not None and sweep['sequence']!=previous+1 and current:
            segments.append(current); current=[]
        previous=sweep['sequence']
        row=next(r for r in sweep['values'] if r['did']==did)
        if row['value'] is None:
            if current: segments.append(current); current=[]
        else: current.append((sweep['elapsed_s'],row['value']))
    if current: segments.append(current)
    return segments


def render_timeline(result,inventory):
    lines=['','RETAINED RECORDINGS — OFFLINE',result['state'],result['limitations'],
           f"Retained runs: {len(result['runs'])}; snapshots: {len(result['snapshots'])}; duplicate copies removed: {result['duplicate_copies']}"]
    for run in result['runs']:
        lines.append(f"Run {run['id']}: {len(run['sweeps'])} sweeps")
        for did,summary in run['series_summary'].items():
            lines.append(f"  {did}: {summary['count']} candidates; range {summary['minimum']} to {summary['maximum']}" if summary['count'] else f'  {did}: unavailable')
    lines.append('VIDA semantic request inventory (raw shape only):')
    for did,row in inventory['parameters'].items():
        lines.append(f"  {did}: {row['attempts']} attempts; payload lengths {row['positive_lengths']}; missing {row['missing']}; negative {row['negative']}; malformed {row['malformed']}")
    return '\n'.join(lines)+'\n'
