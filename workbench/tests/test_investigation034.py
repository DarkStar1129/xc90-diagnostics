import unittest,tempfile,copy
from pathlib import Path
from xc90.investigation import records,history,report,note,save_html,frame_warning,load_imports
from xc90.vida_db import REQUIRED

def fixture():
    f=dict(fault_id='1',readout_id='2',ecu='UEM',hex_value='0004',status='',description='<script>',permanent_status='-1',mileage_km='0')
    return {'faults':[f,dict(f,fault_id='3',readout_id='4')], 'readouts':[dict(readout_id='2',workshop_id='5',captured_at='2026-11-28'),dict(readout_id='4',workshop_id='5',captured_at='2026-11-29')], 'freeze_frames':[dict(fault_id='1',readout_id='2',name='Distance',value='11955675 km'),dict(fault_id='1',readout_id='4',name='wrong',value='wrong')]}

class InvestigationTests(unittest.TestCase):
    def test_join_and_history(self):
        d=fixture();r=records(d);self.assertEqual(len(r[0]['frames']),1);self.assertEqual(len(r[1]['frames']),0);self.assertEqual(len(history(r,r[0])),2);self.assertIn('Not reported',report('a',{},r,r[0]));self.assertIn('Implausibly',frame_warning(r[0]['frames'][0]));d['readouts'][1]['workshop_id']='6';r=records(d);self.assertEqual(len(history(r,r[0])),1)
    def test_linked_conflict(self):
        d=fixture();d['linked_frames']=[dict(d['freeze_frames'][0],frame_id='10',parameter_id='11',block_id='12')];r=records(d);self.assertEqual(r[0]['frames'][0]['frame_id'],'10');d['linked_frames'][0]['value']='different';r=records(d);self.assertTrue(r[0]['frame_conflict']);self.assertFalse(r[0]['frames'])
    def test_duplicate(self):
        d=fixture();d['faults'].append(d['faults'][0]);r=records(d);self.assertTrue(r[0]['ambiguous']);self.assertFalse(r[0]['frames']);self.assertFalse(history(r,r[0]))
    def test_notes_and_html(self):
        r=records(fixture());
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);db=p/'r.sqlite3';note(db,'a',r[0],'test');self.assertEqual(note(db,'a',r[0]),'test');self.assertEqual(note(db,'b',r[0]),'');self.assertEqual(note(db,'a',r[1]),'');save_html(p/'report.html',report('a',{},r,r[0],'<script>'));t=(p/'report.html').read_text();self.assertNotIn('<script>',t);self.assertIn('&lt;script&gt;',t)
    def test_new_dataset_schema(self):
        self.assertEqual(REQUIRED['linked_frames'],('frame_id','fault_id','readout_id','parameter_id','block_id','name','value'));self.assertIn('fault_flags',REQUIRED);self.assertIn('parameter_layout',REQUIRED)
