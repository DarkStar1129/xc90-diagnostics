"""Compare explicitly selected historical VIDA SQL readouts; no vehicle association inferred."""
import argparse, collections, datetime, json, re, zipfile
from pathlib import Path
from archive_check import inspect
from research_coverage import read_sql, hash_file

def select(data, rid):
    if not re.fullmatch(r'\d{1,12}',str(rid)):raise ValueError('Explicit numeric readout ID required')
    status={r['dataset']:r['status'] for r in data['status']}
    if any(status.get(k)!='ok' for k in ('readouts','faults')):raise ValueError('Readouts/faults dataset failed or missing')
    rows=[r for r in data['readouts'] if r['readout_id']==str(rid)]
    if len(rows)!=1:raise ValueError('Readout missing or ambiguous')
    row=rows[0];t=datetime.datetime.fromisoformat(row['captured_at']);faults={}
    for r in data['faults']:
        if r['readout_id']!=str(rid):continue
        module=r['ecu'].strip().upper();code=r['hex_value'].strip().upper()
        if not re.fullmatch(r'[A-Z0-9-]{1,16}',module) or not re.fullmatch(r'(?:0X)?[0-9A-F]{1,12}|[PCBU][0-9A-F]{4,6}',code):raise ValueError('Invalid module/code field')
        key=(module,re.sub('^0X','',code))
        if key in faults:raise ValueError('Duplicate module/code in selected readout; compare manually')
        faults[key]={'status':r['status'],'mileage_km':r['mileage_km'] or None}
    return row,t,faults

def compare_data(before,after,bid,aid):
    b,bt,bf=select(before,bid);a,at,af=select(after,aid)
    if b['workshop_id']!=a['workshop_id'] or not b['workshop_id'] or b['ecu_type']!=a['ecu_type']:raise ValueError('Different workshop or readout type; no safe association')
    if bt>=at or str(bid)==str(aid):raise ValueError('Select distinct chronological readouts')
    rows=[]
    for k in sorted(set(bf)|set(af)):
        rows.append({'module':k[0],'code':k[1],'classification':'still listed (may have returned)' if k in bf and k in af else 'not listed after (coverage unknown)' if k in bf else 'newly listed','before':bf.get(k),'after':af.get(k)})
    return {'format':'xc90-vida-readout-diff-1','before_id':str(bid),'after_id':str(aid),'before_time':b['captured_at'],'after_time':a['captured_at'],'rows':rows,'counts':dict(collections.Counter(r['classification'] for r in rows)),'note':'Historical SQL records; same workshop/type is not VIN authentication. Missing code does not establish successful clearing, completed monitor, or ECU coverage. Reappearance requires an intervening verified absence.'}

def load(path):
    r=inspect(path)
    if r['kind']!='VIDA SQL research':raise ValueError('SQL research archive required')
    with zipfile.ZipFile(path) as z:return read_sql(z)

def compare(before,after,bid,aid):
    bh,ah=hash_file(before),hash_file(after)
    r=compare_data(load(before),load(after),bid,aid)
    if (bh,ah)!=(hash_file(before),hash_file(after)):raise ValueError('SQL archive changed during comparison')
    r['before_sha256']=bh;r['after_sha256']=ah;return r

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('--after');p.add_argument('--before-id',required=True);p.add_argument('--after-id',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    try:
        r=compare(a.before,a.after or a.before,a.before_id,a.after_id)
        with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2,allow_nan=False)
        print('Private comparison saved. '+str(r['counts']))
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':main()
