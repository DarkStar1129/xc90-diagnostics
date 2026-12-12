"""Offline SQL-corroborated research. No adapter, SQL connection or live authorization."""
import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from . import fault_coverage as coverage
else:
    import fault_coverage as coverage

MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 250_000
# Fixed research scope; never interpret catalog formulas as executable code.
TCM_PART = '30774456 AB'
TCM_SOFTWARE = '31216194 AB'
TCM_VARIANT = '1323'
DIDS = ('D904', 'DF04', 'D905', 'D906', 'DA07', 'D912', 'DA10', 'DA00', 'DA40', 'E310')
FIELDS = ('block_id','identifier','parenttype','bit_offset','bits','datatype','scaling','unit','name','minrange','maxrange')
SCHEMA = {
    'variants': ('variant_id','diagnum','ecu_name'),
    'configs': ('variant_id','config_id','comm_address','can_address','address_size'),
    'config_details': ('variant_id','config_id','bus_rate'),
    'parameters': ('variant_id',)+FIELDS,
    'parameter_layout': ('variant_id','block_id','parent_block_id','identifier','sort_order','excluded','composite','freeze_frame_flag'),
    'alternate_parameters': ('variant_id',)+FIELDS,
    'readouts': ('readout_id','workshop_id','captured_at'),
    'ecu_info': ('workshop_id','ecu','diagnum','variant_id','ecu_address','ecu_status'),
    'faults': ('fault_id','readout_id','ecu','hex_value','description','status'),
    'fault_details': ('fault_id','readout_id','symptom_id','is_active'),
    'fault_counters': ('fault_id','readout_id','counter_name','value'),
    'status_identifiers': ('fault_id','readout_id','identifier','value'),
    'status': ('dataset','status','rows'),
    'freeze_frames': ('fault_id','readout_id','name','value'),
    'freeze_frame_index': ('frame_id','fault_id','readout_id','parameter_id','block_id'),
    'linked_frames': ('frame_id','fault_id','readout_id','parameter_id','block_id','name','value'),
    'enum_values': ('variant_id','block_id','identifier','compare_value','operator','label'),
}


def unique(pairs):
    result = {}
    for k,v in pairs:
        if k in result: raise ValueError('Duplicate JSON key')
        result[k] = v
    return result


class ReviewCancelled(Exception):
    """Operator cancelled an offline research job."""


def check_cancel(cancel):
    if cancel is not None and cancel():
        raise ReviewCancelled('Offline review cancelled')


class _DigestReader(io.RawIOBase):
    """Hash exactly the bytes consumed by the CSV decoder, with bounded buffering."""
    def __init__(self, source, cancel):
        self.source, self.cancel = source, cancel
        self.digest = hashlib.sha256()

    def readable(self):
        return True

    def readinto(self, buf):
        check_cancel(self.cancel)
        block = self.source.read(min(len(buf), 65536))
        self.digest.update(block)
        buf[:len(block)] = block
        return len(block)


# Explicit retention ceilings, independent of the existing archive/row admission caps.
MAX_RETAINED_ROWS = 50_000
MAX_RETAINED_CHARS = 8 * 1024 * 1024
REVIEW_IDENTIFIERS = frozenset('0X'+did for did in DIDS)
PARAMETER_DATASETS = {'parameters','alternate_parameters','parameter_layout','enum_values'}
HISTORY_DATASETS = {'faults','fault_details','fault_counters','status_identifiers','freeze_frames','freeze_frame_index','linked_frames'}


