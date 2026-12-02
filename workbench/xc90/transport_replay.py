"""Offline recorded J2534 receive-batch simulator. Never loads a native DLL.
The existing J2534 exchange code is exercised via its injected DLL interface.
"""
import ctypes as C
import json
from pathlib import Path
from collections import defaultdict, deque
from .j2534 import J2534, Message, U32, make_message, DriverError
from .trace_index import allowed_request, valid_reply, MAX_ROWS
from . import obd, volvo_uds

PROFILES=('nov27_cold','nov28_off','nov28_idle')
SCENARIOS=('recorded','timeout','negative','wrong responder','malformed','driver error','partial timeout')

class Clock:
    def __init__(self): self.t=0.
    def __call__(self):return self.t
    def tick(self):self.t+=.11

class Function:
    def __init__(self,fn):self.fn=fn
    def __call__(self,*a):return self.fn(*a)

def write_u32(ptr,v):C.cast(ptr,C.POINTER(U32))[0]=v

def checked_trace(trace):
    if not isinstance(trace,dict) or trace.get('format')!='xc90-scoped-trace-1':raise ValueError('Not a scoped trace')
    rows=trace.get('exchanges')
    if not isinstance(rows,list) or len(rows)>MAX_ROWS:raise ValueError('Invalid exchange list')
    result=[]
    for row in rows:
        cid=int(row['request_id'],16);p=bytes.fromhex(row['request']);reads=row['reads']
        if not allowed_request(cid,p) or not isinstance(reads,list) or len(reads)>64:raise ValueError('Outside fixture scope')
        batches=[]
        for batch in reads:
            status=batch['status']; replies=batch['replies']
            if type(status)!=int or not 0<=status<=255 or not isinstance(replies,list) or len(replies)>16:raise ValueError('Invalid read batch')
            msgs=[]
            for r in replies:
                rid=int(r['id'],16);data=bytes.fromhex(r['payload'])
                if status not in (0,9) or not valid_reply(cid,p,rid,data):raise ValueError('Unexpected fixture reply')
                msgs.append((rid,data))
            batches.append((status,msgs))
        result.append((cid,p,batches))
    return result

def load_profile(name):
    if name not in PROFILES:raise ValueError('Unknown profile')
    return json.loads(Path(__file__).with_name('transport_'+name+'.json').read_text(encoding='utf-8'))

def import_bundle(path):
    p=Path(path)
    if p.stat().st_size>32*1024*1024:raise ValueError('Fixture too large')
    data=json.loads(p.read_text(encoding='utf-8'))
    if data.get('format')=='xc90-scoped-trace-1':checked_trace(data);return [data]
    traces=data.get('traces')
    if data.get('format')!='xc90-trace-bundle-1' or not isinstance(traces,list) or not 1<=len(traces)<=64:raise ValueError('Invalid trace bundle')
    for t in traces:checked_trace(t)
    return traces

