import csv
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
try:
    from xc90 import catalog_intelligence as c
except ImportError:
    import catalog_intelligence as c


def catalog():
    row=dict(variant_id='1323',block_id='2490077',identifier='0xD904',parenttype='REID',bit_offset='0',bits='16',datatype='Signed',scaling='x*1',unit='°C',name='Oil temperature',minrange='-100',maxrange='200')
    return {'variants':[dict(variant_id='1323',diagnum=c.TCM_PART,ecu_name='Transmission control module, TF-80SC (GGD)')],
            'parameters':[row], 'alternate_parameters':[],
            'parameter_layout':[dict(variant_id='1323',block_id='2490077',parent_block_id='2490076',identifier='0xD904',sort_order='1',excluded='0',composite='0',freeze_frame_flag='0')],
            'configs':[dict(variant_id='1323',config_id='971',comm_address='18',can_address='18DA18F1',address_size='29')],
            'config_details':[dict(variant_id='1323',config_id='971',bus_rate='500000')]}


def identity(seq=1):
    return dict(target='18',operation='Identification',source='hardware',status='read complete',operation_sequence=seq,responses=[dict(request='22'+did,status='decoded',response_id='18DAF118',response=(bytes.fromhex('62'+did)+p.encode().ljust(24,b'\0')).hex()) for did,p in [('F110',c.TCM_PART),('F188',c.TCM_SOFTWARE)]])


def capture(seq=2,response='62D9040031'):
    return dict(target='18',operation='TCM oil candidate (raw)',source='hardware',status='read complete',operation_sequence=seq,responses=[dict(request='22D904',status='raw reply captured',response_id='18DAF118',response=response)])


def report(*ops):
    return dict(application='XC90 Workbench',source='hardware',volvo_diagnostics=list(ops))


def variant(p='12345678 A',state='unresolved: VIDA database miss',module='CEM',target='50'):
    return dict(diagnum=p,state=state,module=module,target=target,identity_request='22F110',variant_ids=[],catalog_candidates=[])


def history():
    return {'readout_id':'1','workshop_id':'9','captured_at':'2026-01-01T00:00:00'}


def make_archive(p,data,mutate=None):
    def csv_bytes(key,rows):
        f=io.StringIO(newline=''); w=csv.DictWriter(f,fieldnames=c.SCHEMA[key]);w.writeheader();w.writerows(rows);return f.getvalue().encode('utf-8')
    raw={k+'.csv':csv_bytes(k,v) for k,v in data.items()}
    raw['status.csv']=csv_bytes('status',[dict(dataset=k,status='ok',rows=str(len(v))) for k,v in data.items()])
    m={'format':'xc90-vida-research-1','files':{k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}}
    if mutate: mutate(raw,m)
    with zipfile.ZipFile(p,'w') as z:
        for k,v in raw.items():z.writestr(k,v)
        z.writestr('manifest.json',json.dumps(m))