def load_catalog(path, *, scoped=False, sql_readout=None, cancel=None, progress=None):
    """Stream/hash every dataset, retaining only review-relevant rows when scoped.

    The full original status ledger and row counts are validated, including discarded
    rows. Retention overflow refuses the entire analysis, never silently truncates it.
    """
    check_cancel(cancel)
    with zipfile.ZipFile(path) as z:
        infos=z.infolist(); names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or len(names)>64 or sum(i.file_size for i in infos)>MAX_BYTES or 'manifest.json' not in names:
            raise ValueError('Invalid SQL archive bounds')
        if z.getinfo('manifest.json').file_size>1024*1024: raise ValueError('Oversized manifest')
        manifest=json.loads(z.read('manifest.json'),object_pairs_hook=unique)
        hashes=manifest.get('files')
        if manifest.get('format')!='xc90-vida-research-1' or not isinstance(hashes,dict) or set(names)!=set(hashes)|{'manifest.json'} or 'status.csv' not in hashes:
            raise ValueError('Invalid SQL archive manifest')
        rows={}; counts={}; retained=chars=0
        rid=None if sql_readout is None else str(sql_readout)
        # Resolve selected workshop before filtering ECU history; no inferred readout.
        order=sorted(hashes,key=lambda n:n!='readouts.csv')
        for step,name in enumerate(order,1):
            check_cancel(cancel)
            if not re.fullmatch('[a-z][a-z0-9_]*\\.csv',name): raise ValueError('Unexpected dataset filename')
            if progress: progress('Validating catalog dataset %d/%d' % (step,len(order)))
            key=name[:-4]; records=[]; count=0
            with z.open(name) as raw:
                digest_reader=_DigestReader(raw,cancel)
                with io.TextIOWrapper(io.BufferedReader(digest_reader),encoding='utf-8-sig',newline='') as stream:
                    reader=csv.DictReader(stream)
                    if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or not set(SCHEMA.get(key,()))<=set(reader.fieldnames): raise ValueError('Invalid dataset columns')
                    for row in reader:
                        count+=1
                        if count>MAX_ROWS or None in row or any(v is None for v in row.values()): raise ValueError('Malformed or oversized CSV')
                        if count%256==0: check_cancel(cancel)
                        if key not in SCHEMA: continue
                        if scoped:
                            if key in PARAMETER_DATASETS and (row['variant_id']!=TCM_VARIANT or row['identifier'].upper() not in REVIEW_IDENTIFIERS): continue
                            if key=='config_details' and row['variant_id']!=TCM_VARIANT: continue
                            if (key in HISTORY_DATASETS or key=='readouts') and (rid is None or row['readout_id']!=rid): continue
                            if key=='ecu_info' and not any(r['workshop_id']==row['workshop_id'] for r in rows.get('readouts',[])): continue
                            # Only fields used by the analysis, including optional status descriptions.
                            columns=SCHEMA[key]+(('name','description') if key=='status_identifiers' else ())
                            row={k:row[k] for k in columns if k in row}
                        retained+=1;chars+=sum(len(v) for v in row.values())
                        if retained>MAX_RETAINED_ROWS or chars>MAX_RETAINED_CHARS: raise ValueError('Catalog retained-data limit exceeded; use a narrower SQL export')
                        records.append(row)
                if digest_reader.digest.hexdigest()!=hashes[name]: raise ValueError('Dataset digest mismatch')
            counts[key]=count
            if key in SCHEMA: rows[key]=records
        seen=set()
        for row in rows['status']:
            k,s,n=row['dataset'],row['status'],row['rows']
            if k in seen or k=='status' or s not in ('ok','error','skipped') or not re.fullmatch(r'\d{1,10}',n): raise ValueError('Invalid dataset status')
            seen.add(k)
            if (s=='ok' and counts.get(k)!=int(n)) or (s!='ok' and k in counts): raise ValueError('Dataset status mismatch')
        if set(counts)-{'status'}-seen or 'variants' not in rows: raise ValueError('Missing dataset status or variants')
    check_cancel(cancel)
    return rows


def select_history(data, readout_id):
    if readout_id is None: return None
    matches=[r for r in data.get('readouts',[]) if r['readout_id']==str(readout_id)]
    if len(matches)!=1: raise ValueError('SQL readout missing or ambiguous')
    r=matches[0]
    return {'readout_id':r['readout_id'],'workshop_id':r['workshop_id'],'captured_at_local':r['captured_at'],
            'association':'operator-selected SQL readout; not VIN-verified or automatically bound to VIDA log'}


