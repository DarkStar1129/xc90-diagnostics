"""Offline service-operation audit review and DIM metadata research. No I/O to ECUs."""
import hashlib, json, re
from datetime import datetime
from pathlib import Path

FORMAT='xc90-active-service-1'
REFERENCES=('VCC-102423-1','VCC-293463-1','VCC-157223-2')


def sri_report(data,source=''):
    rows=[]
    for r in data.get('alternate_parameters',[]):
        if r.get('variant_id')!='1267' or r.get('parenttype') not in ('REOFF','BLOFF') or 'service' not in str(r.get('name','')).casefold():continue
        meta={k:r.get(k,'') for k in ('variant_id','block_id','parent_block_id','parenttype','name','unit','bits','bit_offset','datatype','scaling','minrange','maxrange')}
        rows.append(dict(meta,definition_sha256=hashlib.sha256(json.dumps(meta,sort_keys=True).encode()).hexdigest(),observed_before=None,observed_after=None,conditions_before='',conditions_after='',observed_before_utc='',observed_after_utc=''))
    return {'format':'xc90-sri-research-1','source':source,'variant':'1267','reported_diagnum':'30786406 AA','procedure_references':list(REFERENCES),'fields':rows,'manual_observations':{'maintenance_job':'','service_date':'','odometer_miles':None,'reminder_before':'','reminder_after':'','method':'','notes':''},'note':'Offline alternate block metadata only; BLOFF is not assumed readable. No wire-format decoding or reset command. Same label may have multiple definitions; unknown is not zero.', 'guidance':['Complete actual maintenance first.','Use applicable VIDA procedure in DIM Advanced or documented external cluster procedure; verify exact model applicability.','Preserve before/after displayed reminder and any VIDA observations; note time, ignition and mileage.','Do not change configured intervals or repeat resets just to collect data.','If software operations follow reset, review the factory shutdown requirement.']}


def _stamp(value):
    t=datetime.fromisoformat(value)
    if t.tzinfo is None:raise ValueError('Audit timestamp requires timezone')
    return t


def _sample(s):
    if not isinstance(s,dict) or not re.fullmatch(r'[a-f0-9]{64}',str(s.get('vin_sha256',''))):raise ValueError('Invalid sample VIN fingerprint')
    if s.get('rpm')!=0 or s.get('speed_kmh')!=0:raise ValueError('Recorded sample is not stopped')
    if re.sub(r'\s+','',str(s.get('diag',''))).upper()!='30788964AA':raise ValueError('ECM identity differs')
    for k in ('adapter_v','ecm_v'):
        if type(s.get(k)) not in (int,float) or not 12.2<=s[k]<=14.8:raise ValueError('Sample voltage outside recorded project limits')
    for k in ('stored','pending'):
        if not isinstance(s.get(k),list) or any(not isinstance(c,str) or not re.fullmatch(r'[PCBU][0-9A-F]{4}',c) for c in s[k]):raise ValueError('Invalid DTC list')
    m=s.get('monitor');raw=s.get('raw')
    if not isinstance(m,dict) or m.get('reported_dtc_count')!=len(s['stored']):raise ValueError('Monitor count disagrees')
    if not isinstance(raw,dict) or set(raw)!={'0902','22f110','010c','010d','0142','03','07','0101'}:raise ValueError('Missing raw sample')
    def b(k):return bytes.fromhex(raw[k])
    vin=b('0902')
    if len(vin)<20 or vin[:3]!=b'\x49\x02\x01' or hashlib.sha256(vin[3:20]).hexdigest()!=s['vin_sha256']:raise ValueError('Raw VIN mismatch')
    diag=b('22f110')
    if len(diag)!=27 or diag[:3]!=b'\x62\xf1\x10' or diag[3:].rstrip(b'\x00').decode('ascii').strip()!=s['diag']:raise ValueError('Raw identity mismatch')
    if b('010c')[:4]!=b'\x41\x0c\x00\x00' or b('010d')[:3]!=b'\x41\x0d\x00':raise ValueError('Raw stopped-state mismatch')
    v=b('0142')
    if len(v)<4 or v[:2]!=b'\x41\x42' or int.from_bytes(v[2:4],'big')/1000!=s['ecm_v']:raise ValueError('Raw ECU voltage mismatch')
    for k,mode in (('stored',3),('pending',7)):
        r=b('%02x'%mode)
        if len(r)<2 or r[0]!=mode+0x40 or r[1]!=len(s[k]) or len(r)<2+r[1]*2 or any(r[2+r[1]*2:]):raise ValueError('Raw DTC count mismatch')
        codes=['%s%X%X%02X'%('PCBU'[r[i]>>6],(r[i]>>4)&3,r[i]&15,r[i+1]) for i in range(2,2+r[1]*2,2)]
        if codes!=s[k]:raise ValueError('Raw DTC mismatch')
    mraw=b('0101')
    if len(mraw)<6 or mraw[:2]!=b'\x41\x01' or mraw[2]&127!=m['reported_dtc_count'] or bool(mraw[2]&128)!=m.get('mil_on') or mraw[3:6].hex(' ')!=m.get('readiness_bytes'):raise ValueError('Raw monitor mismatch')
    return s


