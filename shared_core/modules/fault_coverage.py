"""Offline Volvo fault and variant evidence review; never opens a transport or SQL connection."""
import argparse
import zipfile
import collections
import json
import re
from pathlib import Path

MAX_BYTES = 32 * 1024 * 1024
HIGH = {'10':'ECM','50':'CEM','18':'TCM','01':'BCM','1A':'DEM','32':'SAS'}
LOW = {'40':'CEM','29':'CCM','47':'UEM','46':'REM','6D':'AUD','51':'DIM',
       '45':'PDM','2E':'PSM','58':'SRS','75':'IAM'}
LINE = re.compile(r'^\d{2}:\d{2}:\d{2},\d{3}\s+\[([^]]+)\]\[([^]]+)\]\[([^]]+)\]\s*(.*)$')
REQ = re.compile(r"VehComm request: Ecu '([0-9A-F]{1,8})', Message '([0-9A-F]+)'")
RESP = re.compile(r"VehComm response: '([0-9A-F]+)'")
PART = re.compile(r'[0-9]{8} +[A-Z]{1,2}')
LOOKUP = re.compile(r'general_GetEcuId, EcuId: ([0-9 A-Z]+), Result: (\d+)')
MISS = re.compile(r"(?:No diagnumber match in CarComDB diagnumber|Diagnostic number from car missing in DB) '([0-9 A-Z]+)'")
DTC = re.compile(r"Dtc Found, Ecu: '([A-Z0-9]{1,12})', DTC: '([A-Z0-9]{4,8})', SymptomId: '(\d+)'")
VIN = re.compile(r'(?:VIN:|Vehicle identified:)\s*([A-HJ-NPR-Z0-9]{17})\b')


def part(value):
    if not isinstance(value, str): return None
    value = ' '.join(value.split())
    return value if PART.fullmatch(value) else None


def body_records(payload):
    """Only observed EE1B empty or repeated 19-byte one-record blocks; not CAN reassembly."""
    if payload == b'\xee\x1b': return []
    if not payload or len(payload) % 19: raise ValueError('Unsupported EE1B layout')
    rows = []
    for start in range(0, len(payload), 19):
        block = payload[start:start+19]
        if block[:2] != b'\xee\x1b' or block[10:] != b'\xff'*9 or block[2:4] in (b'\x00\x00', b'\xff\xff'):
            raise ValueError('Unsupported EE1B record')
        code = block[2:4].hex().upper()
        if any(r['code'] == code for r in rows): raise ValueError('Duplicate EE1B code')
        rows.append({'code':code,'raw_status_counters':block[4:10].hex().upper()})
    return rows


def uds_records(payload):
    if len(payload) < 3 or payload[:2] != b'\x59\x02' or (len(payload)-3)%4:
        raise ValueError('Unsupported 5902 layout')
    rows=[]
    for i in range(3,len(payload),4):
        b=payload[i:i+4]
        code='PCBU'[b[0]>>6]+str((b[0]>>4)&3)+b.hex().upper()[1:4]+b[2:3].hex().upper()
        # First digit already represents bits 5:4; remaining three nibbles are low nibble + second byte.
        rows.append({'code':code,'status_hex':b[3:4].hex().upper()})
    return rows


def identity(q, payload):
    if q=='22F110' and len(payload)==27 and payload.startswith(b'\x62\xf1\x10'):
        return part(payload[3:].rstrip(b'\0').decode('ascii'))
    if q=='B9F0' and len(payload)==17 and payload[:3]==b'\xf9\xf0\x00':
        # Observed packed decimal diagnostic identifier, space, ASCII revision in second seven-byte field.
        digits=payload[10:14].hex()
        rev=payload[14:17].decode('ascii')
        if re.fullmatch('[0-9]{8}',digits) and re.fullmatch(' +[A-Z]{1,2}',rev): return part(digits+rev)
    return None


