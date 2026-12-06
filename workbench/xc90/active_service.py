"""One-shot experimental generic emissions clear. No arbitrary write interface.
The ordinary read allowlists remain unchanged. No SRI or manufacturer writes.
"""
import hashlib, json, math, os, re, time
from pathlib import Path
from .obd import decode_pid, decode_dtcs, decode_monitor, decode_vin
from .volvo_uds import decode_response
from .session import stamp
from . import service_interlock as recovery

RESPONSE=0x18DAF110
SCOPE='Functional generic emissions broadcast; only ECM responder 18DAF110 is configured for verification. Other emissions ECUs may act. Not all-module Volvo clearing.'
CONFIRM='CLEAR EMISSIONS'
MAX_EVIDENCE=32*1024*1024
MIN_V,MAX_V=12.2,14.8  # conservative project limits, not manufacturer specifications


def voltage(t):
    v=t.voltage()
    if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) or not MIN_V<=v<=MAX_V:
        raise ValueError('Adapter supply outside project limits 12.2–14.8 V or unavailable; no clear authorized')
    return v


def guard(t):
    from .j2534 import J2534
    if type(t) is not J2534 or "generic_emissions_clear" not in type(t).service_capabilities:
        raise ValueError("Transport lacks explicit Windows J2534 service capability")
    if (t.source!='hardware' or t.can_bits!=29 or t.baud!=500000 or t.channel is None or
        t.request_id!=0x18DB33F1 or t.filter_pairs!=[(RESPONSE,0x18DA10F1)]):
        raise ValueError('Requires open hardware XC90 29-bit/500k profile with recorded ECM filter')
    if t._service_quarantined or t._any_service_write_attempted or getattr(t,'_service_clear_attempted',False):raise ValueError('Clear already attempted on this connection; no automatic or same-connection retry')


def available(t):
    try:guard(t)
    except (ValueError, AttributeError):return False
    return True

def check_stop(stop):
    if stop is not None and stop.is_set():raise ValueError('Operation stopped; no further requests')


def sample(t,vin,stop=None):
    """Fresh independent reads, never cached dashboard values."""
    raw={}
    def read(p,uds=False):
        check_stop(stop)
        replies=t.uds_request(0x10,p,timeout=3,stop=stop) if uds else t.request(p,timeout=2)
        if set(replies)!={RESPONSE}:raise ValueError('Missing or unexpected responder for '+p.hex())
        b=replies[RESPONSE];raw[p.hex()]=b.hex();return b
    v=voltage(t)
    if decode_vin(read(b'\x09\x02'))!=vin:raise ValueError('Fresh VIN does not match typed vehicle VIN')
    p=b'\x22\xf1\x10';diag=decode_response(0x10,p,read(p,True))['value']
    if re.sub(r'\s+','',diag).upper()!='30788964AA':raise ValueError('ECM diagnostic identity differs from recorded XC90 variant')
    stored=decode_dtcs(read(b'\x03'),3);pending=decode_dtcs(read(b'\x07'),7)
    monitor=decode_monitor(read(b'\x01\x01'))
    rpm=decode_pid(0x0c,read(b'\x01\x0c'))['value'];speed=decode_pid(0x0d,read(b'\x01\x0d'))['value']
    ecu_v=decode_pid(0x42,read(b'\x01\x42'))['value']
    if rpm!=0 or speed!=0:raise ValueError('Engine must be stopped and vehicle stationary')
    if not MIN_V<=ecu_v<=MAX_V:raise ValueError('ECM supply outside project limits')
    if monitor['reported_dtc_count']!=len(stored):raise ValueError('Stored DTC count differs from monitor report')
    return {'utc':stamp(),'vin_sha256':hashlib.sha256(vin.encode('ascii')).hexdigest(),'diag':diag,
            'adapter_v':v,'ecm_v':ecu_v,'rpm':rpm,'speed_kmh':speed,'stored':stored,'pending':pending,'monitor':monitor,'raw':raw}


