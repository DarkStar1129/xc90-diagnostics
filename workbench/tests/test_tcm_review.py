import copy
import csv
import io
import tempfile
import unittest
from pathlib import Path
from test_tcm_temperature import report, capture
from xc90.tcm_review import render, summarize_run, csv_text, export_csv, engine_after, operation_rows


def timed():
    r=report();run=r['tcm_recordings'][0]
    run.update(source='hardware',status='duration reached',requested_duration_s=60,actual_duration_s=60.013,
               started_utc='2026-10-18T14:57:00+00:00',finished_utc='2026-10-18T14:58:00.013+00:00')
    return r,run


class RunReviewTests(unittest.TestCase):
    def test_auto_finish_and_manual_stop_are_distinct(self):
        r,run=timed();self.assertIn('duration consistent',summarize_run(r,run)['timer'])
        run['status']='stopped by user';self.assertIn('not tested',summarize_run(r,run)['timer'])
        run['status']='error';self.assertIn('not established',summarize_run(r,run)['timer'])

    def test_inconsistent_duration_and_source_not_accepted(self):
        for value in (None,True,float('nan'),-1,59.9):
            r,run=timed();run['actual_duration_s']=value
            self.assertIn('inconsistent',summarize_run(r,run)['timer'])
        r,run=timed();run['source']='simulation'
        self.assertIn('inconsistent',summarize_run(r,run)['timer'])

    def test_counts_recomputed_and_unattempted_preserved(self):
        r,run=timed();run['valid_raw_count']=999
        op=run['captures'][0];op['operation']='TCM parameter snapshot (raw)'
        s=summarize_run(r,run)
        self.assertEqual((s['expected'],s['valid'],s['unknown']),(10,1,9))
        self.assertEqual(len(operation_rows(op,r)),10)

    def test_negative_or_bad_reply_not_success(self):
        for response in ('7F2231','62D904','nonsense'):
            r,run=timed();run['captures'][0]['responses'][0]['response']=response
            self.assertEqual(summarize_run(r,run)['valid'],0)

    def test_engine_after_requires_both_signals_from_same_responder(self):
        r,run=timed();self.assertIn('Not demonstrated',engine_after(r,run))
        base=dict(source='hardware',time_utc='2026-10-18T14:58:01+00:00',address='18DAF110',value=0)
        r['samples']=[dict(base,pid='0C')];self.assertIn('Partial',engine_after(r,run))
        r['samples'].append(dict(base,pid='42',address='different'))
        self.assertIn('Partial',engine_after(r,run))
        r['samples'][-1]['address']='18DAF110'
        self.assertIn('replies recorded afterward',engine_after(r,run))
        r['samples'][-1]['value']=None;self.assertIn('Partial',engine_after(r,run))

    def test_pre_run_samples_and_next_run_boundary(self):
        r,run=timed();r['samples']=[dict(source='hardware',time_utc='2026-10-18T14:59:00+00:00',
                address='18DAF110',pid=p,value=0) for p in ('0C','42')]
        self.assertIn('Not demonstrated',engine_after(r,run,dict(started_utc='2026-10-18T14:58:30+00:00')))
        for s in r['samples']:s['time_utc']='2026-10-18T14:56:00+00:00'
        self.assertIn('Not demonstrated',engine_after(r,run))

    def test_clock_changes_make_order_unknown(self):
        r,run=timed();run['actual_duration_s']=30
        self.assertIn('Unknown',engine_after(r,run))
        r,run=timed();r['trace']=[dict(time_utc='2026-10-18T14:58:01+00:00'),dict(time_utc='2026-10-18T14:57:01+00:00')]
        self.assertIn('backward',engine_after(r,run))

    def test_csv_deduplication_units_and_source_preserved(self):
        r=report();before=copy.deepcopy(r)
        text=csv_text(r);rows=list(csv.DictReader(io.StringIO(text.lstrip('\ufeff'))))
        self.assertEqual(len(rows),1)
        self.assertEqual((rows[0]['temperature_c'],rows[0]['temperature_f'],rows[0]['raw_data_hex']),('63','145.4','00 3F'))
        self.assertEqual(rows[0]['source'],'hardware');self.assertEqual(r,before)

    def test_csv_unknown_temperature_blank_but_raw_retained(self):
        r=report();r['module_scans']=[]
        row=list(csv.DictReader(io.StringIO(csv_text(r).lstrip('\ufeff'))))[0]
        self.assertEqual(row['temperature_c'],'');self.assertEqual(row['raw_data_hex'],'00 3F')

    def test_spreadsheet_formula_notes_escaped(self):
        for note in ('=1+1',' +1','-1','@sum(A1)','\tfoo','\rfoo'):
            r=report();r['volvo_diagnostics'][0]['capture_note']=note
            row=list(csv.DictReader(io.StringIO(csv_text(r).lstrip('\ufeff'))))[0]
            self.assertTrue(row['capture_note'].startswith("'"))

    def test_source_file_and_alias_are_protected(self):
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/'source.json';src.write_text('original')
            with self.assertRaises(ValueError):export_csv(report(),src,(src,))
            alias=Path(td)/'alias.csv'
            try:
                alias.symlink_to(src)
            except (OSError, NotImplementedError):
                pass  # Windows may require an elevation just to create symlinks.
            else:
                with self.assertRaises(ValueError):export_csv(report(),alias,(src,))
            self.assertEqual(src.read_text(),'original')
            out=Path(td)/'out.csv';export_csv(report(),out,(src,))
            self.assertTrue(out.read_bytes().startswith(b'\xef\xbb\xbf'))

    def test_simulated_label_empty_history_and_retention(self):
        r,run=timed();r['source']='simulation'
        self.assertIn('SIMULATED / FICTIONAL',render(r))
        r['tcm_recordings']=[];self.assertIn('No timed TCM recordings',render(r))
        r['dropped_older_tcm_recordings']=2;self.assertIn('Older runs dropped: 2',render(r))

    def test_actual_cadence_and_failed_temperature(self):
        r,run=timed();run['captures']=[capture(elapsed=t,sequence=i+1) for i,t in enumerate((0,2.1,4.3))]
        run['captures'][1]['responses'][0]['status']='no response; unknown'
        s=summarize_run(r,run)
        self.assertAlmostEqual(s['mean_interval'],2.15)
        self.assertEqual((s['temperature_count'],s['valid'],s['unknown']),(2,2,1))


if __name__ == '__main__': unittest.main()
