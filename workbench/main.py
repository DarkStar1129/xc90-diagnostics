#!/usr/bin/env python3
"""Desktop entry point; --demo-report and --list-drivers do not open hardware."""
import argparse
import json
import sys


def main():
    if sys.version_info < (3, 8):
        sys.exit("Python 3.8 or newer required by this transitional source; supported Windows runtime is Python 3.14 x86 (Mongoose), x64 for offline CLI.")
    parser = argparse.ArgumentParser(description="XC90 Workbench: diagnostics and guarded experimental emissions clear")
    parser.add_argument("--list-drivers", action="store_true", help="List registered drivers; no DLL is loaded")
    parser.add_argument("--demo-report", metavar="PATH", help="Write a SIMULATED JSON report without hardware")
    parser.add_argument("--acceptance-summary", metavar="PATH", help="Privacy-minimized offline transport and voltage summary")
    parser.add_argument("--review-report", metavar="PATH", help="Review a saved Workbench JSON without loading a driver")
    parser.add_argument("--review-output", metavar="PATH", help="Save --review-report as UTF-8 text instead of printing")
    parser.add_argument("--compare-reports", nargs=2, metavar=("BASELINE", "FOLLOW_UP"),
                        help="Compare two saved Workbench JSON files without hardware")
    parser.add_argument("--compare-output", metavar="PATH", help="Save --compare-reports as UTF-8 text")
    parser.add_argument("--vida-log", metavar="PATH", help="Inspect a saved VIDA text log offline")
    parser.add_argument("--vida-output", metavar="PATH", help="Save --vida-log inspection as UTF-8 text")
    parser.add_argument("--tcm-evidence", nargs="+", metavar="LOG", help="Summarize up to eight saved VIDA logs")
    parser.add_argument("--tcm-report", metavar="JSON", help="Optional Workbench report for --tcm-evidence")
    parser.add_argument("--tcm-output", metavar="PATH", help="Save --tcm-evidence as UTF-8 text")
    parser.add_argument("--tcm-parameters", nargs="+", metavar="FILE", help="Summarize raw TCM parameters in up to 8 logs/JSON files offline")
    parser.add_argument("--parameters-output", metavar="PATH", help="Save --tcm-parameters as UTF-8 text")
    parser.add_argument("--fault-report", metavar="JSON", help="Summarize saved module faults offline")
    parser.add_argument("--fault-output", metavar="PATH", help="Save --fault-report summary as text")
    parser.add_argument("--body-log", metavar="LOG", help="Inspect fixed body-module reads in a saved VIDA log offline")
    parser.add_argument("--cem-report", metavar="JSON", help="Review saved CEM checks without hardware")
    parser.add_argument("--cem-compare", nargs=2, metavar=("BASELINE", "FOLLOW_UP"), help="Compare latest CEM raw blocks")
    parser.add_argument("--cem-output", metavar="PATH", help="Save CEM review/comparison as text")
    parser.add_argument("--debug-logs", nargs="+", metavar="TXT", help="Inspect Mongoose debug snapshots offline")
    research_group = parser.add_mutually_exclusive_group()
    research_group.add_argument("--research-log", metavar="LOG_OR_ZIP", help="Inspect VIDA live evidence offline")
    research_group.add_argument("--research-baseline", action="store_true", help="Review bundled November 27 evidence offline")
    research_group.add_argument("--research-cold-baseline", action="store_true", help="Review the second November 27 session")
    research_group.add_argument("--research-library", action="store_true", help="Review the local evidence library (seeds bundled sessions)")
    research_group.add_argument("--vida-db-import", metavar="ZIP", help="Import Collector VIDA SQL research ZIP offline")
    research_group.add_argument("--vida-db-search", metavar="TERM", help="Search imported variant/parameter metadata")
    research_group.add_argument("--vida-db-library", action="store_true", help="Review imported VIDA SQL research")
    research_group.add_argument("--definition-audit", action="store_true", help="Offline CarCom candidate decoding audit")
    research_group.add_argument("--recorded-replay", choices=("nov27_cold","nov28_off","nov28_idle"), help="Offline recorded measurement timeline")
    parser.add_argument("--research-session", metavar="TIMESTAMP", help="Select exact VIDA logsession header; default latest")
    parser.add_argument("--research-db", metavar="SQLITE3", help="Explicitly persist selected evidence or choose library location")
    parser.add_argument("--research-csv", metavar="PATH", help="Export raw evidence inventory")
    parser.add_argument("--research-json", metavar="PATH", help="Export structured evidence")
    args = parser.parse_args()
    if (args.research_csv or args.research_json) and not (args.research_log or args.research_baseline or args.research_cold_baseline):
        parser.error("Research outputs require --research-log or --research-baseline")
    if args.research_session and not args.research_log: parser.error("--research-session requires --research-log")
    if args.research_db and not (args.research_log or args.research_baseline or args.research_cold_baseline or args.research_library or args.vida_db_import or args.vida_db_library or args.vida_db_search or args.definition_audit or args.recorded_replay): parser.error("--research-db requires an offline research operation")
    if sum((bool(args.research_log or args.research_baseline or args.research_cold_baseline or args.research_library or args.vida_db_import or args.vida_db_library or args.vida_db_search or args.definition_audit or args.recorded_replay), bool(args.debug_logs), bool(args.cem_report), bool(args.cem_compare), bool(args.body_log), bool(args.fault_report), args.list_drivers, bool(args.demo_report), bool(args.review_report), bool(args.compare_reports), bool(args.vida_log), bool(args.tcm_evidence), bool(args.tcm_parameters), bool(args.acceptance_summary))) > 1:
        parser.error("Choose only one operation: list drivers, demo, review, comparison, VIDA log inspection, TCM evidence, or TCM parameter summary.")
    if args.review_output and not args.review_report:
        parser.error("--review-output requires --review-report.")
    if args.compare_output and not args.compare_reports:
        parser.error("--compare-output requires --compare-reports.")
    if args.vida_output and not args.vida_log:
        parser.error("--vida-output requires --vida-log.")
    if (args.tcm_report or args.tcm_output) and not args.tcm_evidence:
        parser.error("--tcm-report and --tcm-output require --tcm-evidence")
    if args.parameters_output and not args.tcm_parameters:
        parser.error("--parameters-output requires --tcm-parameters")
    if args.fault_output and not args.fault_report:
        parser.error("--fault-output requires --fault-report")
    if args.cem_output and not (args.cem_report or args.cem_compare):
        parser.error("--cem-output requires --cem-report or --cem-compare")
    if args.acceptance_summary:
        from xc90.acceptance_summary import summarize
        from xc90.review import load_report
        try:
            print(json.dumps(summarize(load_report(args.acceptance_summary)), indent=2, allow_nan=False))
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
            parser.exit(1, "Acceptance summary failed (%s)\n" % type(exc).__name__)
        return
    if args.definition_audit or args.recorded_replay:
        from xc90.definition_engine import audit,replay_text
        from xc90.knowledge import default_path
        import sqlite3
        try: print(audit(args.research_db or default_path()) if args.definition_audit else replay_text(args.recorded_replay))
        except (OSError, ValueError, sqlite3.Error) as exc: parser.exit(1,"Offline research failed: %s\n"%exc)
    elif args.vida_db_import or args.vida_db_library or args.vida_db_search:
        from xc90.vida_db import ingest, library, search
        from xc90.knowledge import default_path
        import sqlite3, zipfile, csv
        try:
            if args.vida_db_import:
                added, report=ingest(args.vida_db_import,args.research_db or default_path())
                print("SQL research import: "+("added" if added else "already present"))
                print(report)
            elif args.vida_db_search: print(search(args.research_db or default_path(),args.vida_db_search))
            else: print(library(args.research_db or default_path()))
        except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, zipfile.BadZipFile, csv.Error, UnicodeError) as exc:
            parser.exit(1,"VIDA database review failed: %s\n" % exc)
    elif args.research_library:
        from xc90.knowledge import library, default_path
        import sqlite3
        try: print(library(args.research_db or default_path()))
        except (OSError, ValueError, sqlite3.Error) as exc: parser.exit(1, "Knowledge library failed: %s\n" % exc)
    elif args.research_log or args.research_baseline or args.research_cold_baseline:
        import zipfile, sqlite3
        from xc90.research import load, baseline, render, export_csv
        from xc90.review import save_text
        from pathlib import Path
        try:
            data = load(args.research_log, args.research_session) if args.research_log else baseline(args.research_cold_baseline)
            protected = [args.research_log] if args.research_log else [str(Path(__file__).parent / 'xc90' / 'nov27_evidence.json'), str(Path(__file__).parent / 'xc90' / 'nov27_cold_evidence.json')]
            if args.research_csv and args.research_json and Path(args.research_csv).resolve() == Path(args.research_json).resolve():
                raise ValueError('Choose different CSV and JSON destinations')
            if args.research_db and any(Path(args.research_db).resolve()==Path(x).resolve() for x in protected+[x for x in (args.research_csv,args.research_json) if x]):
                raise ValueError('Database must differ from sources and output files')
            if args.research_csv: export_csv(data, args.research_csv, protected)
            if args.research_json: save_text(args.research_json, json.dumps(data, indent=2), protected)
            if args.research_db:
                from xc90.knowledge import save
                added,_=save(args.research_db,data)
                print('Library snapshot '+('added' if added else 'already present'))
            print(render(data))
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, RecursionError, sqlite3.Error) as exc:
            parser.exit(1, "Offline research failed: %s\n" % exc)
    elif args.debug_logs:
        from xc90.debug_evidence import load_many, render
        try: print(render(load_many(args.debug_logs)))
        except (OSError, ValueError) as exc: parser.exit(1, "Debug review failed: %s\n" % exc)
    elif args.cem_report or args.cem_compare:
        from xc90.body_review import render, compare
        from xc90.review import load_report, save_text
        try:
            paths = args.cem_compare or [args.cem_report]
            content = (compare(load_report(paths[0]), load_report(paths[1]), *paths)
                       if args.cem_compare else render(load_report(paths[0]), paths[0]))
            if args.cem_output: save_text(args.cem_output, content, paths)
            else: print(content)
        except (OSError, ValueError, TypeError, RecursionError) as exc:
            parser.exit(1, "CEM review failed: %s\n" % exc)
    elif args.body_log:
        from xc90.vida_log import load_log
        from xc90.body import render
        try:
            print(render(load_log(args.body_log), args.body_log))
        except (OSError, ValueError) as exc:
            parser.exit(1, "Body log inspection failed: %s\n" % exc)
    elif args.fault_report:
        from xc90.fault_review import render
        from xc90.review import load_report, save_text
        try:
            content = render(load_report(args.fault_report))
            if args.fault_output:
                save_text(args.fault_output, content, (args.fault_report,))
            else:
                print(content)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, "Fault summary failed: %s\n" % exc)
    elif args.tcm_parameters:
        from xc90.tcm_parameters import load_parameter_summary
        from xc90.review import save_text
        try:
            content = load_parameter_summary(args.tcm_parameters)
            if args.parameters_output:
                save_text(args.parameters_output, content, args.tcm_parameters)
                print("Saved offline TCM parameter summary: " + args.parameters_output)
            else:
                print(content)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, "TCM parameter summary failed: %s\n" % exc)
    elif args.tcm_evidence:
        from xc90.tcm_evidence import load_evidence
        from xc90.review import save_text
        try:
            content = load_evidence(args.tcm_evidence, args.tcm_report)
            if args.tcm_output:
                protected = args.tcm_evidence + ([args.tcm_report] if args.tcm_report else [])
                save_text(args.tcm_output, content, protected)
                print("Saved offline TCM evidence: " + args.tcm_output)
            else:
                print(content)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, "TCM evidence failed: %s\n" % exc)
    elif args.vida_log:
        from xc90.vida_log import load_log, render_log_review
        from xc90.review import save_text
        try:
            content = render_log_review(load_log(args.vida_log), args.vida_log)
            if args.vida_output:
                save_text(args.vida_output, content, (args.vida_log,))
                print("Saved offline VIDA inspection: " + args.vida_output)
            else:
                print(content)
        except (OSError, ValueError) as exc:
            parser.exit(1, "VIDA inspection failed: %s\n" % exc)
    elif args.compare_reports:
        from xc90.compare import render_comparison
        from xc90.review import load_report, save_text
        try:
            a, b = args.compare_reports
            content = render_comparison(load_report(a), load_report(b), a, b)
            if args.compare_output:
                save_text(args.compare_output, content, (a, b))
                print("Saved offline comparison: " + args.compare_output)
            else:
                print(content)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, "Comparison failed: %s\n" % exc)
    elif args.review_report:
        from xc90.review import load_report, render_review, save_text
        try:
            content = render_review(load_report(args.review_report))
            if args.review_output:
                save_text(args.review_output, content, (args.review_report,))
                print("Saved offline review: " + args.review_output)
            else:
                print(content)
        except (OSError, ValueError, RecursionError) as exc:
            parser.exit(1, "Review failed: %s\n" % exc)
    elif args.list_drivers:
        from xc90.j2534 import discover_drivers
        print(json.dumps(discover_drivers(), indent=2))
    elif args.demo_report:
        from xc90.session import Session, Simulator
        session = Session(Simulator(), "SIMULATOR")
        try:
            session.open()
            session.discover()
            session.read_vin()
            session.scan_codes()
            session.snapshot()
            session.diagnostic_check()
            session.export_json(args.demo_report)
            print("Saved SIMULATED report: " + args.demo_report)
        finally:
            session.close()
    else:
        from xc90.ui import launch
        launch()


if __name__ == "__main__":
    main()
