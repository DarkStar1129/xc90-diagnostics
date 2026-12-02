"""ECM-only service candidate. Release gate is closed; no UI or CLI transmits.
Synthetic tests exercise the fixed physical request via the existing driver exchange.
This module never imports captured commands, replay or evidence matchers.
"""
import hashlib, json, os, re, time
from pathlib import Path
from . import active_service as common
from .volvo_uds import decode_response
from .obd import decode_vin, decode_pid
from .session import stamp

RELEASE_APPROVED = False  # Requires independent review and Windows synthetic acceptance.
CAPABILITY = 'ecm_manufacturer_clear'
CONFIRM = 'CLEAR ECM VOLVO FAULTS'
MASKS = (b'\x19\x02\x0c', b'\x19\x02\x2e')
FORMAT = 'xc90-ecm-clear-candidate-1'


def guard(t):
    if not RELEASE_APPROVED:
        raise ValueError('ECM candidate is release-gated; live operation disabled')
    common.guard(t)
    if CAPABILITY not in t.service_capabilities:
        raise ValueError('Explicit ECM operation capability unavailable')


def sample(t, vin, stop=None):
    raw = {}
    def read(p, physical=False):
        common.check_stop(stop)
        replies = t.uds_request(0x10, p, timeout=3, stop=stop) if physical else t.request(p, timeout=2)
        if set(replies) != {common.RESPONSE}: raise ValueError('Missing or unexpected ECM responder')
        b = replies[common.RESPONSE]; raw[p.hex()] = b.hex(); return b
    adapter = common.voltage(t)
    if decode_vin(read(b'\x09\x02')) != vin: raise ValueError('Fresh VIN mismatch')
    identity = {}
    for p, expected in ((b'\x22\xf1\x10','30788964AA'),(b'\x22\xf1\x88','31342618AA')):
        value = decode_response(0x10,p,read(p,True))['value']
        if ''.join(value.split()).upper() != expected: raise ValueError('ECM diagnostic/software identity mismatch')
        identity[p.hex()] = value
    rpm=decode_pid(0x0c,read(b'\x01\x0c'))['value']; speed=decode_pid(0x0d,read(b'\x01\x0d'))['value']; v=decode_pid(0x42,read(b'\x01\x42'))['value']
    if rpm!=0 or speed!=0: raise ValueError('Engine stopped and stationary required')
    if not common.MIN_V<=v<=common.MAX_V: raise ValueError('ECM supply outside project limits')
    monitor=common.decode_monitor(read(b'\x01\x01'))
    stored=common.decode_dtcs(read(b'\x03'),3); pending=common.decode_dtcs(read(b'\x07'),7)
    if monitor['reported_dtc_count']!=len(stored):raise ValueError('Generic DTC count inconsistent')
    faults={}
    for p in MASKS:
        b=read(p,True); d=decode_response(0x10,p,b)
        if b[2]&p[2]!=p[2]: raise ValueError('ECM status availability mask incomplete')
        if len({r['raw_dtc_hex'] for r in d['codes']})!=len(d['codes']): raise ValueError('Duplicate ECM fault record')
        faults[p.hex()] = d['codes']
    common.check_stop(stop)
    return dict(utc=stamp(),vin_sha256=hashlib.sha256(vin.encode('ascii')).hexdigest(),identity=identity,rpm=rpm,speed=speed,adapter_v=adapter,ecm_v=v,faults=faults,monitor=monitor,stored=stored,pending=pending,raw=raw)


def append(path,event,data,create=False):
    with Path(path).open('x' if create else 'r+',encoding='utf-8') as f:
        if not create: f.seek(0,os.SEEK_END)
        f.write(json.dumps(dict(format=FORMAT,event=event,utc=stamp(),data=data),sort_keys=True,allow_nan=False)+'\n');f.flush();os.fsync(f.fileno())


class Prepared:
    def __init__(self,t,vin,external,log,before,meta):
        self.t=t;self.epoch=t.connection_epoch;self.vin=vin;self.external=Path(external);self.log=Path(log);self.before=before;self.meta=meta;self.when=time.monotonic();self.used=False;self.audit_hash=common.digest_file(log)['sha256']


def prepare(t,vin,external,log,attested=False,stop=None):
    guard(t)
    if attested is not True: raise ValueError('Confirm Park, parking brake, ignition II, engine off, battery support and complete saved VIDA fault evidence')
    vin=vin.strip().upper()
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',vin): raise ValueError('Exact vehicle VIN required')
    meta=common.digest_file(external)
    before=sample(t,vin,stop)
    if not any(before['faults'].values()): raise ValueError('No ECM faults in supported masks; clear refused')
    common.check_stop(stop)
    append(log,'prepared',dict(scope='ECM only; all ECM DTC groups; no other modules',before=before,external=meta,conditions_user_confirmed=True),True)
    return Prepared(t,vin,external,log,before,meta)


def execute(p,t,confirmation,stop=None):
    if type(p) is not Prepared or p.used or p.t is not t: raise ValueError('Invalid or consumed preparation')
    p.used=True;guard(t)
    if confirmation!=CONFIRM: raise ValueError('Typed module-specific confirmation required')
    def validate():
        if t.connection_epoch!=p.epoch: raise ValueError('Connection changed')
        if time.monotonic()-p.when>120: raise ValueError('Preparation expired')
        if common.digest_file(p.log)['sha256']!=p.audit_hash or common.digest_file(p.external)!=p.meta: raise ValueError('Evidence changed')
    validate();fresh=sample(t,p.vin,stop);validate()
    if any(fresh[k]!=p.before[k] for k in ('vin_sha256','identity','faults','monitor','stored','pending')): raise ValueError('ECM state changed; new preparation required')
    guard(t);common.check_stop(stop);append(p.log,'armed',fresh)
    result=dict(status='unknown',ack=False,after=None,scope='ECM only; verification restricted to recorded masks')
    prior=t.request_count
    try:
        common.check_stop(stop);common.voltage(t)
        replies=t._clear_ecm_candidate_once(stop=stop)
        record=t.request_records[-1] if t.request_count==prior+1 else {}
        if t.request_count==prior or record.get('phase')=='stopped before transmission':
            result['status']='not sent'
        else:
            if record.get('write_result')==0 and record.get('write_count')==1:append(p.log,'sent',{'adapter_accepted':True})
            result['reply_hex']=replies.get(common.RESPONSE,b'').hex()
            result['ack']=replies=={common.RESPONSE:b'\x54'}
            result['pending_count']=record.get('discard_reasons',{}).get('response pending',0)
            result['negative']=any(len(b)==3 and b[:2]==b'\x7f\x14' and b[2]!=0x78 for b in replies.values())
            common.check_stop(stop)
            result['after']=sample(t,p.vin,stop)
            if result['ack']:
                result['status']='acknowledged; faults remain or returned' if any(result['after']['faults'].values()) else 'acknowledged; no faults observed in supported masks'
            elif result['negative']: result['status']='negative response; outcome not verified'
    except Exception as exc:
        # Before entering any exchange, no write possible. Any later failure is uncertain.
        result['status']='not sent' if t.request_count==prior else 'unknown; possible transmission'
        result['error']=str(exc)[:400]
    try:append(p.log,'finished',result)
    except OSError:result['status']='audit finalization failed; outcome unknown'
    return result
