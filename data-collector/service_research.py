"""Offline service-operation procedure candidates and before/after evidence. No vehicle commands."""
import argparse,json,zipfile
from pathlib import Path
from archive_check import inspect
from research_coverage import read_sql
from service_validation import sri_report,review_audit
from service_bundle import build_bundle,review_input
from service_evidence import OPERATIONS, procedure_candidates,compare_recordings,write_report

def plan(path,operation):
    report=inspect(path)
    if report['kind']!='VIDA SQL research':raise ValueError('SQL research ZIP required')
    with zipfile.ZipFile(path) as z:data=read_sql(z)
    return {'format':'xc90-service-plan-1','operation':operation,'candidates':procedure_candidates(data,operation),'source_archive':Path(path).name,'note':'Catalog candidates only. Verify procedure applicability and use supported service methods. No automatic clear or reset.', 'checklist':['Record completed maintenance, service date and odometer if relevant','Record actual operation method and exact applicable VIDA procedure','Save pre-operation faults, freeze frames and readiness; record reminder display if applicable','Record ignition state and supply voltage; follow manufacturer prerequisites','Use supported external method only; record result and any errors','Collect distinct post-operation fault/readiness evidence and reminder display','Preserve both reports; missing readings are unknown, not zero','Record next service date/mileage separately; no factory interval assumed']}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--plan');g.add_argument('--before');g.add_argument('--sri');g.add_argument('--audit');g.add_argument('--bundle-audit');p.add_argument('--external');p.add_argument('--post-report');p.add_argument('--after');p.add_argument('--operation',choices=OPERATIONS,default=OPERATIONS[2]);p.add_argument('--output',required=True);a=p.parse_args()
    try:
        if a.before and not a.after:raise ValueError('After JSON required')
        if not a.before and a.after:raise ValueError('After JSON is only for comparison')
        if a.bundle_audit:
            if not a.external:raise ValueError('Original pre-service report required')
            report=build_bundle(a.bundle_audit,a.external,a.output,a.post_report);print(json.dumps(report,indent=2));print('Private bundle: '+a.output);return 0
        if a.external or a.post_report:raise ValueError('External reports are only for bundle creation')
        if a.sri:
            info=inspect(a.sri)
            if info['kind']!='VIDA SQL research':raise ValueError('SQL archive required')
            from research_coverage import hash_file
            with zipfile.ZipFile(a.sri) as z:report=sri_report(read_sql(z),hash_file(a.sri))
        elif a.audit:report=review_input(a.audit)
        else:report=plan(a.plan,a.operation) if a.plan else compare_recordings(a.before,a.after)
        write_report(a.output,report);print(json.dumps(report,indent=2));print('Private output: '+a.output)
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as e:p.exit(2,str(e)+'\n')
if __name__=='__main__':raise SystemExit(main())