def parse_log(text):
    sessions=[]; current=None; pending={}; active=False
    def new():
        return {'vins':set(),'readouts':[],'outside_readout_fault_events':0}
    for n,line in enumerate(text.splitlines(),1):
        if line.startswith('Starting new logsession:'):
            current=new(); sessions.append(current); pending.clear(); active=False; continue
        m=LINE.fullmatch(line)
        if not m: continue
        component,thread,level,msg=m.groups(); component=component.strip()
        if current is None: continue  # No guessed session boundary.
        if component in ('VehicleInformati','IdentifyVehicleW','UiBase'):
            current['vins'].update(VIN.findall(msg))
        if component=='VehicleInformati' and 'Perform complete readout' in msg:
            r={'start_line':n,'complete':False,'faults':{},'reads':{},'identities':collections.defaultdict(set),'lookups':collections.defaultdict(set),'missing':collections.Counter()}
            current['readouts'].append(r); pending.clear(); active=True; continue
        if component=='VehicleInformati' and 'Complete readout time:' in msg and active:
            r['complete']=True; r['end_line']=n; pending.clear(); active=False; continue
        if not active:
            if component=='ScriptOutputConv' and DTC.fullmatch(msg.strip()): current['outside_readout_fault_events']+=1
            continue
        if component=='CarComRepository' and level=='Event':
            hit=LOOKUP.search(msg)
            if hit and part(hit[1]) and 0<int(hit[2])<=2147483647: r['lookups'][part(hit[1])].add(int(hit[2]))
        if component in ('DiagnosticVehCom','ScriptOutputConv') and level=='Warning':
            hit=MISS.search(msg)
            if hit and part(hit[1]): r['missing'][part(hit[1])]+=1
        if component=='ScriptOutputConv' and level=='Info':
            hit=DTC.fullmatch(msg.strip())
            if hit:
                module,code,symptom=hit.groups(); r['faults'].setdefault((module,code),set()).add(int(symptom))
        if component!='DiagConnection' or level!='VehCom': continue
        hit=REQ.fullmatch(msg.strip())
        if hit:
            pending.pop(thread,None); target=hit[1].zfill(2); q=hit[2]
            if q in ('AE1B','22F110','B9F0') or re.fullmatch('1902[0-9A-F]{2}',q):
                pending[thread]=(target,q,n)
                if q=='AE1B' or q.startswith('1902'):
                    r['reads'][(target,q)]={'target':target,'request':q,'state':'unknown','records':None,'line':n}
            continue
        hit=RESP.fullmatch(msg.strip())
        if not hit or thread not in pending: continue
        target,q,start=pending[thread]
        try: payload=bytes.fromhex(hit[1])
        except ValueError: pending.pop(thread); continue
        if payload in (bytes.fromhex('7F'+q[:2]+'78'),bytes.fromhex('7E'+q[:2]+'78')): continue
        pending.pop(thread)
        if q in ('22F110','B9F0'):
            try: value=identity(q,payload)
            except (ValueError,UnicodeError): value=None
            if value: r['identities'][(target,q)].add(value)
            continue
        row=r['reads'][(target,q)]
        try: records=body_records(payload) if q=='AE1B' else uds_records(payload)
        except ValueError: continue
        row.update(state='records returned' if records else 'empty for this request',records=records,response_line=n)
        if q.startswith('1902'): row['status_availability_mask']=payload[2:3].hex().upper()
    if not sessions: raise ValueError('No explicit VIDA log session found')
    return sessions


def catalog_index(rows):
    result=collections.defaultdict(set)
    for row in rows:
        p=part(row.get('diagnum')); v=row.get('variant_id',''); name=row.get('ecu_name','')
        if p and isinstance(v,str) and re.fullmatch(r'[0-9]{1,10}',v) and 0<int(v)<=2147483647:
            # Catalog names retained only if short printable strings, not arbitrary metadata.
            if isinstance(name,str) and re.fullmatch(r'[A-Za-z0-9 (),./_+-]{1,100}',name): result[p].add((int(v),name))
    return result


