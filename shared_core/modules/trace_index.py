"""Offline Mongoose text trace indexing. Export only explicitly scoped diagnostic samples.
No driver access, arbitrary frame export, VIN, serial, identity or security traffic.
"""
import argparse, collections, hashlib, json, re, zipfile
from pathlib import Path

MAX_LOG=32*1024*1024
MAX_ROWS=20000
CALL=re.compile(r'^\s*(?:[+*<>\-]{2})\s+(\d+(?:\.\d+)?)s\s+(PT\w+)\(([^)]*)\)(.*)$')
DATA=re.compile(r'^\s*\\__\s+((?:[0-9a-fA-F]{2}\s*)+)$')
CONT=re.compile(r'^\s+((?:[0-9a-fA-F]{2}\s*)+)$')
RX=re.compile(r'Msg\[\d+\].*?\b6:ISO15765\. Actual data (\d+) of (\d+) bytes\. RxS=([0-9A-Fa-f]+)')
TX=re.compile(r'Msg\[\d+\]\s+6:ISO15765\. (\d+) bytes\.')
ERROR=re.compile(r'Returning\s+(\d+):([A-Z_]+)')
# Only ordinary OBD measurements/support/readiness, and the ten existing TCM raw reads.
OBD_LENGTH={0x00:4,0x20:4,0x40:4,0x01:4,0x04:1,0x05:1,0x06:1,0x07:1,0x08:1,0x09:1,0x0A:1,0x0B:1,0x0C:2,0x0D:1,0x0E:1,0x0F:1,0x10:2,0x11:1,0x1F:2,0x21:2,0x2E:1,0x2F:1,0x30:1,0x31:2,0x33:1,0x3C:2,0x42:2,0x43:2,0x44:2,0x45:1,0x46:1,0x47:1,0x49:1,0x4A:1,0x4C:1}
TCM_LENGTH={0xDCE4:1,0xDFB5:1,0xDFB6:1,0xD904:2,0xDD02:1,0xD900:2,0xE504:1,0xDF08:1,0xDFB2:1,0xD912:2}
FAULT_TARGETS={0x10:{0x0C,0x2E},0x18:{0x20},0x01:{0x20},0x1A:{0x20},0x32:{0x20}}

def allowed_request(can_id,p):
    if can_id==0x18DB33F1 and len(p)==2 and p[0]==1 and p[1] in OBD_LENGTH:return True
    if can_id==0x18DA18F1 and len(p)==3 and p[0]==0x22 and int.from_bytes(p[1:],'big') in TCM_LENGTH:return True
    if can_id==0x18DB33F1 and p in (b'\x03',b'\x07'):return True
    if can_id & 0x1FFF00FF==0x18DA00F1 and len(p)==3 and p[:2]==b'\x19\x02' and p[2] in FAULT_TARGETS.get((can_id>>8)&255,set()):return True
    return False

def valid_reply(can_id,p,rid,r):
    if not allowed_request(can_id,p):return False
    target=0x10 if can_id==0x18DB33F1 else (can_id>>8)&255
    if rid!=0x18DAF100|target:return False
    if len(r)==3 and r[:2]==bytes((0x7F,p[0])):return True
    if p[0]==1:return r[:2]==bytes((0x41,p[1])) and len(r)==2+OBD_LENGTH[p[1]]
    if p[0]==0x22:return r[:3]==b'\x62'+p[1:] and len(r)==3+TCM_LENGTH[int.from_bytes(p[1:],'big')]
    if p[0]==0x19:return r[:2]==b'\x59\x02' and 3<=len(r)<=255 and (len(r)-3)%4==0
    # standard mode 03/07 includes a DTC count on CAN; bounded and checked.
    return len(r)>=2 and r[0]==p[0]+0x40 and len(r)==2+2*r[1] and len(r)<=254