class RecordedDLL:
    def __init__(self,trace,clock,scenario='recorded'):
        if scenario not in SCENARIOS:raise ValueError('Unknown scenario')
        self.rows=defaultdict(deque)
        for cid,p,batches in checked_trace(trace):self.rows[(cid,p)].append(batches)
        self.clock=clock;self.scenario=scenario;self.device=False;self.channel=False;self.filters=set();self.fid=0;self.queue=deque();self.last='';self.missing=False
        vs=trace.get('voltage_samples',[]); self.mv=None
        if vs and isinstance(vs[0].get('volts'),(int,float)) and 0<vs[0]['volts']<=30:self.mv=round(vs[0]['volts']*1000)
        methods={'Open':self.open,'Close':self.close,'Connect':self.connect,'Disconnect':self.disconnect,'ReadVersion':self.version,'GetLastError':self.error,'Ioctl':self.ioctl,'StartMsgFilter':self.start_filter,'StopMsgFilter':self.stop_filter,'WriteMsgs':self.write,'ReadMsgs':self.read}
        for k,v in methods.items():setattr(self,'PassThru'+k,Function(v))
    def open(self,name,ptr):
        if self.device:return 14
        self.device=True;write_u32(ptr,1);return 0
    def close(self,d):self.device=False;self.channel=False;self.filters.clear();self.queue.clear();return 0
    def connect(self,d,protocol,flags,baud,ptr):
        if not self.device or self.channel or (protocol,flags,baud)!=(6,256,500000):return 7
        self.channel=True;write_u32(ptr,2);return 0
    def disconnect(self,ch):self.channel=False;self.filters.clear();self.queue.clear();return 0
    def version(self,d,fw,dll,api):fw.value=b'RECORDED';dll.value=b'Python fake DLL - offline';api.value=b'04.04';return 0
    def error(self,buf):buf.value=self.last.encode('ascii')[:250];return 0
    def ioctl(self,ch,op,inp,out):
        if op==3:
            if self.mv is None:return 7
            write_u32(out,self.mv);return 0
        if op==8:self.queue.clear();return 0
        return 15
    def start_filter(self,ch,kind,mask,pat,flow,ptr):
        if not self.channel:return 2
        self.fid+=1;self.filters.add(self.fid);write_u32(ptr,self.fid);return 0
    def stop_filter(self,ch,fid):self.filters.discard(fid);return 0
    def write(self,ch,ptr,count,timeout):
        if not self.channel:return 2
        msg=C.cast(ptr,C.POINTER(Message))[0];raw=bytes(msg.Data[:msg.DataSize]);cid=int.from_bytes(raw[:4],'big');p=raw[4:]
        if not allowed_request(cid,p):self.last='Request not in scoped replay';write_u32(count,0);return 7
        key=(cid,p); rows=self.rows.get(key);self.missing=not rows
        batches=rows.popleft() if rows else []
        rid=0x18DAF100|(0x10 if cid==0x18DB33F1 else (cid>>8)&255)
        # Synthetic failures never become recorded evidence.
        if self.scenario=='timeout':batches=[]
        elif self.scenario=='negative':batches=[(0,[(rid,bytes((0x7F,p[0],0x31)))])]
        elif self.scenario=='wrong responder':batches=[(0,[(0x123,b'\x00')])]
        elif self.scenario=='malformed':batches=[(0,[(rid,b'\x00')])]
        elif self.scenario=='driver error':batches=[(7,[])]
        elif self.scenario=='partial timeout':batches=[(9,msgs) for _,msgs in batches]
        self.queue=deque(batches);write_u32(count,1);return 0
    def read(self,ch,msgs,count,timeout):
        self.clock.tick();cap=C.cast(count,C.POINTER(U32))[0]
        if not self.queue:write_u32(count,0);return 16
        status,replies=self.queue.popleft()
        if len(replies)>cap:raise DriverError('Fixture batch exceeds request capacity')
        for i,(rid,data) in enumerate(replies):
            m=make_message(rid,data,29);m.RxStatus=256;msgs[i]=m
        write_u32(count,len(replies));self.last='Simulated driver error' if status==7 else '';return status

class ReplayTransport(J2534):
    source='simulation'
    service_capabilities=frozenset()
    def __init__(self,trace,scenario='recorded'):
        self.virtual_clock=Clock();self.fake=RecordedDLL(trace,self.virtual_clock,scenario)
        super().__init__('OFFLINE recorded fixture',dll=self.fake,clock=self.virtual_clock)


def run_profile(trace,scenario='recorded'):
    """One pass through recorded keys, via original J2534 request + decoder paths."""
    rows=checked_trace(trace); transport=ReplayTransport(trace,scenario); output=[]
    transport.open()
    try:
        for cid,p,_ in rows:
            target=(cid>>8)&255;kind='OBD' if cid==0x18DB33F1 else 'Volvo'
            try:
                received=transport.request(p,timeout=.5) if kind=='OBD' else transport.uds_request(target,p,timeout=.5)
                decoded=[]
                for addr,r in received.items():
                    try:
                        if r[:1]==b'\x7f':value={'negative_response':r.hex().upper()}
                        elif kind=='Volvo':value=volvo_uds.decode_response(target,p,r)
                        elif p[0]==1 and p[1] in obd.PIDS:value=obd.decode_pid(p[1],r)
                        elif p[0] in (3,7):value=obd.decode_dtcs(r,p[0])
                        else:value={'raw':r.hex().upper()}
                        decoded.append(str(value))
                    except ValueError as e:decoded.append(str(e))
                result=' | '.join(decoded) if decoded else 'No matching response'
            except (DriverError,ValueError) as e:result=str(e);received={}
            output.append(dict(request=p.hex().upper(),target='%08X'%cid,reply_count=len(received),result=result,diagnostic=transport.request_records[-1] if transport.request_records else {}))
    finally:transport.close()
    return output

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',choices=PROFILES,default='nov28_off')
    parser.add_argument('--scenario',choices=SCENARIOS,default='recorded')
    parser.add_argument('--fixture'); parser.add_argument('--trace-number',type=int,default=1)
    args=parser.parse_args()
    try:
        traces=import_bundle(args.fixture) if args.fixture else [load_profile(args.profile)]
        if not 1<=args.trace_number<=len(traces):raise ValueError('Trace number outside fixture bundle')
        result=run_profile(traces[args.trace_number-1],args.scenario)
        print(json.dumps({'mode':'OFFLINE SIMULATION','scenario':args.scenario,'exchanges':len(result),'matching_replies':sum(bool(x['reply_count']) for x in result),'results':result},indent=2))
    except (OSError,ValueError,KeyError,TypeError) as e:parser.exit(2,str(e)+'\n')