def summarize(session, r, catalog=None):
    identities=[]; idx=catalog_index(catalog or [])
    for (target,q),values in sorted(r['identities'].items()):
        for p in sorted(values):
            ids=sorted(r['lookups'].get(p,())); matches=sorted(idx.get(p,()))
            if len(values)>1 or len(ids)>1 or (ids and r['missing'].get(p)) or (catalog is not None and (len(matches)>1 or (ids and matches and {v for v,_ in matches}!=set(ids)))): state='conflict; review required'
            elif r['missing'].get(p): state='unresolved: VIDA database miss'
            elif len(ids)==1: state='exact logged lookup candidate'
            elif len(matches)==1: state='exact catalog candidate; no logged lookup'
            else: state='unresolved: no exact lookup'
            identities.append(dict(module=(HIGH if q=='22F110' else LOW).get(target,'unmapped'),target=target,identity_request=q,diagnum=p,variant_ids=ids,catalog_candidates=[{'variant_id':v,'ecu_name':name} for v,name in matches],catalog_state='not supplied' if catalog is None else 'no exact part in supplied dataset' if not matches else 'exact part present',state=state))
    faults=[dict(module=m,code=m+'-'+c,symptom_ids=sorted(s)) for (m,c),s in sorted(r['faults'].items())]
    reads=[]
    for (target,q),row in sorted(r['reads'].items()):
        module=(LOW if q=='AE1B' else HIGH).get(target,'unmapped')
        records=row['records']; item=dict(row,module=module)
        if records is not None:
            item['records']=[dict(rec,code=(module+'-'+rec['code']) if module!='unmapped' else rec['code']) for rec in records]
        reads.append(item)
    reported={x['code'] for x in faults}
    observed={x['code'] for row in reads if row['module']!='unmapped' and row['records'] is not None for x in row['records']}
    return {'format':'xc90-volvo-fault-coverage-1','offline_only':True,'live_authorized':False,
            'complete_readout_marker':r['complete'],'readout_start_line':r['start_line'],'readout_end_line':r.get('end_line'),
            'vida_reported_faults':faults,'semantic_fault_reads':reads,
            'reported_vs_semantic':{'both':sorted(reported & observed),'reported_only':sorted(reported-observed),'semantic_only':sorted(observed-reported)},'variant_candidates':identities,
            'database_misses':dict(sorted(r['missing'].items())), 'catalog_supplied':catalog is not None,
            'limitations':['Historical VIDA semantic messages, not independent raw CAN validation.', 'Empty response applies only to its recorded request/mask. Missing, malformed or unobserved reads are unknown.', 'Variant candidates do not authorize decoding or live requests. Raw body status/counters are not interpreted.']}


def load_text(path):
    path=Path(path); partial=False
    if path.suffix.lower()=='.zip':
        if __package__: from .capture_archive import vehicle_log
        else: from capture_archive import vehicle_log
        raw,_,partial=vehicle_log(path)
    else:
        with path.open('rb') as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('Input exceeds 32 MiB')
    text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='strict')
    if '\x00' in text: raise ValueError('Invalid text log')
    return text,partial


def load_catalog(path):
    if __package__:
        from .vida_db import load
        _,_,data=load(path)
    else:
        from body_variants import load_sql
        data=load_sql(path)
    if 'variants' not in data: raise ValueError('Validated SQL export lacks variants dataset')
    if any(not {'diagnum','variant_id','ecu_name'}<=set(row) for row in data['variants']): raise ValueError('Variant dataset lacks required columns')
    return data['variants']


