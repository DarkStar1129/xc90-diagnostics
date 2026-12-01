"""Offline tests for the evidence helper. Synthetic data only; no VINs from real vehicles."""
import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import xc90_evidence as ev  # noqa: E402
from xc90.vida_db import REQUIRED  # noqa: E402

SYNTHETIC_VIN = 'YV1TEST0000000001'  # format-valid, not a real vehicle


def research_zip(path, faults=None, readouts=None):
    data = {
        'readouts': readouts or [('5', 'W1', '2026-11-27 10:00', '0'), ('6', 'W1', '2026-11-29 09:00', '0'),
                                 ('7', 'W1', '2026-11-30 12:00', '0')],
        'faults': faults or [('21', '5', 'ECM', 'P0171', 'raw-a', 'Fuel trim lean', 'no', '206500'),
                             ('22', '5', 'UEM', '0004', 'raw-b', 'Siren communication', 'no', '206500'),
                             ('31', '6', 'UEM', '0004', 'raw-b', 'Siren communication', 'no', '206540'),
                             ('41', '7', 'ECM', 'P0171', 'raw-a', 'Fuel trim lean', 'no', '206600'),
                             ('42', '7', 'CEM', '1A5D', 'raw-c', 'Synthetic body code', 'no', '206600')],
        'freeze_frames': [('21', '5', 'Coolant', '86 C'), ('21', '5', 'Load', '20 %')],
        'ecu_info': [('1', 'W1', 'ECM', '30788964 AA', '30788964', '2015', '7A', 'ok')],
        'document_catalog': [('d1', 'VCC-111111-1', 'Lambda sensor, replacing', '/engine/a'),
                             ('d2', 'VCC-222222-2', 'Lambda sensor, checking', '/engine/b'),
                             ('d3', 'VCC-333333-3', 'Wiper motor, replacing', '/body/c')],
        'document_profiles': [('d1', '100', '2007'), ('d2', '100', '2015'), ('d3', '100', '2007')],
    }
    data['status'] = [(k, 'ok', str(len(rows)), '') for k, rows in data.items()]
    files = {}
    for key, rows in data.items():
        buffer = io.StringIO(newline='')
        writer = csv.writer(buffer)
        writer.writerow(REQUIRED[key])
        writer.writerows(rows)
        files[key + '.csv'] = buffer.getvalue().encode('utf-8-sig')
    with zipfile.ZipFile(path, 'w') as z:
        for name, raw in files.items():
            z.writestr(name, raw)
        z.writestr('manifest.json', json.dumps({'format': 'xc90-vida-research-1', 'history_scope': 'synthetic',
                                                'files': {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}}))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = ev.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.zip = self.dir / 'research.zip'
        research_zip(self.zip)
        self.allow = self.dir / 'approved-inputs.txt'
        self.allow.write_text('# approved\nresearch.zip\n', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def args(self, *rest):
        return ('--allowlist', str(self.allow)) + rest

    def test_unlisted_input_is_refused(self):
        other = self.dir / 'other.zip'
        research_zip(other)
        code, out, err = run(*self.args('research-summary', str(other)))
        self.assertEqual(code, 2)
        self.assertIn('Not approved', err)
        self.assertEqual(out, '')

    def test_missing_allowlist_is_refused(self):
        code, _, err = run('--allowlist', str(self.dir / 'none.txt'), 'research-summary', str(self.zip))
        self.assertEqual(code, 2)
        self.assertIn('No allowlist', err)

    def test_tampered_archive_is_rejected(self):
        with zipfile.ZipFile(self.zip, 'a') as z:
            z.writestr('extra.csv', b'x')
        code, _, err = run(*self.args('research-summary', str(self.zip)))
        self.assertEqual(code, 2)

    def test_research_summary_omits_workshop_ids(self):
        code, out, _ = run(*self.args('research-summary', str(self.zip)))
        self.assertEqual(code, 0)
        self.assertIn('| 5 | 2026-11-27 10:00 | 2 | ECM, UEM |', out)
        self.assertNotIn('W1', out)

    def test_fault_history_patterns(self):
        code, out, _ = run(*self.args('fault-history', str(self.zip)))
        self.assertEqual(code, 0)
        rows = {line.split('|')[1].strip() + '/' + line.split('|')[2].strip(): line for line in out.splitlines() if line.startswith('| ') and 'ECU' not in line}
        self.assertIn('reappeared after 1 absent readout(s)', rows['ECM/P0171'])
        self.assertIn('2/3', rows['ECM/P0171'])
        self.assertIn('absent from last 1 readout(s)', rows['UEM/0004'])
        self.assertIn('present in latest', rows['CEM/1A5D'])

    def test_same_archive_twice_is_not_double_counted(self):
        code, out, _ = run(*self.args('fault-history', str(self.zip), str(self.zip)))
        self.assertEqual(code, 0)
        self.assertIn('3 readouts', out)

    def test_readout_diff(self):
        code, out, _ = run(*self.args('readout-diff', str(self.zip), '--before', '5', '--after', '6'))
        self.assertEqual(code, 0)
        self.assertIn('## Gone after (cleared or no longer reported): 1', out)
        self.assertIn('| ECM | P0171 | Fuel trim lean | raw-a | - | 2 |', out)
        self.assertIn('## Still present: 1', out)
        self.assertIn('## New after: 0', out)

    def test_readout_diff_unknown_id(self):
        code, _, err = run(*self.args('readout-diff', str(self.zip), '--before', '5', '--after', '99'))
        self.assertEqual(code, 2)
        self.assertIn('not in this archive', err)

    def test_docs_search_with_profile_filter(self):
        code, out, _ = run(*self.args('docs-search', str(self.zip), 'lambda', '--year-id', '2007'))
        self.assertEqual(code, 0)
        self.assertIn('VCC-111111-1', out)
        self.assertNotIn('VCC-222222-2', out)
        self.assertNotIn('Wiper', out)

    def test_report_summary_hashes_vin(self):
        sys.path.insert(0, str(ev.ROOT / 'workbench'))
        from xc90.session import Session, Simulator
        session = Session(Simulator(), 'SIMULATOR')
        session.open(); session.discover(); session.read_vin(); session.scan_codes(); session.close()
        report = session.report()
        report['vins'] = {'7E8': SYNTHETIC_VIN}
        path = self.dir / 'report.json'
        path.write_text(json.dumps(report), encoding='utf-8')
        self.allow.write_text('research.zip\nreport.json\n', encoding='utf-8')
        code, out, _ = run(*self.args('report-summary', str(path)))
        self.assertEqual(code, 0, out)
        self.assertNotIn(SYNTHETIC_VIN, out)
        self.assertIn(ev.vin_tag(SYNTHETIC_VIN), out)
        self.assertIn('## Generic OBD codes', out)
        self.assertNotIn('trace_count', out)
        self.assertIn('source **simulation**', out)

    def test_scan_sensitive_masks(self):
        path = self.dir / 'log.txt'
        path.write_text('ok line\nVIN=%s\nserial no: ABC123\nmail me@example.com\nPASSTHRUOPEN000000\n' % SYNTHETIC_VIN, encoding='utf-8')
        code, out, _ = run('scan-sensitive', str(path))
        self.assertEqual(code, 1)
        self.assertNotIn(SYNTHETIC_VIN, out)
        self.assertNotIn('ABC123', out)
        self.assertNotIn('me@', out)
        self.assertIn('YV1**************', out)

    def test_output_never_overwrites_and_stays_in_summaries(self):
        code, _, err = run(*self.args('--out', str(self.dir / 'x.md'), 'research-summary', str(self.zip)))
        self.assertEqual(code, 2)
        self.assertIn('private', err)
        original = ev.SUMMARY_DIR
        ev.SUMMARY_DIR = self.dir / 'summaries'
        try:
            target = ev.SUMMARY_DIR / 'a.md'
            self.assertEqual(run(*self.args('--out', str(target), 'research-summary', str(self.zip)))[0], 0)
            code, _, err = run(*self.args('--out', str(target), 'research-summary', str(self.zip)))
            self.assertEqual(code, 2)
        finally:
            ev.SUMMARY_DIR = original

    def test_inputs_unchanged(self):
        before = hashlib.sha256(self.zip.read_bytes()).hexdigest()
        for command in (('research-summary',), ('fault-history',), ('docs-search',)):
            extra = ('lambda',) if command[0] == 'docs-search' else ()
            run(*self.args(command[0], str(self.zip), *extra))
        self.assertEqual(before, hashlib.sha256(self.zip.read_bytes()).hexdigest())


if __name__ == '__main__':
    unittest.main()