def review_audit(path):
    with Path(path).open('rb') as f:raw=f.read(1024*1024+1)
    return review_audit_bytes(raw)

def review_audit_bytes(raw):
    if not raw or len(raw)>1024*1024:raise ValueError('Audit must be nonempty and at most 1 MiB')
    events=[json.loads(line) for line in raw.splitlines() if line.strip()]
    if not events or len(events)>4 or any(not isinstance(e,dict) or e.get('format')!=FORMAT or not isinstance(e.get('data'),dict) for e in events):raise ValueError('Invalid audit events')
    phases=[e.get('event') for e in events]
    allowed=(['prepared'],['prepared','cancelled'],['prepared','armed'],['prepared','armed','response'],['prepared','armed','finished'],['prepared','armed','response','finished'])
    if phases not in allowed:raise ValueError('Unexpected event order')
    times=[_stamp(e['utc']) for e in events]
    if times!=sorted(times):raise ValueError('Audit event clock reversed')
    b=_sample(events[0]['data']['before']);ext=events[0]['data'].get('external',{})
    if not re.fullmatch(r'[a-f0-9]{64}',str(ext.get('sha256',''))) or type(ext.get('size')) is not int or not 0<ext['size']<=32*1024*1024 or events[0]['data'].get('conditions_user_confirmed') is not True:raise ValueError('Invalid pre-operation evidence metadata')
    if not b['stored'] and not b['pending']:raise ValueError('No pre-operation DTC')
    armed=None;after=None;ack=False;reply_seen=False
    if 'armed' in phases:
        armed=_sample(events[1]['data'])
        if any(b[k]!=armed[k] for k in ('vin_sha256','diag','stored','pending','monitor')):raise ValueError('Prepared and armed state differ')
    if 'response' in phases:
        r=events[2]['data'];reply_seen=True;ack=r.get('replies')=={'18DAF110':'44'}
        if r.get('positive_ecm_reply') is not ack:raise ValueError('Response and acknowledgment disagree')
    if 'finished' in phases:
        result=events[-1]['data']
        if reply_seen and result.get('ack')!=events[2]['data'].get('replies'):raise ValueError('Final acknowledgment differs from response')
        if result.get('after') is not None:
            after=_sample(result['after'])
            if after['vin_sha256']!=b['vin_sha256'] or after['diag']!=b['diag']:raise ValueError('Post-operation identity differs')
    not_sent='finished' in phases and events[-1]['data'].get('not_sent') is True
    if not_sent and (not reply_seen or events[-1]['data'].get('ack')!={} or after is not None or ack):raise ValueError('Inconsistent not-sent observation')
    if not_sent:status='Workbench reports stopped before transmission; no reply recorded'
    elif phases[-1]=='cancelled':status='Cancelled before arming'
    elif 'armed' not in phases:status='Prepared only; no armed event'
    elif after is None or not ack:status='Unverified outcome; rescan before any further service action'
    elif after['stored'] or after['pending']:status='ECM acknowledgment recorded; codes remain or returned'
    else:status='ECM acknowledgment recorded; stored/pending absent in post-read'
    return {'format':'xc90-active-service-review-1','sha256':hashlib.sha256(raw).hexdigest(),'events':phases,'result':status,'before_codes':{'stored':b['stored'],'pending':b['pending']},'after_codes':{'stored':after['stored'],'pending':after['pending']} if after else None,'positive_ecm_reply':ack,'external_evidence_sha256':ext['sha256'],'external_evidence_size':ext['size'],'note':'Structural and raw-field consistency only; no authenticity proof, no all-responder or permanent-code verification. Not proof of repair or inspection readiness.'}