def variant_review(summary,data,history=None):
    index=coverage.catalog_index(data['variants']); result=[]
    for row in summary['variant_candidates']:
        p=row['diagnum']; exact=sorted(index.get(p,())); target=row['target']
        ids={v for v,_ in exact}; logged=set(row['variant_ids'])
        state='unresolved'
        if 'conflict' in row['state'] or len(exact)>1 or (logged and ids and logged!=ids): state='conflict'
        elif len(exact)==1 and 'database miss' not in row['state']: state='exact'
        near=[{'diagnum':pn,'variant_id':v,'ecu_name':name} for pn in sorted(index) if pn!=p and pn.split()[0]==p.split()[0] for v,name in sorted(index[pn])]
        fallbacks=[]; labels=set()
        if history:
            for h in data.get('ecu_info',[]):
                if h['workshop_id']!=history['workshop_id'] or h['ecu_status']!='0' or coverage.part(h['diagnum'])!=p: continue
                if row['module']!='unmapped' and h['ecu']!=row['module']: continue
                fp=coverage.part(h['variant_id'])
                if not fp: continue
                # Historical ecu_address may be a shared logical address (CEM); never use it as bus identity.
                if fp!=p:
                    for v,name in sorted(index.get(fp,())):
                        fallbacks.append({'diagnum':fp,'variant_id':v,'ecu_name':name,'historical_ecu':h['ecu'],'historical_address':h['ecu_address']})
                elif state=='exact' and len(exact)==1 and any(c['variant_id']==str(exact[0][0]) and c['comm_address'].upper()==target for c in data.get('configs',[])):
                    labels.add(h['ecu'])
        if state=='unresolved' and fallbacks: state='recorded fallback'
        elif state=='unresolved' and near: state='near-match'
        item={'target':target,'identity_request':row['identity_request'],'diagnum':p,'classification':state,
              'module':row['module'],'exact_catalog_candidates':row['catalog_candidates'],
              'near_matches':near,'recorded_fallbacks':fallbacks,'live_authorized':False}
        if row['module']=='unmapped' and len(labels)==1: item['historical_module_candidate']=next(iter(labels))
        result.append(item)
    return result


def parameter_candidates(data):
    result={}
    for did in DIDS:
        rows=[{k:r[k] for k in FIELDS} for r in data.get('parameters',[]) if r['variant_id']==TCM_VARIANT and r['identifier'].upper()=='0X'+did and r['parenttype']=='REID']
        alt=[{k:r[k] for k in FIELDS} for r in data.get('alternate_parameters',[]) if r['variant_id']==TCM_VARIANT and r['identifier'].upper()=='0X'+did and r['parenttype']=='REID']
        signatures={tuple(r[k] for k in FIELDS) for r in rows+alt}
        layouts=[r for r in data.get('parameter_layout',[]) if r['variant_id']==TCM_VARIANT and r['identifier'].upper()=='0X'+did]
        state='missing' if not rows else 'multiple or conflicting definitions; manual review' if len(signatures)!=1 or len(rows)!=1 else 'single standard definition; research only'
        result[did]={'state':state,'definitions':rows,'alternate_definitions':alt,'layout_rows':len(layouts)}
    return result