def digest_file(path):
    p=Path(path)
    with p.open('rb') as f:data=f.read(MAX_EVIDENCE+1)
    if not data or len(data)>MAX_EVIDENCE:raise ValueError('External diagnostic evidence must be nonempty and at most 32 MiB')
    return {'name':p.name,'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'note':'User-selected external pre-service report; contents not authenticated or completeness-checked. Retain original.'}


def append(path,event,data,create=False):
    with Path(path).open('x' if create else 'r+',encoding='utf-8') as f:
        if not create:f.seek(0,os.SEEK_END)
        f.write(json.dumps({'format':'xc90-active-service-1','event':event,'utc':stamp(),'data':data},allow_nan=False,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())


class Prepared:
    def __init__(self,t,vin,log,before,external,external_path):
        self.transport=t;self.epoch=t.connection_epoch;self.vin=vin;self.log=Path(log);self.before=before;self.external=external;self.external_path=Path(external_path);self.when=time.monotonic();self.used=False;self.prepared_hash=hashlib.sha256(self.log.read_bytes()).hexdigest()


def prepare(t,vin,external_path,log,attested=False,stop=None):
    guard(t)
    with t.exclusive():
        return _prepare(t,vin,external_path,log,attested,stop)


def _prepare(t,vin,external_path,log,attested=False,stop=None):
    guard(t)
    if attested is not True:raise ValueError('Confirm Park, parking brake, ignition II, engine off, supported battery and saved full VIDA evidence')
    vin=vin.strip().upper()
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',vin):raise ValueError('Enter exact 17-character vehicle VIN')
    if Path(log).exists():raise FileExistsError('Select a NEW audit JSONL file')
    registry=recovery.path_for(t)
    revision=recovery.check(registry,hashlib.sha256(vin.encode('ascii')).hexdigest())
    external=digest_file(external_path)
    before=sample(t,vin,stop)
    if not before['stored'] and not before['pending']:raise ValueError('No generic DTCs observed; unnecessary clear refused')
    check_stop(stop)
    append(log,'prepared',{'scope':SCOPE,'before':before,'external':external,'conditions_user_confirmed':True,'limits_v':[MIN_V,MAX_V]},True)
    p=Prepared(t,vin,log,before,external,external_path)
    p.registry=registry
    p.registry_revision=revision
    return p


def execute(p,t,confirmation,stop=None):
    guard(t)
    with t.exclusive():
        return _execute(p,t,confirmation,stop)


def _execute(p,t,confirmation,stop=None):
    """Never retries. If a native write raises, ECU effect is unknown."""
    if not isinstance(p,Prepared) or p.used or p.transport is not t:raise ValueError('Invalid or consumed preparation')
    p.used=True
    if t.connection_epoch!=p.epoch:raise ValueError('Connection changed; no clear sent')
    if confirmation!=CONFIRM:raise ValueError('Explicit confirmation required')
    guard(t)
    if time.monotonic()-p.when>120:raise ValueError('Preparation expired; no clear sent')
    if p.log.stat().st_size>1024*1024 or hashlib.sha256(p.log.read_bytes()).hexdigest()!=p.prepared_hash:raise ValueError('Prepared audit changed; no clear sent')
    if digest_file(p.external_path)!=p.external:raise ValueError('Original external evidence changed; no clear sent')
    fresh=sample(t,p.vin,stop)
    if any(fresh[k]!=p.before[k] for k in ('vin_sha256','diag','stored','pending','monitor')):raise ValueError('Diagnostic state changed; start a new reviewed preparation')
    check_stop(stop)
    if t.connection_epoch!=p.epoch:raise ValueError('Connection changed during recheck')
    if time.monotonic()-p.when>120:raise ValueError('Preparation expired during recheck')
    # Durable evidence before the single possible write, then final safety observations.
    if digest_file(p.external_path)!=p.external:raise ValueError('Original external evidence changed during recheck; no clear sent')
    if hashlib.sha256(p.log.read_bytes()).hexdigest()!=p.prepared_hash:raise ValueError('Prepared audit changed during recheck')
    if recovery.path_for(t)!=p.registry:raise ValueError('Service registry changed')
    p.ticket=recovery.reserve(p.registry,p.before['vin_sha256'],'generic',p.prepared_hash,p.registry_revision)
    append(p.log,'armed',fresh)
    check_stop(stop);voltage(t)
    if time.monotonic()-p.when>120 or t.connection_epoch!=p.epoch:raise ValueError('Preparation expired or connection changed after arming')
    result={'status':'Uncertain: write not verified','scope':SCOPE,'audit':str(p.log),'ack':None,'after':None}
    quarantine=True
    try:
        # The transport sets its attempt flag BEFORE entering the native write path.
        prior=t.request_count
        t._generic_armed=p
        replies=t._clear_emissions_once(stop=stop)
        not_sent=(t.request_count==prior or (t.request_count==prior+1 and t.request_records[-1].get("phase")=="stopped before transmission")) and not replies
        result['ack']={format(a,'X'):b.hex() for a,b in replies.items()}
        ack=set(replies)=={RESPONSE} and replies[RESPONSE]==b'\x44'
        append(p.log,'response',{'replies':result['ack'],'positive_ecm_reply':ack})
        if not_sent:
            result['status']='Not sent: stopped before transmission'
            result['not_sent']=True
            quarantine=False
        elif stop is not None and stop.is_set():result['status']='Unknown: stopped after possible transmission; rescan manually'
        elif ack:
            after=sample(t,p.vin,stop);result['after']=after
            result['status']='ECM acknowledged; stored/pending now empty' if not after['stored'] and not after['pending'] else 'ECM acknowledged; faults remain or returned'
            quarantine=False
        else:result['status']='No exact positive ECM acknowledgment; operation outcome unverified; automatic post-read deferred'
    except Exception as e:
        result['status']='Unknown: possible transmission; do not retry automatically';result['error']=str(e)[:500]
    finally:
        t._generic_armed=None
        if quarantine:t._service_quarantined=True
    try:
        append(p.log,'finished',result)
        recovery.finalize(p.registry,p.ticket,p.log)
    except (OSError,ValueError,KeyError,TypeError) as e:
        t._service_quarantined=True
        result['status']='Audit/registry finalization failed; preserve evidence and obtain independent review'
        result['error']=type(e).__name__
    return result