class CatalogIntelligenceTests(unittest.TestCase):
    def test_valid_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';make_archive(p,catalog());self.assertTrue(c.d904_definition_ok(c.load_catalog(p)))
    def test_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';make_archive(p,catalog(),lambda raw,m:raw.update({'variants.csv':b'bad'}))
            with self.assertRaises(ValueError):c.load_catalog(p)
    def test_row_count_mismatch(self):
        def mutate(raw,m):
            raw['status.csv']=raw['status.csv'].replace(b'variants,ok,1',b'variants,ok,2');m['files']['status.csv']=hashlib.sha256(raw['status.csv']).hexdigest()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';make_archive(p,catalog(),mutate)
            with self.assertRaises(ValueError):c.load_catalog(p)
    def test_missing_layout_or_alternate_export(self):
        for key in ('parameter_layout','alternate_parameters','config_details'):
            data=catalog();del data[key];self.assertFalse(c.d904_definition_ok(data))
    def test_conflicting_scale_and_excluded_layout(self):
        data=catalog();data['alternate_parameters']=[dict(data['parameters'][0],scaling='x*2')];self.assertFalse(c.d904_definition_ok(data));self.assertIn('conflicting',c.parameter_candidates(data)['D904']['state'])
        data=catalog();data['parameter_layout'][0]['excluded']='1';self.assertFalse(c.d904_definition_ok(data))
    def test_wrong_config_or_revision(self):
        data=catalog();data['configs'][0]['comm_address']='19';self.assertFalse(c.d904_definition_ok(data))
        data=catalog();data['variants'][0]['diagnum']='30774456 AA';self.assertFalse(c.d904_definition_ok(data))
    def test_signed_candidate_and_range(self):
        self.assertEqual(c.decode_d904(bytes.fromhex('62D9040031'))['celsius'],49)
        self.assertEqual(c.decode_d904(bytes.fromhex('62D904FFF6'))['celsius'],-10)
        self.assertIn('not physically corroborated',c.decode_d904(bytes.fromhex('62D904FFF6'))['state'])
        for v in ('62D90400C9','62D904FF9B','62D9050031','62D90431','7F2231'):
            with self.assertRaises(ValueError):c.decode_d904(bytes.fromhex(v))
    def test_preceding_identity_and_association(self):
        self.assertEqual(c.transmission(catalog(),report(identity(),capture()),True)['samples'][0]['celsius'],49)
        self.assertEqual(c.transmission(catalog(),report(identity(3),capture()),True)['samples'][0]['celsius'],None)
        self.assertEqual(c.transmission(catalog(),report(identity(),capture()),False)['samples'],[])
    def test_invalid_new_identity_and_wrong_responder(self):
        bad=identity(2);bad['responses'][1]['response_id']='18DAF119'
        self.assertIsNone(c.transmission(catalog(),report(identity(),bad,capture(3)),True)['samples'][0]['celsius'])
        op=capture();op['responses'][0]['response_id']='18DAF110';self.assertIsNone(c.transmission(catalog(),report(identity(),op),True)['samples'][0]['celsius'])
    def test_failed_or_duplicate_replies(self):
        op=capture();op['status']='failed';self.assertIsNone(c.transmission(catalog(),report(identity(),op),True)['samples'][0]['celsius'])
        op=capture();op['responses']*=2;self.assertIsNone(c.transmission(catalog(),report(identity(),op),True)['samples'][0]['celsius'])
    def test_duplicate_sequence_and_simulation(self):
        self.assertEqual(c.transmission(catalog(),report(identity(),capture(1)),True)['samples'],[])
        r=report(identity(),capture());r['source']='simulation';self.assertEqual(c.transmission(catalog(),r,True)['samples'],[])
    def test_near_match_does_not_resolve(self):
        data={'variants':[dict(variant_id='1',diagnum='12345678 AA',ecu_name='Central electronic module')]}
        row=c.variant_review({'variant_candidates':[variant()]},data)[0];self.assertEqual(row['classification'],'near-match');self.assertFalse(row['live_authorized']);self.assertEqual(row['exact_catalog_candidates'],[])
    def test_fallback_scoped_and_conflict_preserved(self):
        h=history();data={'variants':[dict(variant_id='2',diagnum='12345679 A',ecu_name='Central electronic module')], 'ecu_info':[dict(workshop_id='9',ecu='CEM',diagnum='12345678 A',variant_id='12345679 A',ecu_address='80',ecu_status='0')]}
        row=c.variant_review({'variant_candidates':[variant()]},data,h)[0];self.assertEqual(row['classification'],'recorded fallback');self.assertEqual(row['recorded_fallbacks'][0]['variant_id'],2)
        self.assertEqual(c.variant_review({'variant_candidates':[variant()]},data,dict(h,workshop_id='8'))[0]['classification'],'unresolved')
        self.assertEqual(c.variant_review({'variant_candidates':[variant(state='conflict; review required')]},data,h)[0]['classification'],'conflict')
    def test_history_selection_requires_unique_id(self):
        data={'readouts':[history()]};self.assertIsNone(c.select_history(data,None));self.assertEqual(c.select_history(data,1)['workshop_id'],'9')
        data['readouts']*=2
        with self.assertRaises(ValueError):c.select_history(data,1)
    def test_history_symptom_and_counter_scope(self):
        f=dict(fault_id='1',readout_id='1',ecu='UEM',hex_value='0004',description='Synthetic siren fault',status='Permanent fault')
        data={'faults':[f], 'fault_details':[dict(fault_id='1',readout_id='1',symptom_id='10',is_active='1')], 'fault_counters':[dict(fault_id='1',readout_id='1',counter_name='FC5',value='16777215'),dict(fault_id='1',readout_id='2',counter_name='FC5',value='2')]}
        summary={'vida_reported_faults':[dict(code='UEM-0004',symptom_ids=[10])]}
        row=c.history_faults(summary,data,history())['records'][0];self.assertIn('corroborate',row['state']);self.assertEqual(row['counters'],[dict(name='FC5',raw_value='16777215')])
        self.assertEqual(c.history_faults(summary,data,None)['records'],[])
        data['faults']*=2;self.assertIn('duplicate',c.history_faults(summary,data,history())['records'][0]['state'])

if __name__=='__main__':unittest.main()
