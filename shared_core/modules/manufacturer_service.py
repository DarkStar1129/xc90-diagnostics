"""Passive manufacturer-service evidence. Never imports a transport or emits payloads."""
import argparse, collections, hashlib, json, re, zipfile
from pathlib import Path
try:
    from .capture_archive import latest_rows, reconstruct
    from .trace_index import CALL, DATA, CONT, ERROR, allowed_request
except ImportError:
    from capture_archive import latest_rows, reconstruct
    from trace_index import CALL, DATA, CONT, ERROR, allowed_request

MAX_LOG = 32 * 1024 * 1024
MAX_REPORT_ROWS = 2000
PROTOCOL_NUMBERS={'ISO15765':6,'CAN':5,'CAN_PS':32772,'ISO15765_PS':32773}
TX = re.compile(r'Msg\[\d+\]\s+(\d+):(ISO15765(?:_PS)?|CAN(?:_PS)?)\. (\d+) bytes\. TxF=([0-9a-fA-F]+)')
RX = re.compile(r'Msg\[\d+\].*?\b(\d+):(ISO15765(?:_PS)?|CAN(?:_PS)?)\. Actual data (\d+) of (\d+) bytes\. RxS=([0-9a-fA-F]+)')
HS = {0x10:'ECM',0x18:'TCM',1:'BCM',0x32:'SAS',0x1a:'DEM'}
# Names only where historically established. Unknown addresses stay anonymous.
LS = {0x40:'CEM',0x51:'DIM',0x29:'CCM',0x47:'UEM',0x46:'REM',0x6d:'AUD',0x45:'PDM',0x2e:'PSM',0x58:'SRS',0x75:'IAM',0x43:'DDM',0x54:'ICM',0x66:'MMM'}
LS_RESPONSE = {0x40:0x800003,0x51:0x800009,0x6d:0x804001,0x29:0x801001,0x43:0x800011,0x54:0x804001,0x45:0x800081,0x2e:0x800101,0x46:0x800401,0x58:0x800201,0x47:0x802001,0x66:0x804001,0x75:0x804001}

def request_info(protocol, data):
    cid = int.from_bytes(data[:4], 'big'); p=data[4:]
    if protocol=='ISO15765' and cid & 0x1fff00ff == 0x18da00f1:
        target=(cid>>8)&255
        if p==b'\x14\xff\xff\xff' and target in HS:
            return 'Volvo DTC clear',target,HS[target]
    if protocol=='CAN_PS' and cid==0x000ffffe and len(p)==8 and p[0]==0xcb:
        target=p[1]
        if target in LS and p[2:]==b'\xaf\x11\0\0\0\0':return 'Volvo DTC clear',target,LS.get(target,'Unmapped')
        if target==0x51 and p[2:]==b'\xb2\x01\0\0\0\0':return 'DIM SRI reset',target,'DIM'
    return None

def reply_kind(event, protocol, data):
    if protocol!=event['protocol']:return None
    cid=int.from_bytes(data[:4],'big');p=data[4:];target=int(event['target'],16)
    if protocol=='ISO15765':
        if cid!=0x18daf100|target:return None
        if p==b'\x54':return 'acknowledged'
        if p==b'\x7f\x14\x78':return 'pending'
        if len(p)==3 and p[:2]==b'\x7f\x14':return 'negative'
    elif protocol=='CAN_PS' and cid == LS_RESPONSE.get(target) and len(p)==8 and p[1]==target:
        if event['operation']=='Volvo DTC clear':
            if p==bytes((0xcb,target,0xef,0x11,0,0,0,0)):return 'acknowledged'
            if p==bytes((0xcc,target,0x7e,0xaf,0x23,0,0,0)):return 'pending'
            if p[:4]==bytes((0xcc,target,0x7e,0xaf)):return 'negative'
        else:
            if p==bytes((0xcb,target,0xf2,1,0,0,0,0)):return 'acknowledged'
            if p[:4]==bytes((0xcc,target,0x7e,0xb2)):return 'negative'
    return None