def d904_definition_ok(data):
    if not {'variants','configs','config_details','parameters','parameter_layout','alternate_parameters'}<=set(data): return False
    item=parameter_candidates(data)['D904']
    if item['state']!='single standard definition; research only': return False
    row=item['definitions'][0]
    if tuple(row[k] for k in ('block_id','bit_offset','bits','datatype','scaling','unit','name'))!=('2490077','0','16','Signed','x*1','°C','Oil temperature'): return False
    try:
        if float(row['minrange'])!=-100 or float(row['maxrange'])!=200: return False
    except ValueError: return False
    layouts=[r for r in data.get('parameter_layout',[]) if r['variant_id']==TCM_VARIANT and r['identifier'].upper()=='0XD904']
    if len(layouts)!=1 or any(layouts[0][k]!=v for k,v in {'block_id':'2490077','parent_block_id':'2490076','sort_order':'1','excluded':'0','composite':'0','freeze_frame_flag':'0'}.items()): return False
    # Require exact part and config; a fallback or similar revision never qualifies.
    if coverage.catalog_index(data['variants']).get(TCM_PART)!= {(1323,'Transmission control module, TF-80SC (GGD)')}: return False
    configs=[r for r in data.get('configs',[]) if r['variant_id']==TCM_VARIANT]
    if len(configs)!=1 or any(configs[0][k]!=v for k,v in {'config_id':'971','comm_address':'18','can_address':'18DA18F1','address_size':'29'}.items()): return False
    details=[r for r in data.get('config_details',[]) if r['variant_id']==TCM_VARIANT and r['config_id']=='971']
    return len(details)==1 and details[0]['bus_rate']=='500000'


def checked_identity(op):
    if op.get('source')!='hardware' or op.get('status')!='read complete' or op.get('target')!='18': return False
    for did,expected in [('F110',TCM_PART),('F188',TCM_SOFTWARE)]:
        rows=[r for r in op.get('responses',[]) if str(r.get('request','')).replace(' ','').upper()=='22'+did]
        if len(rows)!=1 or rows[0].get('status')!='decoded' or rows[0].get('response_id')!='18DAF118': return False
        try:
            raw=bytes.fromhex(rows[0].get('response',''))
            if len(raw)!=27 or raw[:3]!=bytes.fromhex('62'+did) or coverage.part(raw[3:].rstrip(b'\0').decode('ascii'))!=expected: return False
        except (ValueError,TypeError,UnicodeError): return False
    return True


def decode_d904(payload):
    if len(payload)!=5 or payload[:3]!=b'\x62\xd9\x04': raise ValueError('Invalid D904 reply')
    v=int.from_bytes(payload[3:],'big',signed=True)
    if not -100<=v<=200: raise ValueError('Outside catalog range')
    return {'celsius':v,'fahrenheit':round(v*1.8+32,1),'raw_data_hex':payload[3:].hex().upper(),
            'state':'catalog-backed candidate; big-endian assumed; negative encoding not physically corroborated' if v<0 else 'catalog-backed candidate; big-endian assumed'}


def transmission(data,report,associated):
    result={'parameter_candidates':parameter_candidates(data),'d904_definition_qualified':d904_definition_ok(data),'samples':[],
            'limitations':'Offline only. No new requests. Catalog range is not an operating limit; no fluid-level or service judgment.'}
    if not associated or not isinstance(report,dict) or report.get('application')!='XC90 Workbench' or report.get('source')!='hardware' or not result['d904_definition_qualified']:
        result['state']='decode withheld: evidence association or definition gate'; return result
    ops=[o for o in report.get('volvo_diagnostics',[]) if o.get('target')=='18' and o.get('operation') in ('Identification','TCM oil candidate (raw)','TCM parameter snapshot (raw)')]
    # The same-session sequence is required; do not retroactively use a later identity.
    seq=[o.get('operation_sequence') for o in ops]
    if any(type(s) is not int or s<=0 for s in seq) or len(seq)!=len(set(seq)):
        result['state']='decode withheld: ambiguous operation sequence'; return result
    identity_ok=False
    for op in sorted(ops,key=lambda o:o['operation_sequence']):
        if op['operation']=='Identification': identity_ok=checked_identity(op); continue
        sample={'sequence':op['operation_sequence'],'state':'unknown: missing or invalid identity/reply','celsius':None,'fahrenheit':None}
        rows=[r for r in op.get('responses',[]) if str(r.get('request','')).replace(' ','').upper()=='22D904']
        if identity_ok and op.get('source')=='hardware' and op.get('status')=='read complete' and len(rows)==1 and rows[0].get('status')=='raw reply captured' and rows[0].get('response_id')=='18DAF118':
            try: sample.update(decode_d904(bytes.fromhex(rows[0].get('response',''))))
            except (ValueError,TypeError): sample['state']='unknown: invalid D904 shape or range'
        result['samples'].append(sample)
    result['state']='offline retained recent-operation review; recording-ring captures not included'
    return result