def compare_workbench(session, summary, report):
    """Compare only hardware-labeled, unique matching VINs; never emit VINs."""
    if not isinstance(report,dict) or report.get('application')!='XC90 Workbench': raise ValueError('Not a Workbench report')
    vins=report.get('vins',{})
    if not isinstance(vins,dict): raise ValueError('Invalid VIN mapping')
    values={v for v in vins.values() if isinstance(v,str) and re.fullmatch('[A-HJ-NPR-Z0-9]{17}',v)}
    if report.get('source')!='hardware' or any(not isinstance(v,str) or not re.fullmatch('[A-HJ-NPR-Z0-9]{17}',v) for v in vins.values()) or len(values)!=1 or len(session['vins'])!=1 or values!=session['vins']:
        return {'association':'not established; comparison withheld'}
    latest={}; ids={}
    ops=report.get('volvo_diagnostics',[])
    if not isinstance(ops,list): raise ValueError('Invalid operation list')
    for op in ops:
        if not isinstance(op,dict): raise ValueError('Invalid operation')
        t=op.get('target'); name=op.get('operation')
        if t not in HIGH: continue
        allowed={'10':{'ECM fault codes':'19020C','ECM broader faults':'19022E'},'18':{'TCM fault codes':'190220'},'01':{'BCM fault codes':'190220'},'1A':{'DEM fault codes':'190220'},'32':{'Target 32 fault codes':'190220'}}
        q=allowed.get(t,{}).get(name)
        if name=='Identification': q='22F110'
        if q is None: continue
        row=None
        for response in op.get('responses',[]):
            if not isinstance(response,dict): raise ValueError('Invalid response')
            if str(response.get('request','')).replace(' ','').upper()!=q: continue
            row=None
            if (op.get('status')!='read complete' or op.get('source')!='hardware' or response.get('status')!='decoded' or response.get('response_id')!='18DAF1'+t): continue
            try:
                payload=bytes.fromhex(response.get('response',''))
                row=identity(q,payload) if q=='22F110' else [HIGH[t]+'-'+r['code'] for r in uds_records(payload)]
            except (TypeError,ValueError,UnicodeError): pass
        if q=='22F110': ids[t]=row
        else: latest[(t,q)]=row
    found={c for codes in latest.values() if codes is not None for c in codes}
    reported={r['code'] for r in summary['vida_reported_faults']}
    masks=[]
    for r in summary['semantic_fault_reads']:
        t,q=r['target'],r['request']; key=(t,q)
        if not q.startswith('1902'): continue
        a=r['records']; b=latest.get(key)
        masks.append({'target':t,'request':q,'state':'not comparable' if a is None or b is None else 'same code set' if {x['code'] for x in a}==set(b) else 'different code sets'})
    matches=[]
    for r in summary['variant_candidates']:
        if r['identity_request']!='22F110': continue
        v=ids.get(r['target']); matches.append({'target':r['target'],'state':'not comparable' if v is None else 'same diagnostic part' if v==r['diagnum'] else 'different diagnostic part'})
    return {'association':'same VIN in selected sources; not proof of simultaneous conditions or authenticity',
            'shared_reported_codes':sorted(found & reported),'vida_only_reported_codes':sorted(reported-found),
            'workbench_only_reported_codes':sorted(found-reported),'exact_request_comparison':masks,'identity_comparison':matches,
            'note':'VIDA-only does not mean missed by a completed comparable read; unsupported and untested scopes remain unknown. Body and UDS reads are not merged across buses.'}


def read_report(path):
    with Path(path).open('rb') as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError('Oversized Workbench report')
    return json.loads(raw.decode('utf-8-sig'))


def review(path, catalog=None, session_index=None, readout_index=None, workbench=None):
    text,partial=load_text(path)
    return review_text(text,partial,catalog,session_index,readout_index,workbench)


def review_text(text,partial,catalog=None,session_index=None,readout_index=None,workbench=None):
    sessions=parse_log(text)
    if session_index is None:
        if len(sessions)!=1: raise ValueError('Multiple sessions: select explicit --session (1-based)')
        session_index=1
    if not 1<=session_index<=len(sessions): raise ValueError('Session out of range')
    session=sessions[session_index-1]; readouts=session['readouts']
    if readout_index is None:
        if len(readouts)!=1: raise ValueError('Select explicit --readout (1-based); no readout if zero')
        readout_index=1
    if not 1<=readout_index<=len(readouts): raise ValueError('Readout out of range')
    result=summarize(session,readouts[readout_index-1],catalog)
    result.update(session_index=session_index,readout_index=readout_index,archive_snapshot_partial=partial)
    if workbench is not None: result['workbench_comparison']=compare_workbench(session,result,workbench)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source'); p.add_argument('--catalog'); p.add_argument('--workbench'); p.add_argument('--session',type=int); p.add_argument('--readout',type=int); p.add_argument('--output'); a=p.parse_args(argv)
    try:
        result=review(a.source,load_catalog(a.catalog) if a.catalog else None,a.session,a.readout,read_report(a.workbench) if a.workbench else None)
        text=json.dumps(result,indent=2,allow_nan=False)+'\n'
        if a.output:
            with Path(a.output).open('x',encoding='utf-8') as f: f.write(text)
        else: print(text,end='')
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,AttributeError,RecursionError,zipfile.BadZipFile) as e: p.exit(2,'Offline fault coverage review failed (%s)\n'%type(e).__name__)
    return 0

if __name__=='__main__': raise SystemExit(main())