def fault_request(protocol,data):
    cid=int.from_bytes(data[:4],'big');p=data[4:]
    # Restrict to the observed ECM list without extended freeze frames, and the three
    # body fault shapes already validated offline. Never decode arbitrary payloads.
    if protocol=='ISO15765' and cid==0x18da10f1 and p==b'\x19\x02\x0c':return ('ECM',0x10)
    if protocol=='CAN_PS' and cid==0xffffe and len(p)==8 and p[0]==0xcb and p[1] in (0x29,0x47,0x6d) and p[2:]==b'\xae\x1b\0\0\0\0':return (LS[p[1]],p[1])
    return None


def decode_fault_read(e):
    frames=e.pop('_frames');target=int(e['target'],16);codes=None;meta={}
    if e['protocol']=='ISO15765':frames=[p for p in frames if p!=b'\x7f\x19\x78']
    if e['sent_confirmed'] and e['protocol']=='ISO15765' and len(frames)==1:
        p=frames[0]
        if len(p)>=3 and p[:2]==b'\x59\x02' and (len(p)-3)%4==0:
            codes=[]
            for i in range(3,len(p),4):
                a,b,c,d=p[i:i+4];code='%s%d%X%02X%02X'%('PCBU'[a>>6],(a>>4)&3,a&15,b,c)
                codes.append(code);meta[code]=hashlib.sha256(bytes((d,))).hexdigest()
            if len(set(codes))!=len(codes):codes=None
    elif e['sent_confirmed'] and e['protocol']=='CAN_PS':
        frames=[p for p in frames if p!=bytes((0xcc,target,0x7e,0xae,0x23,0,0,0))]
        if frames==[bytes((0xcb,target,0xee,0x1b,0,0,0,0))]:codes=[]
        elif len(frames)==3 and frames[0][:4]==bytes((0x8f,target,0xee,0x1b)) and frames[1][0]==9 and frames[2]==bytes.fromhex('4EFFFFFFFFFFFF00'):
            p=frames[0][2:]+frames[1][1:]+frames[2][1:7]
            if len(p)==19 and p[10:]==b'\xff'*9 and p[2:4] not in (b'\x00\x00',b'\xff\xff'):
                code=p[2:4].hex().upper();codes=[code];meta[code]=hashlib.sha256(p[4:10]).hexdigest()
    e['codes']=codes;e['_meta']=meta;e['read_status']='recognized' if codes is not None else 'unknown'
    return e


def compare_fault_reads(events,reads):
    out=[]
    for event in events:
        if event['operation']!='Volvo DTC clear' or event['module'] not in ('ECM','CCM','UEM','AUD'):continue
        candidates=[r for r in reads if r['module']==event['module'] and r['segment']==event['segment']]
        prior=[x['line'] for x in events if x['module']==event['module'] and x['segment']==event['segment'] and x['line']<event['line']]
        later=[x['line'] for x in events if x['module']==event['module'] and x['segment']==event['segment'] and x['line']>event['line']]
        before=[r for r in candidates if (not prior or max(prior)<r['line']) and r['line']<event['line']];after=[r for r in candidates if r['line']>event.get('reply_line',event['line']) and (not later or r['line']<min(later))]
        b=before[-1] if before else None;a=after[0] if after else None
        bc=b['codes'] if b else None;ac=a['codes'] if a else None
        result={'module':event['module'],'acknowledgment':event['result'],'before_codes':bc,'after_codes':ac,'before_line':b['line'] if b else None,'after_line':a['line'] if a else None,'not_observed_after':None,'still_observed':None,'newly_observed':None,'raw_status_or_counter_changed':None}
        if event['result']=='acknowledged' and bc is not None and ac is not None:
            common=sorted(set(bc)&set(ac));result.update(not_observed_after=sorted(set(bc)-set(ac)),still_observed=common,newly_observed=sorted(set(ac)-set(bc)),raw_status_or_counter_changed=[c for c in common if b['_meta'].get(c)!=a['_meta'].get(c)])
        out.append(result)
    return out