def history_faults(summary,data,history):
    if history is None: return {'state':'select explicit SQL readout ID; no automatic history join','records':[]}
    rid=history['readout_id']; records=[]
    faults=[r for r in data.get('faults',[]) if r['readout_id']==rid]
    counts=Counter(r['fault_id'] for r in faults)
    code_counts=Counter((r['ecu'],r['hex_value']) for r in faults)
    for f in faults:
        key=f['fault_id']; code=f['ecu']+'-'+f['hex_value']
        if counts[key]!=1 or code_counts[(f['ecu'],f['hex_value'])]!=1:
            records.append({'code':code,'state':'duplicate historical fault; association withheld'}); continue
        details=[r for r in data.get('fault_details',[]) if r['readout_id']==rid and r['fault_id']==key]
        matching=[r for r in summary['vida_reported_faults'] if r['code']==code]
        corroborated=len(details)==1 and len(matching)==1 and details[0]['symptom_id'] in {str(s) for s in matching[0]['symptom_ids']}
        counters=[{'name':r['counter_name'],'raw_value':r['value']} for r in data.get('fault_counters',[]) if r['readout_id']==rid and r['fault_id']==key]
        status=[{'identifier':r['identifier'],'raw_value':r['value'],'name':r.get('name',''),'description':r.get('description','')} for r in data.get('status_identifiers',[]) if r['readout_id']==rid and r['fault_id']==key]
        records.append({'code':code,'state':'code and symptom corroborate selected log' if corroborated else 'historical only; symptom not corroborated',
                        'description':f['description'],'recorded_status':f['status'],'symptom_id':details[0]['symptom_id'] if len(details)==1 else None,
                        'counters':counters,'status_identifiers':status,
                        'duplicate_counter_names':sorted(k for k,n in Counter(r['name'] for r in counters).items() if n>1),
                        'duplicate_status_identifiers':sorted(k for k,n in Counter(r['identifier'] for r in status).items() if n>1)})
    return {'state':'historical records only; counter sentinels retained, no current fault-state inference','records':records}



# Conservative fixed catalog definitions for recorded reads only. No request generation.
# Zero/zero ranges are not interpreted as engineering bounds; DA07 has conflicting
# observed payload shapes and remains deliberately excluded.
EXTRA_TCM = {
    'D905': ('2490079','2490078','16','Unsigned','x*1','rpm','Output speed',0,10000),
    'D906': ('2490081','2490080','16','Unsigned','x*1','rpm','Input speed',0,10000),
    'DA00': ('2490169','2490168','16','Unsigned','x/1000','','Actual gearratio',0,70),
    'DA40': ('2490344','2490343','16','Unsigned','x/1000','','Expected gear ratio',0,70),
    'DA10': ('2490190','2490189','8','Unsigned','x&0x0f','','Expected gear',0,0),
}


