"""Passive ECM candidate audit consistency review. No adapter imports or command generation.
Outputs omit VINs, raw replies, paths, file names and user text. Synthetic evidence is not
physical acceptance, and a separate reference trace is never automatically associated.
"""
import argparse
import hashlib
import json
import math
import re
import zipfile
from pathlib import Path
try:
    from .service_validation import _sample as generic_sample, _stamp
except ImportError:
    from service_validation import _sample as generic_sample, _stamp

FORMAT = 'xc90-ecm-clear-candidate-2'
MASKS = ('19020c', '19022e')
MAX_AUDIT = 1024 * 1024
MAX_EXTERNAL = 32 * 1024 * 1024


def read_bounded(path, limit):
    with Path(path).open('rb') as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError('Evidence empty or exceeds size limit')
    return data


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique_pairs(pairs):
    obj = {}
    for k, v in pairs:
        _check(k not in obj, 'Duplicate JSON key')
        obj[k] = v
    return obj


def _no_constant(value):
    raise ValueError('Nonfinite JSON value')


def sample(s):
    _check(isinstance(s, dict), 'Missing diagnostic sample')
    raw = s['raw']
    identity = s['identity']
    _check(isinstance(raw, dict) and set(raw) == {'0902','22f110','22f188','010c','010d','0142','03','07','0101',*MASKS}, 'Missing or extra sample fields')
    _check(isinstance(identity, dict) and set(identity) == {'22f110','22f188'}, 'Missing identity')
    for key, expected in (('22f110','30788964AA'),('22f188','31342618AA')):
        b = bytes.fromhex(raw[key])
        _check(len(b)==27 and b[:3]==bytes.fromhex('62'+key[2:]), 'Invalid identity length or reply')
        text = b[3:].rstrip(b'\0').decode('ascii').strip()
        _check(text == identity[key] and ''.join(text.split()).upper()==expected, 'Identity mismatch')
    # Reuse existing generic audit consistency checks for common measurements.
    g = dict(s, diag=identity['22f110'], speed_kmh=s['speed'], raw={k:v for k,v in raw.items() if k not in (*MASKS,'22f188')})
    generic_sample(g)
    _stamp(s['utc'])
    _check(isinstance(s['faults'], dict) and set(s['faults'])==set(MASKS), 'Incomplete fault mask coverage')
    states = {}
    for mask in MASKS:
        data = bytes.fromhex(raw[mask])
        requested = int(mask[-2:],16)
        _check(len(data)>=3 and data[:2]==b'\x59\x02' and (len(data)-3)%4==0 and data[2]&requested==requested, 'Invalid or incomplete ECM fault response')
        decoded = []
        for i in range(3,len(data),4):
            a,b,sub,status=data[i:i+4]
            base='%s%d%X%02X'%('PCBU'[a>>6],(a>>4)&3,a&15,b)
            decoded.append(dict(code='ECM-'+base+'%02X'%sub,base_code=base,failure_type_hex='%02X'%sub,raw_dtc_hex=data[i:i+3].hex().upper(),status_hex='%02X'%status))
        _check(s['faults'][mask]==decoded and len({d['code'] for d in decoded})==len(decoded), 'Raw and decoded ECM faults disagree')
        states[mask] = {d['code']:d['status_hex'] for d in decoded}
    return states