def index_bytes(raw):
    if len(raw)>MAX_LOG:raise ValueError('Trace exceeds 32 MiB')
    text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',errors='replace')
    counts=collections.Counter();errors=collections.Counter(); rows=[];volts=[]; pending={};current=None;msg=None; last_time=None;segment=0
    def finish_msg():
        nonlocal msg
        if not msg:return
        data=bytes.fromhex(''.join(msg['hex']))
        if len(data)!=msg['size'] or len(data)<5:counts['incomplete_or_indication']+=1
        elif current['op']=='PTWriteMsgs':current['tx'].append(data)
        elif msg['status']==0x100 and msg['actual']==len(data):current['rx'].append(data)
        else:counts['discarded_rx_flags_or_size']+=1
        msg=None
    def finish_exchange(ch):
        p=pending.pop(ch,None)
        if p is not None:
            if len(rows)>=MAX_ROWS:raise ValueError('Too many scoped exchanges; split the input trace')
            rows.append(p)
    def finish_call():
        nonlocal current
        if current is None:return
        finish_msg(); c=current; ch=c['ch'];op=c['op'];status=c['status']; counts[op]+=1
        if status:errors[str(status)]+=1
        if op=='PTWriteMsgs':
            finish_exchange(ch)
            if len(c['tx'])==1 and c['sent'] and status==0:
                data=c['tx'][0];cid=int.from_bytes(data[:4],'big');p=data[4:]
                if allowed_request(cid,p):pending[ch]={'segment':c['segment'],'line':c['line'],'time_s':c['time'],'request_id':'%08X'%cid,'request':p.hex().upper(),'reads':[]}
                else:counts['excluded_requests']+=1
            else:counts['unconfirmed_writes']+=1
        elif op=='PTReadMsgs':
            p=pending.get(ch)
            if p:
                replies=[]
                if status in (0,9):
                    for data in c['rx']:
                        rid=int.from_bytes(data[:4],'big');r=data[4:]
                        if valid_reply(int(p['request_id'],16),bytes.fromhex(p['request']),rid,r):replies.append({'id':'%08X'%rid,'payload':r.hex().upper()})
                        else:counts['excluded_replies']+=1
                if len(p['reads'])<64:p['reads'].append({'line':c['line'],'time_s':c['time'],'status':status,'replies':replies})
                else:counts['read_batches_omitted']+=1
        elif op=='PTIoctl' and re.search(r',\s*8:CLEAR_RX_BUFFER\b',c['args']):finish_exchange(ch)
        elif op in ('PTDisconnect','PTClose','PTOpen'):
            for key in list(pending) if op!='PTDisconnect' else [ch]:finish_exchange(key)
        current=None
    for i,line in enumerate(text.splitlines(),1):
        m=CALL.match(line)
        if m:
            finish_call();t=float(m[1]);op=m[2]
            if last_time is not None and t<last_time:
                for ch in list(pending):finish_exchange(ch)
                segment+=1;counts['time_resets']+=1
            last_time=t;ch=m[3].split(',')[0].strip()
            current=dict(op=op,ch=ch,args=m[3],time=t,line=i,segment=segment,status=0,tx=[],rx=[],sent=False)
        if current is None:continue
        em=ERROR.search(line)
        if em:current['status']=int(em[1])
        if re.search(r'\bSent 1/1\b',line):current['sent']=True
        if current['op']=='PTIoctl' and 'READ_VBATT' in current['args']:
            vm=re.search(r'Battery Voltage (\d+(?:\.\d+)?) V',line)
            if vm and 0<float(vm[1])<=30 and len(volts)<MAX_ROWS:volts.append({'time_s':current['time'],'volts':float(vm[1]),'segment':segment})
        rm=RX.search(line) if current['op']=='PTReadMsgs' else None
        tm=TX.search(line) if current['op']=='PTWriteMsgs' else None
        if rm or tm:
            finish_msg();msg={'actual':int(rm[1]) if rm else int(tm[1]),'size':int(rm[2]) if rm else int(tm[1]),'status':int(rm[3],16) if rm else 0,'hex':[]};continue
        if msg:
            d=DATA.match(line) or (CONT.match(line) if msg['hex'] else None)
            if d:msg['hex'].append(re.sub(r'\s+','',d[1]));continue
            if msg['hex']:finish_msg()
    finish_call()
    for ch in list(pending):finish_exchange(ch)
    rows.sort(key=lambda r:r['line']);counts['scoped_exchanges']=len(rows);counts['scoped_with_reply']=sum(any(b['replies'] for b in r['reads']) for r in rows);counts['partial_timeout_batches']=sum(b['status']==9 and bool(b['replies']) for r in rows for b in r['reads'])
    return {'format':'xc90-scoped-trace-1','source_sha256':hashlib.sha256(raw).hexdigest(),'scope':'ISO15765 29-bit ordinary OBD, fixed TCM reads and fixed DTC masks only; not full bus capture; no identifying requests','counts':dict(counts),'driver_error_counts':dict(errors),'voltage_samples':volts,'exchanges':rows}

def load_input(path):
    p=Path(path)
    if p.suffix.lower()!='.zip':
        if p.stat().st_size>MAX_LOG:raise ValueError('Trace exceeds 32 MiB')
        return [index_bytes(p.read_bytes())]
    try:from capture_archive import latest_rows,reconstruct
    except ImportError:from .capture_archive import latest_rows,reconstruct
    with zipfile.ZipFile(p) as z:
        rows=latest_rows(z); result=[]
        for source,r in sorted(rows.items()):
            if re.fullmatch(r'MonProJLR_.*\.txt',re.split(r'[/\\]',source)[-1],re.I):
                v=index_bytes(reconstruct(z,r));v['partial_snapshot']=bool(r.get('tail_only') or r.get('changed_during_read'));result.append(v)
        if not result:raise ValueError('No Mongoose traces in archive')
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',nargs='?');p.add_argument('--output');p.add_argument('--compare');a=p.parse_args()
    try:
        source=a.input or input('Mongoose TXT or collector ZIP: ').strip().strip('"');data=load_input(source)
        for d in data:print(json.dumps({k:v for k,v in d.items() if k not in ('exchanges','voltage_samples')},indent=2))
        if a.compare:
            other=load_input(a.compare)
            for k in ('scoped_exchanges','scoped_with_reply','partial_timeout_batches'):
                print(k,sum(d['counts'].get(k,0) for d in data),'->',sum(d['counts'].get(k,0) for d in other))
        if a.output:
            out=Path(a.output)
            with out.open('x',encoding='utf-8') as f:json.dump({'format':'xc90-trace-bundle-1','traces':data},f,indent=2)
            print('Scoped fixture written; review before sharing. Not an anonymization guarantee.')
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,'Trace indexing failed: %s\n'%e)
if __name__=='__main__':main()