def extra_definition_ok(data,did,candidates=None):
    # Reuse the exact TCM identity/configuration gate, including D904 as an
    # independent anchor. Missing optional catalog datasets fail closed.
    if did not in EXTRA_TCM or not d904_definition_ok(data): return False
    item=(candidates or parameter_candidates(data))[did]
    if item['state']!='single standard definition; research only': return False
    block,parent,bits,kind,scale,unit,name,lo,hi=EXTRA_TCM[did]
    row=item['definitions'][0]
    if tuple(row[k] for k in ('block_id','bit_offset','bits','datatype','scaling','unit','name'))!=(block,'0',bits,kind,scale,unit,name): return False
    try:
        if (float(row['minrange']),float(row['maxrange']))!=(lo,hi): return False
    except (ValueError,TypeError): return False
    layouts=[r for r in data.get('parameter_layout',[]) if r['variant_id']==TCM_VARIANT and r['identifier'].upper()=='0X'+did]
    if len(layouts)!=1 or any(layouts[0][k]!=v for k,v in {'block_id':block,'parent_block_id':parent,'sort_order':'1','excluded':'0','composite':'0','freeze_frame_flag':'0'}.items()): return False
    if did=='DA10':
        enums=[r for r in data.get('enum_values',[]) if r['variant_id']==TCM_VARIANT and r['block_id']==block and r['identifier'].upper()=='0XDA10']
        expected={(f'0x{i:02X}','1',f'Gear {i}') for i in range(1,7)}
        if len(enums)!=6 or {(r['compare_value'],r['operator'],r['label']) for r in enums}!=expected: return False
    return True


def decode_extra(did,payload):
    if did not in EXTRA_TCM: raise ValueError('Unsupported recorded parameter')
    _,_,bits,_,scale,unit,name,lo,hi=EXTRA_TCM[did]
    if len(payload)!=3+int(bits)//8 or payload[:3]!=bytes.fromhex('62'+did): raise ValueError('Unexpected reply shape')
    raw=int.from_bytes(payload[3:],'big')
    if did in ('DA00','DA40') and raw==0xffff: raise ValueError('All-ones ratio encoding unresolved')
    if scale=='x&0x0f':
        value=raw&15
        if value not in range(1,7): raise ValueError('Unmapped expected gear')
    else:
        value=raw/1000 if scale=='x/1000' else raw
        if not lo<=value<=hi: raise ValueError('Outside catalog range')
    return {'value':value,'unit':unit or ('gear' if did=='DA10' else 'ratio'),
            'name':name,'raw_data_hex':payload[3:].hex().upper(),
            'state':'catalog-backed offline candidate; big-endian assumed; not independently display-verified'}


def transmission_dashboard(data,report,associated,base):
    candidates=base['parameter_candidates']
    qualified={did:extra_definition_ok(data,did,candidates) for did in EXTRA_TCM}
    result={'offline_only':True,'live_authorized':False,'definition_qualified':qualified,
            'samples':[], 'latest_attempts':{}, 'withheld':{'DA07':'recorded payload shape and zero/zero catalog range require review',
                'D912':'competing definitions','E310':'multiple definitions','DF04':'alternate temperature not independently corroborated'},
            'limitations':'Retained recent Workbench operations only. No recording-ring or live samples; no gear, slip or shift-quality inference from absent values.'}
    if not associated or not isinstance(report,dict) or report.get('application')!='XC90 Workbench' or report.get('source')!='hardware':
        result['state']='decode withheld: evidence association gate'; return result
    ops=[o for o in report.get('volvo_diagnostics',[]) if o.get('target')=='18' and o.get('operation') in ('Identification','TCM oil candidate (raw)','TCM parameter snapshot (raw)')]
    seq=[o.get('operation_sequence') for o in ops]
    if any(type(s) is not int or s<=0 for s in seq) or len(seq)!=len(set(seq)):
        result['state']='decode withheld: ambiguous operation sequence'; return result
    identity_ok=False
    for op in sorted(ops,key=lambda o:o['operation_sequence']):
        if op['operation']=='Identification': identity_ok=checked_identity(op); continue
        for did in EXTRA_TCM:
            rows=[r for r in op.get('responses',[]) if str(r.get('request','')).replace(' ','').upper()=='22'+did]
            if not rows: continue
            sample={'did':did,'sequence':op['operation_sequence'],'value':None,'state':'withheld: identity, definition or response gate'}
            if qualified[did] and identity_ok and op.get('source')=='hardware' and op.get('status')=='read complete' and len(rows)==1 and rows[0].get('status')=='raw reply captured' and rows[0].get('response_id')=='18DAF118':
                try: sample.update(decode_extra(did,bytes.fromhex(rows[0].get('response',''))))
                except (ValueError,TypeError): sample['state']='withheld: invalid reply shape, value or enumeration'
            result['samples'].append(sample); result['latest_attempts'][did]=sample
    for sample in base['samples']:
        row={'did':'D904','sequence':sample['sequence'],'value':sample['celsius'],'unit':'°C','state':sample['state']}
        result['latest_attempts']['D904']=row
    # Explicit absence rather than zero or a stale last-good value.
    for did in ('D904',*EXTRA_TCM):
        result['latest_attempts'].setdefault(did,{'did':did,'value':None,'state':'not observed in retained operations'})
    result['state']='offline retained recent-operation review'
    return result