def analyze_bytes(raw):
    if len(raw)>MAX_LOG:raise ValueError('Driver log exceeds 32 MiB; select an original bounded log')
    text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
    active={}; events=[]; fault_reads=[]; counts=collections.Counter(); inventory=collections.Counter(); current=None; msg=None; last=None; segment=0
    def finish_message():
        nonlocal msg
        if msg is None:return
        try:data=bytes.fromhex(''.join(msg['hex']))
        except ValueError:data=b''
        if msg['number']==PROTOCOL_NUMBERS.get(msg['protocol']) and len(data)==msg['size'] and len(data)>=5 and (current['op']=='PTWriteMsgs' or (msg['flags']==0x100 and msg['actual']==len(data))):
            current['messages'].append((msg['protocol'],data,msg['flags']))
        else:counts['discarded_or_indication']+=1
        msg=None
    def end_event(ch,reason):
        e=active.pop(ch,None)
        if e is not None:
            e['boundary']=reason
            if e['operation']=='fault read':
                fault_reads.append(decode_fault_read(e))
                if len(fault_reads)>MAX_REPORT_ROWS:raise ValueError('Too many fault read observations')
                return
            if e['result']=='pending':e['result']='unverified'
            events.append(e)
            if len(events)>MAX_REPORT_ROWS:raise ValueError('Too many service events; split trace')
    def finish_call():
        nonlocal current
        if current is None:return
        finish_message(); c=current;ch=c['ch'];op=c['op']
        if op=='PTWriteMsgs':
            end_event(ch,'next write')
            for protocol,data,flags in c['messages']:
                cid=int.from_bytes(data[:4],'big');p=data[4:];family='physical 29-bit diagnostic' if cid & 0x1fff0000==0x18da0000 else 'functional diagnostic' if cid==0x18db33f1 else 'Volvo raw diagnostic' if cid==0xffffe else 'other'
                service=p[2] if protocol=='CAN_PS' and cid==0xffffe and len(p)>=3 and p[0] in (0xcb,0xcc,0xcd,0xce,0xcf) else p[0] if protocol.startswith('ISO15765') else None
                if protocol!='ISO15765' or not allowed_request(cid,p):inventory[(protocol,ch if ch.isdigit() and len(ch)<=10 else 'unknown',family,'%02X'%service if service is not None else 'unknown')]+=1
            if len(c['messages'])==1:
                protocol,data,flags=c['messages'][0]; info=request_info(protocol,data)
                if info:
                    operation,target,module=info
                    event=dict(operation=operation,protocol=protocol,target='%02X'%target,module=module,channel=ch if ch.isdigit() and len(ch)<=10 else 'unknown',segment=c['segment'],line=c['line'],time_s=c['time'],pending_count=0,result='pending',sent_confirmed=c['sent'] and c['status']==0 and bool(flags&0x100))
                    if event['sent_confirmed']:active[ch]=event
                    else:event.update(result='unverified',boundary='write not confirmed');events.append(event)
                else:
                    fr=fault_request(protocol,data)
                    if fr:
                        module,target=fr;active[ch]=dict(operation='fault read',module=module,target='%02X'%target,protocol=protocol,segment=c['segment'],line=c['line'],sent_confirmed=c['sent'] and c['status']==0 and bool(flags&0x100),_frames=[])
        elif op=='PTReadMsgs' and ch in active:
            e=active[ch]
            if c['status'] in (0,9):
                for protocol,data,_ in c['messages']:
                    if e['operation']=='fault read':
                        target=int(e['target'],16);rid=int.from_bytes(data[:4],'big')
                        if protocol==e['protocol'] and rid==(0x18daf110 if protocol=='ISO15765' else LS_RESPONSE.get(target)):
                            if len(e['_frames'])<32:e['_frames'].append(data[4:])
                            else:e['sent_confirmed']=False
                        continue
                    k=reply_kind(e,protocol,data)
                    if k=='pending':e['pending_count']+=1
                    elif k:
                        e['result']=k;e['reply_line']=c['line'];e['elapsed_s']=round(c['time']-e['time_s'],3);end_event(ch,'terminal reply');break
        elif op=='PTIoctl' and re.search(r',\s*8:CLEAR_RX_BUFFER\b',c['args']):end_event(ch,'receive buffer cleared')
        elif op in ('PTDisconnect','PTClose','PTOpen','PTStopMsgFilter'):
            for key in list(active) if op in ('PTOpen','PTClose') else [ch]:end_event(key,op)
        current=None
    for i,line in enumerate(text.splitlines(),1):
        m=CALL.match(line)
        if m:
            finish_call(); t=float(m[1]);op=m[2]
            if last is not None and t<last:
                for ch in list(active):end_event(ch,'clock reset')
                segment+=1
            last=t;current=dict(op=op,ch=m[3].split(',')[0].strip(),args=m[3],time=t,segment=segment,line=i,status=0,sent=False,messages=[])
        if current is None:continue
        em=ERROR.search(line)
        if em:current['status']=int(em[1])
        if re.search(r'\bSent 1/1\b',line):current['sent']=True
        rm=RX.search(line) if current['op']=='PTReadMsgs' else None;tm=TX.search(line) if current['op']=='PTWriteMsgs' else None
        if rm or tm:
            finish_message();msg=dict(protocol=(rm or tm)[2],number=int((rm or tm)[1]),size=int(rm[4] if rm else tm[3]),actual=int(rm[3] if rm else tm[3]),flags=int(rm[5] if rm else tm[4],16),hex=[]);continue
        if msg:
            d=DATA.match(line) or (CONT.match(line) if msg['hex'] else None)
            if d:msg['hex'].append(re.sub(r'\s+','',d[1]));continue
            if msg['hex']:finish_message()
    finish_call()
    for ch in list(active):end_event(ch,'end of log')
    if len(events)>MAX_REPORT_ROWS or len(inventory)>10000:raise ValueError('Evidence report limit exceeded')
    events.sort(key=lambda e:e['line'])
    return dict(format='xc90-manufacturer-observation-1',source_sha256=hashlib.sha256(raw).hexdigest(),events=events,fault_comparisons=compare_fault_reads(events,fault_reads),counts=dict(collections.Counter(e['result'] for e in events)),inventory=[dict(protocol=p,channel=c,can_family=f,service_byte=s,count=n,classification='write-class / unknown (not proof of write)') for (p,c,f,s),n in sorted(inventory.items())],note='Offline observations only. Acknowledgment is not proof of repair or counter values. No payloads, replay fixtures or vehicle commands exported. Fault comparisons cover only four recorded read shapes; absent is not repaired. Changed raw status/counter fields are not decoded.')

def analyze(path):
    p=Path(path)
    if p.suffix.lower()!='.zip':
        if p.stat().st_size>MAX_LOG:raise ValueError('Driver log exceeds limit')
        return [analyze_bytes(p.read_bytes())]
    with zipfile.ZipFile(p) as z:
        reports=[];seen=set()
        if z.testzip():raise ValueError('Capture CRC failed')
        for source,row in latest_rows(z).items():
            if not re.fullmatch(r'MonProJLR_.*\.txt',re.split(r'[/\\]',source)[-1],re.I):continue
            raw=reconstruct(z,row);r=analyze_bytes(raw)
            if r['source_sha256'] in seen:continue
            seen.add(r['source_sha256']);r['partial_snapshot']=bool(row.get('tail_only') or row.get('changed_during_read'));reports.append(r)
        if not reports:raise ValueError('No recognized driver log in capture')
        return reports

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input');p.add_argument('--output',required=True);a=p.parse_args()
    try:
        r={'format':'xc90-manufacturer-service-report-1','traces':analyze(a.input)}
        with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False)
        print('Private report written; %d trace(s)'%len(r['traces']))
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
