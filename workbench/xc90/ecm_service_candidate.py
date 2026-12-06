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
from . import service_interlock as recovery

RELEASE_APPROVED = False  # Requires independent review and Windows synthetic acceptance.
CAPABILITY = 'ecm_manufacturer_clear'
CONFIRM = 'CLEAR ECM VOLVO FAULTS'
MASKS = (b'\x19\x02\x0c', b'\x19\x02\x2e')
FORMAT = 'xc90-ecm-clear-candidate-2'


def guard(t):
    if not RELEASE_APPROVED:
        raise ValueError('ECM candidate is release-gated; live operation disabled')
    from .j2534 import J2534
    if type(t) is not J2534 or CAPABILITY not in type(t).service_capabilities:
        raise ValueError('Explicit ECM operation capability unavailable')
    # Additional hard stop for the reviewed development release. Only dependency-injected
    # synthetic drivers are supported. An activation milestone must change source, not settings.
    if not t._injected_driver:
        raise ValueError('ECM candidate is synthetic-driver-only')
    if (t.source != 'hardware' or t.channel is None or t.device is None or t.can_bits != 29
            or t.baud != 500000 or t.request_id != 0x18DB33F1
            or t.filter_pairs != [(common.RESPONSE, 0x18DA10F1)]):
        raise ValueError('Unsupported ECM transport profile')
    if t._any_service_write_attempted or getattr(t, '_ecm_clear_attempted', False) or t._service_quarantined:
        raise ValueError('ECM attempt already made or transport quarantined')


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
    with t.exclusive():
        return _prepare(t,vin,external,log,attested,stop)


def _prepare(t,vin,external,log,attested=False,stop=None):
    guard(t)
    if attested is not True: raise ValueError('Confirm Park, parking brake, ignition II, engine off, battery support and complete saved VIDA fault evidence')
    vin=vin.strip().upper()
    if not re.fullmatch(r'[A-HJ-NPR-Z0-9]{17}',vin): raise ValueError('Exact vehicle VIN required')
    registry=recovery.path_for(t)
    revision=recovery.check(registry,hashlib.sha256(vin.encode('ascii')).hexdigest())
    epoch=t.connection_epoch
    meta=common.digest_file(external)
    before=sample(t,vin,stop)
    if epoch!=t.connection_epoch or common.digest_file(external)!=meta:
        raise ValueError('Connection or evidence changed during preparation')
    if not any(before['faults'].values()): raise ValueError('No ECM faults in supported masks; clear refused')
    common.check_stop(stop)
    append(log,'prepared',dict(source='synthetic-driver-only',scope='ECM only; all ECM DTC groups; no other modules',before=before,external=meta,conditions_user_confirmed=True),True)
    p=Prepared(t,vin,external,log,before,meta)
    p.registry=registry
    p.registry_revision=revision
    return p


def execute(p,t,confirmation,stop=None):
    guard(t)
    with t.exclusive():
        return _execute(p,t,confirmation,stop)


def _execute(p,t,confirmation,stop=None):
    if type(p) is not Prepared or p.used or p.t is not t:
        raise ValueError('Invalid or consumed preparation')
    p.used=True
    guard(t)
    if confirmation!=CONFIRM:
        raise ValueError('Typed module-specific confirmation required')
    def validate():
        if t.connection_epoch!=p.epoch: raise ValueError('Connection changed')
        if time.monotonic()-p.when>120: raise ValueError('Preparation expired')
        if common.digest_file(p.log)['sha256']!=p.audit_hash or common.digest_file(p.external)!=p.meta:
            raise ValueError('Evidence changed')
    validate()
    fresh=sample(t,p.vin,stop)
    validate()
    if any(fresh[k]!=p.before[k] for k in ('vin_sha256','identity','faults','monitor','stored','pending')):
        raise ValueError('ECM state changed; new preparation required')
    guard(t)
    common.check_stop(stop)
    if recovery.path_for(t)!=p.registry:raise ValueError('Service registry changed')
    p.ticket=recovery.reserve(p.registry,p.before['vin_sha256'],'ecm',p.audit_hash,p.registry_revision)
    append(p.log,'armed',fresh)
    result=dict(status='unknown; possible transmission',ack=False,after=None,
                verification='not attempted',scope='ECM only; verification restricted to recorded masks',
                adapter_accepted=False, pending_count=0)
    prior=t.request_count
    # After an uncertain outcome, no further reads are allowed on this object; close only.
    # No assumed settling interval; timing needs independent, separately approved hardware evidence.
    quarantine=False
    def accepted():
        result['adapter_accepted']=True
        append(p.log,'sent',{'adapter_accepted':True})
    try:
        common.check_stop(stop)
        common.voltage(t)
        if time.monotonic()-p.when>120 or t.connection_epoch!=p.epoch:
            raise ValueError('Preparation expired or connection changed after arming')
        t._candidate_armed=p
        quarantine=True  # pessimistic across any interruption once entering the native path
        replies=t._clear_ecm_candidate_once(prepared=p,stop=stop,on_accept=accepted)
        record=t.request_records[-1] if t.request_count==prior+1 else {}
        result['pending_count']=record.get('discard_reasons',{}).get('response pending',0)
        result['completion_reason']=record.get('completion_reason','not available')
        result['elapsed_ms']=record.get('elapsed_ms')
        if t.request_count==prior or record.get('phase')=='stopped before transmission':
            result['status']='not sent'
            quarantine=False
        else:
            result['reply_hex']=replies.get(common.RESPONSE,b'').hex()
            result['ack']=replies=={common.RESPONSE:b'\x54'}
            result['negative']=any(len(b)==3 and b[:2]==b'\x7f\x14' and b[2]!=0x78 for b in replies.values())
            append(p.log,'response', {k:result[k] for k in ('reply_hex','ack','negative','pending_count','completion_reason','elapsed_ms')})
            if not result['ack']:
                result['status']='negative response; outcome not verified' if result['negative'] else 'unknown; ECM may still be processing'
                result['verification']='deferred; no automatic post-read'
            else:
                result['status']='acknowledged; post-read failed'
                result['verification']='failed or interrupted'
                common.check_stop(stop)
                result['after']=sample(t,p.vin,stop)
                result['verification']='complete in supported masks'
                result['status']='acknowledged; faults remain or returned' if any(result['after']['faults'].values()) else 'acknowledged; no faults observed in supported masks'
                quarantine=False
    except Exception as exc:
        if result['ack']:
            result['status']='acknowledged; post-read failed'
            result['verification']='failed or interrupted'
        elif t.request_count==prior and not result['adapter_accepted']:
            result['status']='not sent'
            quarantine=False
        else:
            result['status']='unknown; ECM may still be processing'
            result['verification']='deferred; no automatic post-read'
        # Avoid copying untrusted errors, filenames or raw payloads into summary output.
        result['error_type']=type(exc).__name__
    finally:
        t._candidate_armed=None
        if quarantine:
            t._service_quarantined=True
    try:
        append(p.log,'finished',result)
        recovery.finalize(p.registry,p.ticket,p.log)
    except (OSError,ValueError,KeyError,TypeError):
        t._service_quarantined=True
        result['status']='audit finalization failed; outcome not fully recorded'
    return result