def render_dashboard(result):
    lines=['TF-80SC TRANSMISSION — OFFLINE SAVED EVIDENCE',
           'Candidate values only; not live, not operating limits, not simultaneous measurements.',
           result['state'], '']
    labels={'D904':'Oil temperature','D905':'Output shaft speed','D906':'Input shaft speed',
            'DA00':'Actual gear ratio','DA40':'Expected gear ratio','DA10':'Expected gear'}
    for did,label in labels.items():
        row=result['latest_attempts'].get(did,{})
        value=row.get('value')
        lines.append(f'{label} ({did}): '+(f"{value} {row.get('unit','')}" if value is not None else '—'))
        lines.append('  '+row.get('state','withheld: evidence gate')+(f" | operation {row['sequence']}" if 'sequence' in row else ''))
    lines+=['','Not decoded:']+[f'{did}: {reason}' for did,reason in result['withheld'].items()]
    lines+=['',result['limitations']]
    return '\n'.join(lines)+'\n'


def freeze_frame_review(summary,data,history):
    result={'state':'select explicit SQL readout ID; no automatic history join','records':[],
            'limitations':'Historical database values as exported, not live sensor readings. Operator-selected readout is not VIN-verified; no unit or sentinel conversion.'}
    if history is None: return result
    keys=('freeze_frames','freeze_frame_index','linked_frames')
    if not set(keys)<=set(data):
        result['state']='withheld: missing freeze-frame datasets'; return result
    rid=history['readout_id']; faults=[r for r in data.get('faults',[]) if r['readout_id']==rid]
    counts=Counter(r['fault_id'] for r in faults); code_counts=Counter((r['ecu'],r['hex_value']) for r in faults)
    rows={k:[r for r in data[k] if r['readout_id']==rid] for k in keys}
    index_counts=Counter(r['frame_id'] for r in rows['freeze_frame_index']); linked_counts=Counter(r['frame_id'] for r in rows['linked_frames'])
    result['orphan_rows']={k:sum(r['fault_id'] not in counts for r in rows[k]) for k in keys}
    result['state']='historical cross-check; inconsistent fault groups withheld'
    grouped={k:defaultdict(list) for k in keys}
    for k in keys:
        for r in rows[k]: grouped[k][r['fault_id']].append(r)
    detail_index=defaultdict(list); log_index=defaultdict(list)
    for r in data.get('fault_details',[]):
        if r['readout_id']==rid: detail_index[r['fault_id']].append(r)
    for r in summary['vida_reported_faults']: log_index[r['code']].append(r)
    for f in faults:
        fid=f['fault_id']; code=f['ecu']+'-'+f['hex_value']; item={'code':code,'fault_id':fid,'frames':[]}
        groups={k:grouped[k][fid] for k in keys}
        idx=groups['freeze_frame_index']; linked=groups['linked_frames']; plain=groups['freeze_frames']
        ident=lambda r: tuple(r[k] for k in ('frame_id','fault_id','readout_id','parameter_id','block_id'))
        val=lambda r: (r['name'],r['value'])
        if counts[fid]!=1 or code_counts[(f['ecu'],f['hex_value'])]!=1:
            item['state']='withheld: duplicate historical fault'
        elif any(not r['frame_id'] or not r['parameter_id'] or not r['block_id'] or index_counts[r['frame_id']]!=1 for r in idx) or any(linked_counts[r['frame_id']]!=1 for r in linked) or Counter(map(ident,idx))!=Counter(map(ident,linked)) or Counter(map(val,plain))!=Counter(map(val,linked)):
            item['state']='withheld: frame index, linked rows or value rows disagree'
        elif not linked:
            item['state']='no historical freeze-frame rows in selected datasets'
        else:
            details=detail_index[fid]; matches=log_index[code]
            corroborated=len(details)==1 and len(matches)==1 and details[0]['symptom_id'] in {str(s) for s in matches[0]['symptom_ids']}
            item['state']='cross-checked historical frames; code and symptom corroborate selected log' if corroborated else 'cross-checked historical frames only; symptom not corroborated'
            item['frames']=[{k:r[k] for k in ('frame_id','parameter_id','block_id','name','value')} for r in linked]
        result['records'].append(item)
    return result