def review_bytes(raw, external=None):
    _check(isinstance(raw,bytes) and 0<len(raw)<=MAX_AUDIT, 'Invalid audit size')
    events=[json.loads(line,object_pairs_hook=_unique_pairs,parse_constant=_no_constant) for line in raw.splitlines() if line.strip()]
    _check(0<len(events)<=5 and all(isinstance(e,dict) and e.get('format')==FORMAT and isinstance(e.get('data'),dict) for e in events),'Unsupported audit format; expected candidate v2')
    phases=[e.get('event') for e in events]
    allowed=(['prepared'],['prepared','armed'],['prepared','armed','finished'],['prepared','armed','sent'],['prepared','armed','sent','finished'],['prepared','armed','sent','response'],['prepared','armed','sent','response','finished'])
    _check(phases in allowed,'Invalid audit event order')
    times=[_stamp(e['utc']) for e in events]
    _check(times==sorted(times),'Audit event clock reversed')
    data={e['event']:e['data'] for e in events}
    prepared=data['prepared'];b=prepared['before'];before=sample(b)
    _check(prepared.get('source')=='synthetic-driver-only' and prepared.get('conditions_user_confirmed') is True and any(before.values()),'Missing candidate source, conditions or pre-operation faults')
    ext=prepared['external']
    _check(isinstance(ext,dict) and re.fullmatch(r'[a-f0-9]{64}',str(ext.get('sha256',''))) and type(ext.get('size')) is int and 0<ext['size']<=MAX_EXTERNAL,'Invalid external evidence metadata')
    if external is not None:
        _check(isinstance(external,bytes) and len(external)==ext['size'] and hashlib.sha256(external).hexdigest()==ext['sha256'],'Pre-report hash or size mismatch')
    armed=data.get('armed')
    if armed is not None:
        sample(armed)
        _check(all(b[k]==armed[k] for k in ('vin_sha256','identity','faults','monitor','stored','pending')),'Armed sample differs from prepared state')
    sent='sent' in data
    if sent:_check(data['sent']=={'adapter_accepted':True},'Invalid sent event')
    response=data.get('response');final=data.get('finished');ack=False;negative=False;pending=None;elapsed=None
    if response is not None:
        reply=bytes.fromhex(response['reply_hex']);ack=reply==b'\x54';negative=len(reply)==3 and reply[:2]==b'\x7f\x14' and reply[2]!=0x78
        _check(reply==b'' or ack or negative,'Unsupported terminal reply')
        _check(response.get('ack') is ack and response.get('negative') is negative,'Response/acknowledgment mismatch')
        pending=response.get('pending_count');elapsed=response.get('elapsed_ms')
        _check(type(pending) is int and 0<=pending<=8,'Invalid pending count')
        _check(elapsed is None or (type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed>=0),'Invalid elapsed observation')
        _check(not ack or pending<8,'Acknowledgment after pending limit')
    after=None;not_sent=False
    if final is not None:
        _check(type(final.get('ack')) is bool and final['ack']==ack,'Final acknowledgment differs from durable response')
        _check(type(final.get('adapter_accepted')) is bool and final['adapter_accepted']==sent,'Final acceptance differs from sent event')
        if response is not None:
            _check(all(final.get(k)==response.get(k) for k in ('ack','negative','reply_hex','pending_count','completion_reason','elapsed_ms')),'Final response fields differ from durable response')
        not_sent=final.get('status')=='not sent'
        _check(not not_sent or (not sent and response is None and final.get('after') is None),'Contradictory not-sent result')
        if final.get('after') is not None:
            _check(ack and final.get('verification')=='complete in supported masks','Post-read without valid acknowledged verification')
            after=sample(final['after'])
            _check(all(final['after'][k]==b[k] for k in ('vin_sha256','identity')),'Post-read identity mismatch')
    if armed is None:state='prepared only; no armed event'
    elif not_sent:state='reported not sent'
    elif ack and after is not None:state='acknowledged; supported masks reviewed'
    elif ack:state='acknowledged; post-read missing or failed'
    elif negative:state='negative response; outcome unverified'
    elif sent:state='adapter acceptance recorded; ECU outcome unknown'
    else:state='armed; transmission may have occurred; no durable acceptance event'
    comparisons=[]
    for mask in MASKS:
        left=before[mask];right=None if after is None else after[mask]
        comparisons.append(dict(mask=mask[-2:].upper(),before_count=len(left),after_count=None if right is None else len(right),not_observed_after=None if right is None else sorted(left.keys()-right.keys()),remaining_or_returned=None if right is None else sorted(left.keys()&right.keys()),newly_observed=None if right is None else sorted(right.keys()-left.keys())))
    return dict(format='xc90-ecm-acceptance-review-1',source='synthetic-driver-only',audit_sha256=hashlib.sha256(raw).hexdigest(),events=phases,interrupted=armed is not None and final is None,adapter_accepted=sent,positive_ecm_reply=ack,negative_reply=negative,pending_count=pending,driver_exchange_ms=elapsed,recorded_state=state,comparison=comparisons,external_pre_report='hash and size match' if external is not None else 'not supplied; association unverified',recorded_voltage={'before_adapter_v':b['adapter_v'],'before_ecm_v':b['ecm_v'],'armed_adapter_v':armed['adapter_v'] if armed else None,'armed_ecm_v':armed['ecm_v'] if armed else None},physical_acceptance=False,live_authorized=False,note='Structural and raw-field consistency only. Driver acceptance is not ECU receipt. Timing is the observed driver exchange, not ECU latency. Synthetic tests cannot prove vehicle behavior. Missing is unknown; absence is not a repair.')


def review(path, external=None, reference=None):
    result=review_bytes(read_bounded(path,MAX_AUDIT), read_bounded(external,MAX_EXTERNAL) if external else None)
    if reference:
        try:from .manufacturer_service import analyze
        except ImportError:from manufacturer_service import analyze
        observations=[]
        for trace in analyze(reference):
            for e in trace['events']:
                if e['module']=='ECM' and e['operation']=='Volvo DTC clear':
                    observations.append(dict(result=e['result'],pending_count=e['pending_count'],driver_call_elapsed_s=e.get('elapsed_s'),partial_snapshot=bool(trace.get('partial_snapshot'))))
        result['reference_trace']={'observations':observations,'note':'Independent reference only; no temporal or vehicle association with this synthetic audit is established.'}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('audit');p.add_argument('--external');p.add_argument('--reference');p.add_argument('--output',required=True)
    a=p.parse_args()
    try:
        result=review(a.audit,a.external,a.reference)
        with Path(a.output).open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False)
        print('ECM candidate review written; no physical acceptance or live authorization')
    except (OSError,ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,zipfile.BadZipFile) as e:
        # Never print raw private values or paths from a malformed record.
        p.exit(2,'ECM audit review refused (%s). Check evidence integrity and selection.\n'%type(e).__name__)


if __name__=='__main__':main()
