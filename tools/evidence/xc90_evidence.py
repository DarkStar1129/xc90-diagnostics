#!/usr/bin/env python3
"""Read-only evidence helper for AI-assisted work on XC90 Diagnostics.

Turns explicitly approved private exports into short, sanitized summaries
that an assistant (Claude, ChatGPT) can read. It never opens an adapter,
never writes to an input file or database, and never overwrites output.

Inputs must be listed in private/approved-inputs.txt (one path per line,
relative to the repository root, '#' comments allowed). `scan-sensitive`
is the exception: it only reports masked hits so you can decide what to
approve.

Python 3.8+ standard library only, so it also runs on the Windows 7 laptop.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
import zipfile
from collections import OrderedDict, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'workbench'))

from xc90.vida_db import load as load_research  # noqa: E402  (validates hashes, row counts, status)
from xc90.review import load_report  # noqa: E402  (validates Workbench JSON reports)

DEFAULT_ALLOWLIST = ROOT / 'private' / 'approved-inputs.txt'
SUMMARY_DIR = ROOT / 'private' / 'summaries'
VIN = re.compile(r'(?<![A-Z0-9])[A-HJ-NPR-Z0-9]{17}(?![A-Z0-9])')
SERIAL = re.compile(r'(?i)\b(serial(?:\s*(?:no|number))?|s/n)\s*[:=]\s*\S+')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')
CAVEAT = ('Sanitized summary. Historical VIDA records may include other vehicles '
          '(history scope is the exported cohort, not a proven VIN match). '
          'Absence of a code after a clear is not proof of repair.')


class EvidenceError(ValueError):
    pass


def vin_tag(vin):
    return 'vin-sha256:' + hashlib.sha256(vin.strip().upper().encode('ascii', 'replace')).hexdigest()[:12]


def looks_like_vin(text):
    return any(c.isdigit() for c in text) and any(c.isalpha() for c in text)


def approved(path, allowlist):
    """Return the resolved path only if the allowlist names it."""
    target = Path(path).resolve()
    listfile = Path(allowlist)
    if not listfile.is_file():
        raise EvidenceError('No allowlist at %s. Add the files you approve, one per line.' % listfile)
    base = listfile.resolve().parent
    names = set()
    for line in listfile.read_text(encoding='utf-8-sig').splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            entry = Path(line)
            names.add((entry if entry.is_absolute() else (ROOT / entry)).resolve())
            names.add((base / entry).resolve() if not entry.is_absolute() else entry.resolve())
    if target not in names:
        raise EvidenceError('Not approved: %s. Add it to %s first.' % (path, listfile))
    if not target.is_file():
        raise EvidenceError('Approved file is missing: %s' % path)
    return target


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def table(headers, rows):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '---|' * len(headers)]
    for row in rows:
        out.append('| ' + ' | '.join(str(x).replace('|', '/').replace('\n', ' ') for x in row) + ' |')
    return out


def research(path, allowlist):
    target = approved(path, allowlist)
    digest, manifest, data = load_research(str(target))
    return target, digest, manifest, data


def readout_order(data):
    rows = sorted(data.get('readouts', []), key=lambda r: (r['captured_at'], int(r['readout_id']) if r['readout_id'].isdigit() else 0, r['readout_id']))
    return [r['readout_id'] for r in rows], {r['readout_id']: r for r in rows}


def faults_by_readout(data):
    result = defaultdict(dict)
    for f in data.get('faults', []):
        key = (f['ecu'].strip(), f['hex_value'].strip().upper())
        result[f['readout_id']][key] = f
    return result


def header(title, sources):
    lines = ['# ' + title, '', '_' + CAVEAT + '_', '', 'Sources:']
    for name, digest in sources:
        lines.append('- `%s` sha256 `%s`' % (name, digest[:16]))
    return lines + ['']


def cmd_research_summary(args):
    target, digest, manifest, data = research(args.zip, args.allowlist)
    lines = header('Research archive summary', [(target.name, sha256_file(target))])
    lines += ['History scope: ' + str(manifest.get('history_scope', 'unknown')), '', '## Export status', '']
    lines += table(('dataset', 'status', 'rows', 'error'),
                   [(r['dataset'], r['status'], r['rows'], r['error'][:80]) for r in data['status']])
    if data.get('ecu_info'):
        lines += ['', '## ECU identification (historical)', '']
        lines += table(('ecu', 'diagnostic number', 'part number', 'variant', 'status'),
                       [(r['ecu'], r['diagnum'], r['partnum'], r['variant_id'], r['ecu_status']) for r in data['ecu_info']])
    order, readouts = readout_order(data)
    faults = faults_by_readout(data)
    if order:
        lines += ['', '## Readouts', '']
        lines += table(('readout', 'captured', 'faults', 'ECUs with faults'),
                       [(rid, readouts[rid]['captured_at'], len(faults.get(rid, {})),
                         ', '.join(sorted({k[0] for k in faults.get(rid, {})})) or '-') for rid in order])
    return lines


def cmd_fault_history(args):
    readouts, faults, sources = OrderedDict(), defaultdict(dict), []
    for path in args.zip:
        target, _, _, data = research(path, args.allowlist)
        sources.append((target.name, sha256_file(target)))
        for r in data.get('readouts', []):
            # The same VIDA readout exported twice is one readout, not two.
            readouts[(r['captured_at'], r['readout_id'])] = r
        for rid, rows in faults_by_readout(data).items():
            faults[rid].update(rows)
    ordered = sorted(readouts)
    ids = [rid for _, rid in ordered]
    history = OrderedDict()
    for rid in ids:
        for key, f in sorted(faults.get(rid, {}).items()):
            history.setdefault(key, []).append((rid, f))
    lines = header('Fault history', sources)
    lines += ['%d readouts, %d distinct ECU/code pairs.' % (len(ids), len(history)), '']
    rows = []
    for (ecu, code), seen in history.items():
        present = [rid for rid, _ in seen]
        first, last = ids.index(present[0]), ids.index(present[-1])
        gaps = sum(1 for rid in ids[first:last + 1] if rid not in present)
        later = len(ids) - 1 - last
        pattern = ('reappeared after %d absent readout(s)' % gaps if gaps else 'continuous') + \
                  ('; absent from last %d readout(s)' % later if later else '; present in latest')
        f = seen[-1][1]
        rows.append((ecu, code, f['description'][:60], present[0], present[-1],
                     '%d/%d' % (len(present), len(ids)), pattern, f['status'][:20]))
    lines += table(('ECU', 'code', 'description', 'first readout', 'last readout', 'seen', 'pattern', 'latest status'), rows)
    return lines


def cmd_readout_diff(args):
    target, _, _, data = research(args.zip, args.allowlist)
    order, readouts = readout_order(data)
    for rid in (args.before, args.after):
        if rid not in readouts:
            raise EvidenceError('Readout %s is not in this archive (have: %s)' % (rid, ', '.join(order) or 'none'))
    faults = faults_by_readout(data)
    before, after = faults.get(args.before, {}), faults.get(args.after, {})
    frames = defaultdict(int)
    for row in data.get('freeze_frames', []):
        frames[(row['readout_id'], row['fault_id'])] += 1
    lines = header('Readout comparison %s -> %s' % (args.before, args.after), [(target.name, sha256_file(target))])
    lines += ['Before: readout %s captured %s' % (args.before, readouts[args.before]['captured_at']),
              'After: readout %s captured %s' % (args.after, readouts[args.after]['captured_at']), '']
    for title, keys in (('Gone after (cleared or no longer reported)', sorted(set(before) - set(after))),
                        ('Still present', sorted(set(before) & set(after))),
                        ('New after', sorted(set(after) - set(before)))):
        lines += ['## %s: %d' % (title, len(keys)), '']
        if keys:
            source = after if title == 'New after' else before
            lines += table(('ECU', 'code', 'description', 'status before', 'status after', 'freeze-frame rows before'),
                           [(k[0], k[1], source[k]['description'][:60],
                             before[k]['status'][:20] if k in before else '-',
                             after[k]['status'][:20] if k in after else '-',
                             frames.get((args.before, before[k]['fault_id']), 0) if k in before else '-') for k in keys])
            lines.append('')
    return lines


def cmd_docs_search(args):
    target, _, _, data = research(args.zip, args.allowlist)
    catalog = data.get('document_catalog')
    if not catalog:
        raise EvidenceError('This archive has no document_catalog dataset.')
    words = [w.casefold() for w in args.term]
    allowed = None
    if args.model_id or args.year_id:
        allowed = {p['document_id'] for p in data.get('document_profiles', [])
                   if (not args.model_id or p['model_id'] == args.model_id) and (not args.year_id or p['year_id'] == args.year_id)}
    hits = [r for r in catalog
            if all(w in ' '.join((r['vcc_number'], r['title'], r['path'])).casefold() for w in words)
            and (allowed is None or r['document_id'] in allowed)]
    lines = header('Service document metadata search: ' + ' '.join(args.term), [(target.name, sha256_file(target))])
    lines += ['%d of %d catalog rows match%s. Metadata only; no document bodies.' %
              (len(hits), len(catalog), '' if allowed is None else ' (profile filter applied)'), '']
    lines += table(('VCC', 'title', 'path'), [(r['vcc_number'], r['title'][:80], r['path'][:60]) for r in hits[:args.limit]])
    return lines


def cmd_report_summary(args):
    target = approved(args.json, args.allowlist)
    report = load_report(str(target))
    adapter = report.get('adapter') or {}
    lines = header('Workbench report summary', [(target.name, sha256_file(target))])
    lines += ['- Workbench %s, source **%s**, exported %s' % (report.get('version'), report.get('source'), report.get('exported_utc')),
              '- Adapter API %s, driver %s, firmware %s' % (adapter.get('api'), adapter.get('driver'), adapter.get('firmware')),
              '- VIN responses: ' + (', '.join('%s %s' % (a, vin_tag(v)) for a, v in sorted((report.get('vins') or {}).items())) or 'none'),
              '- Samples %d, issues %d, trace rows omitted' % (len(report.get('samples') or []), len(report.get('issues') or [])), '']
    codes = report.get('codes') or {}
    if codes:
        lines += ['## Generic OBD codes', '']
        lines += table(('responder', 'kind', 'codes', 'status'),
                       [(r.get('address'), r.get('kind'), ', '.join(r.get('codes') or []) or 'none reported', r.get('status')) for r in codes.values()])
        lines.append('')
    for name, row in sorted((report.get('monitors') or {}).items()):
        lines.append('- MIL %s on %s; reported DTC count %s' % ('ON' if row.get('mil_on') else 'OFF', name, row.get('reported_dtc_count')))
    checks = report.get('diagnostic_checks') or []
    if checks:
        lines += ['', '## Read-only checks', '']
        lines += table(('time', 'status', 'steps'), [(c.get('time_utc'), c.get('status'), len(c.get('steps') or [])) for c in checks])
    scans = report.get('module_scans') or []
    if scans:
        lines += ['', '## Latest module scan', '']
        lines += table(('module', 'target', 'status'), [(m.get('module'), m.get('target'), m.get('status')) for m in scans[-1].get('modules', [])])
    return lines


def cmd_scan_sensitive(args):
    lines, total = ['# Sensitive-content scan (masked)', ''], 0
    for path in args.file:
        raw = Path(path).read_bytes()[:64 * 1024 * 1024]
        text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8', errors='replace')
        hits = []
        for number, line in enumerate(text.splitlines(), 1):
            for m in VIN.finditer(line.upper()):
                if looks_like_vin(m.group()):
                    hits.append((number, 'VIN-like', m.group()[:3] + '*' * 14))
            for m in SERIAL.finditer(line):
                hits.append((number, 'serial label', m.group(1) + ': ***'))
            for m in EMAIL.finditer(line):
                hits.append((number, 'email', '***@' + m.group().split('@', 1)[1]))
        total += len(hits)
        lines += ['## %s: %d hit(s)' % (Path(path).name, len(hits)), '']
        lines += table(('line', 'kind', 'masked'), hits[:200]) if hits else ['No hits.']
        lines.append('')
    lines.append('Masked output only. A clean scan does not prove a file is safe to share.')
    return lines, total


def write_output(lines, out):
    text = '\n'.join(lines).rstrip() + '\n'
    if not out:
        sys.stdout.write(text)
        return
    target = Path(out).resolve()
    allowed_root = SUMMARY_DIR.resolve()
    if allowed_root not in target.parents:
        raise EvidenceError('Write summaries under %s' % SUMMARY_DIR)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'x', encoding='utf-8', newline='\n') as stream:  # never overwrite
        stream.write(text)
    print('Wrote ' + str(target))


def parser():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--allowlist', default=str(DEFAULT_ALLOWLIST), help='approved inputs list (default private/approved-inputs.txt)')
    p.add_argument('--out', help='new file under private/summaries/ (default stdout)')
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('research-summary', help='status, ECUs and readouts in a Collector research ZIP')
    s.add_argument('zip')
    s = sub.add_parser('fault-history', help='per ECU/code timeline across one or more research ZIPs')
    s.add_argument('zip', nargs='+')
    s = sub.add_parser('readout-diff', help='codes gone, kept and new between two VIDA readouts')
    s.add_argument('zip')
    s.add_argument('--before', required=True)
    s.add_argument('--after', required=True)
    s = sub.add_parser('docs-search', help='search service document metadata (no bodies)')
    s.add_argument('zip')
    s.add_argument('term', nargs='+')
    s.add_argument('--model-id')
    s.add_argument('--year-id')
    s.add_argument('--limit', type=int, default=40)
    s = sub.add_parser('report-summary', help='sanitized summary of a Workbench JSON report')
    s.add_argument('json')
    s = sub.add_parser('scan-sensitive', help='masked VIN/serial/email scan of any text file')
    s.add_argument('file', nargs='+')
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    commands = {'research-summary': cmd_research_summary, 'fault-history': cmd_fault_history,
                'readout-diff': cmd_readout_diff, 'docs-search': cmd_docs_search,
                'report-summary': cmd_report_summary}
    try:
        if args.command == 'scan-sensitive':
            lines, hits = cmd_scan_sensitive(args)
            write_output(lines, args.out)
            return 1 if hits else 0
        write_output(commands[args.command](args), args.out)
        return 0
    except (EvidenceError, ValueError, KeyError, OSError, zipfile.BadZipFile, csv.Error) as exc:
        sys.stderr.write('xc90_evidence: %s\n' % exc)
        return 2


if __name__ == '__main__':
    sys.exit(main())
