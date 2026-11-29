"""Offline Mongoose debug evidence. Never loads a driver or replays messages."""
import re
from collections import Counter
from pathlib import Path
from .body import cem_status_frames

LIMIT = 32 * 1024 * 1024
CALL = re.compile(r'^(?:>>|<<)\s+([\d.]+)s PT(Write|Read)Msgs\((\d+),')
META = re.compile(r'Msg\[\d+\](?: [\d.]+s\.)? (\d+):\w+\. (?:Actual data (\d+) of )?(\d+) bytes\. (?:RxS|TxF)=([0-9a-fA-F]{8})')


def inspect_bytes(raw):
    if len(raw)>LIMIT:raise ValueError('Debug log exceeds 32 MiB.')
    text=raw.decode('cp1252') # Byte-preserving offsets for cumulative prefix comparisons.
    if '\x00' in text:raise ValueError('Expected a plain Mongoose debug text log.')
    events=[]; pending={}; call=None; meta=None; offset=0; malformed=0
    def finish(channel):
        item=pending.pop(channel,None)
        if item is None:return
        try:
            if item['invalid']:raise ValueError('Invalid response metadata')
            value=cem_status_frames(item['frames']).hex().upper()
            events.append(dict(kind='key',value=value,end=item['end'],time=item['time']))
        except ValueError:
            events.append(dict(kind='incomplete',value='CEM key exchange incomplete or inconsistent',end=item['end'],time=item['time']))
    for line in text.splitlines(keepends=True):
        offset+=len(line)
        if not line.endswith(('\n','\r')):break # snapshots often stop midway through a line
        match=CALL.match(line)
        if match:
            time,direction,channel=match.groups();call=(direction,int(channel),time);meta=None
            if direction=='Write':finish(int(channel))
            continue
        if line.startswith(('++','--','**')):
            # An API boundary must not pair responses across a channel reset or buffer clear.
            if any(x in line for x in ('PTClose(', 'PTOpen(', 'PTDisconnect(', 'PTConnect(', 'CLEAR_RX_BUFFER')):
                for channel in list(pending):finish(channel)
            call=None;meta=None
        match=META.search(line)
        if match:meta=match.groups();continue
        if '\\__' not in line or call is None or meta is None:continue
        direction,channel,time=call
        protocol,actual,size,flags=meta;meta=None
        tail=line.split('\\__',1)[1].strip()
        if not re.fullmatch(r'[0-9a-fA-F]{2}(?:\s+[0-9a-fA-F]{2})*',tail):continue
        payload=bytes.fromhex(tail)
        if len(payload)!=int(size):
            malformed+=1
            if direction=='Read' and channel in pending:pending[channel]['invalid']=True
            continue
        if direction=='Write':
            events.append(dict(kind='tx',value=payload.hex().upper(),end=offset,time=time))
            if int(protocol)==0x8004 and int(flags,16)==0x100 and payload==bytes.fromhex('000FFFFECD40A66C41010000'):
                pending[channel]=dict(frames=[],end=offset,time=time,invalid=False)
        elif channel in pending:
            # Indications are ignored, but any actual wrong-source/frame evidence invalidates this narrow exchange.
            if int(flags,16)&0x09:continue
            item=pending[channel];item['end']=offset
            if int(protocol)!=0x8004 or int(flags,16)!=0x100 or actual is None or int(actual)!=12 or len(payload)!=12:
                item['invalid']=True
            else:item['frames'].append((int.from_bytes(payload[:4],'big'),payload[4:]))
    for channel in list(pending):finish(channel)
    return dict(events=events,malformed=malformed,truncated=bool(text and not text.endswith(('\n','\r'))))


def summarize(inputs):
    """Inputs are (name, raw bytes). Exact prefixes are checked, never inferred from names."""
    inputs=list(inputs)
    if not 1<=len(inputs)<=12:raise ValueError('Choose between 1 and 12 logs.')
    if sum(len(raw) for _,raw in inputs)>64*1024*1024:raise ValueError('Combined logs exceed 64 MiB.')
    results=[]; previous=[]
    # Smallest first only establishes possible prefix ancestry, not chronological order.
    for name,raw in sorted(inputs,key=lambda pair:len(pair[1])):
        if len(raw)>LIMIT:raise ValueError('Debug log exceeds 32 MiB.')
        parents=[(n,b) for n,b in previous if raw.startswith(b)]
        parent=max(parents,key=lambda pair:len(pair[1])) if parents else None
        parsed=inspect_bytes(raw); boundary=len(parent[1]) if parent else 0
        # Incomplete trailing exchange is provisional; it is not counted as a complete reply.
        events=[e for e in parsed['events'] if e['end']>boundary]
        result=dict(name=str(name),parent=parent[0] if parent else None,
                    duplicate=bool(parent and raw==parent[1]),
                    tx=dict(Counter(e['value'] for e in events if e['kind']=='tx')),
                    keys=dict(Counter(e['value'] for e in events if e['kind']=='key')),
                    incomplete=sum(e['kind']=='incomplete' for e in events),
                    truncated=parsed['truncated'],malformed=parsed['malformed'])
        results.append(result);previous.append((name,raw))
    return results


def load_many(paths):
    if not 1<=len(paths)<=12:raise ValueError('Choose between 1 and 12 logs.')
    items=[];total=0
    for path in paths:
        with open(path,'rb') as f:raw=f.read(LIMIT+1)
        total+=len(raw)
        if len(raw)>LIMIT or total>64*1024*1024:raise ValueError('Log size limit exceeded (32 MiB each / 64 MiB total).')
        items.append((Path(path).name,raw))
    return summarize(items)


def render(results):
    lines=['MONGOOSE DEBUG EVIDENCE — OFFLINE',
           'Counts are recorded submitted messages, not proof that every command succeeded.',
           'Exact-prefix snapshots count only newly completed message lines/replies.',
           'Independent logs are analyzed separately; no vehicle identity match is inferred.',
           'Nothing in an imported log is executed or replayed.']
    for r in results:
        lines+=['',r['name'], 'Exact prefix parent: '+str(r['parent'] or 'none (independent log)'),
                'Duplicate snapshot: '+str(r['duplicate']),
                'Truncated final line ignored: '+str(r['truncated']),
                'Rejected complete-line byte-length mismatches (whole file): '+str(r['malformed']),
                'New complete key replies: '+str(sum(r['keys'].values())),
                'New incomplete/unverified key exchanges: '+str(r['incomplete'])]
        for raw,count in sorted(r['keys'].items()):lines.append('  %dx key block %s'%(count,raw))
        lines.append('Submitted messages in added portion:')
        for raw,count in sorted(r['tx'].items()):lines.append('  %dx %s'%(count,raw))
    lines+=['','Repeated 6C41 reads do not reveal which bits VIDA uses for each displayed field.',
            'Use screenshot labels as reference observations, not as an automatic decoder.']
    return '\n'.join(lines)+'\n'