def review(source,catalog,session=None,readout=None,workbench=None,sql_readout=None, *, cancel=None, progress=None):
    data=load_catalog(catalog,scoped=True,sql_readout=sql_readout,cancel=cancel,progress=progress)
    check_cancel(cancel)
    if progress: progress('Analyzing recorded VIDA evidence')
    text,partial=coverage.load_text(source)
    summary=coverage.review_text(text,partial,data['variants'],session,readout,workbench)
    history=select_history(data,sql_readout)
    association=summary.get('workbench_comparison',{}).get('association','').startswith('same VIN in selected sources;')
    # The VIDA TCM identity must corroborate the same diagnostic part and exact lookup.
    matches=[r for r in summary['variant_candidates'] if r['target']=='18' and r['identity_request']=='22F110']
    association=association and len(matches)==1 and matches[0]['diagnum']==TCM_PART and matches[0]['variant_ids']==[1323] and matches[0]['state']=='exact logged lookup candidate'
    base=transmission(data,workbench,association)
    summary['catalog_intelligence']={'format':'xc90-catalog-intelligence-1','offline_only':True,'live_authorized':False,
        'selected_sql_readout':history,'variants':variant_review(summary,data,history),'transmission':base, 'transmission_dashboard':transmission_dashboard(data,workbench,association,base),
        'fault_history':history_faults(summary,data,history), 'freeze_frames':freeze_frame_review(summary,data,history)}
    # Retained timed runs and raw VIDA semantic shape inventory are independent.
    if __package__:
        from . import transmission_timeline as timeline
    else:
        import transmission_timeline as timeline
    import sys
    inventory = timeline.vida_inventory(text, summary['session_index'])
    inventory['archive_snapshot_partial'] = partial
    summary['catalog_intelligence']['recorded_timeline'] = timeline.retained_timeline(data, workbench, association, sys.modules[__name__])
    summary['catalog_intelligence']['vida_transmission_inventory'] = inventory
    check_cancel(cancel)
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('source'); p.add_argument('--catalog',required=True); p.add_argument('--workbench'); p.add_argument('--session',type=int); p.add_argument('--readout',type=int); p.add_argument('--sql-readout',type=int); p.add_argument('--output'); a=p.parse_args(argv)
    try:
        report=review(a.source,a.catalog,a.session,a.readout,coverage.read_report(a.workbench) if a.workbench else None,a.sql_readout)
        text=json.dumps(report,indent=2,allow_nan=False)+'\n'
        if a.output:
            with Path(a.output).open('x',encoding='utf-8') as f: f.write(text)
        else: print(text,end='')
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError,zipfile.BadZipFile,csv.Error) as exc: p.exit(2,'Offline catalog review failed (%s)\n'%type(exc).__name__)
    return 0

if __name__=='__main__': raise SystemExit(main())
