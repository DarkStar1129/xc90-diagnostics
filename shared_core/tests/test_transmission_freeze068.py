import copy
import tempfile
import unittest
from pathlib import Path
try:
    from xc90 import catalog_intelligence as c
except ImportError:
    import catalog_intelligence as c
from test_catalog_intelligence067 import catalog, identity, capture, report, history, make_archive


def definitions():
    data=catalog()
    for did,(block,parent,bits,kind,scale,unit,name,lo,hi) in c.EXTRA_TCM.items():
        data['parameters'].append(dict(variant_id='1323',block_id=block,identifier='0x'+did,parenttype='REID',bit_offset='0',bits=bits,datatype=kind,scaling=scale,unit=unit,name=name,minrange=str(lo),maxrange=str(hi)))
        data['parameter_layout'].append(dict(variant_id='1323',block_id=block,parent_block_id=parent,identifier='0x'+did,sort_order='1',excluded='0',composite='0',freeze_frame_flag='0'))
    data['enum_values']=[dict(variant_id='1323',block_id='2490190',identifier='0xDA10',compare_value=f'0x{i:02X}',operator='1',label=f'Gear {i}') for i in range(1,7)]
    return data


def snapshot(seq=2, did='D905', payload='0064'):
    op=capture(seq,'62'+did+payload);op['operation']='TCM parameter snapshot (raw)';op['responses'][0]['request']='22'+did
    return op


def dashboard(data, *ops, associated=True):
    r=report(*ops)
    return c.transmission_dashboard(data,r,associated,c.transmission(data,r,associated))


def frames():
    f=dict(fault_id='1',readout_id='1',ecu='UEM',hex_value='0004',description='Synthetic',status='Permanent fault')
    idx=dict(frame_id='10',fault_id='1',readout_id='1',parameter_id='20',block_id='30')
    plain=dict(fault_id='1',readout_id='1',name='Voltage',value='11.8 V')
    return {'faults':[f], 'fault_details':[dict(fault_id='1',readout_id='1',symptom_id='7',is_active='1')],
            'freeze_frame_index':[idx],'freeze_frames':[plain],'linked_frames':[dict(idx,name='Voltage',value='11.8 V')]}


def review_frames(data,h=history()):
    return c.freeze_frame_review({'vida_reported_faults':[dict(code='UEM-0004',symptom_ids=[7])]},data,h)


class TransmissionFreezeTests(unittest.TestCase):
    def test_catalog_definitions_and_archive(self):
        data=definitions()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'catalog.zip';make_archive(p,data);data=c.load_catalog(p)
        self.assertTrue(all(c.extra_definition_ok(data,did) for did in c.EXTRA_TCM))
    def test_definition_conflicts_and_layout(self):
        data=definitions(); row=next(r for r in data['parameters'] if r['identifier']=='0xD905');data['alternate_parameters']=[dict(row,scaling='x*2')]
        self.assertFalse(c.extra_definition_ok(data,'D905'));self.assertTrue(c.extra_definition_ok(data,'D906'))
        data=definitions();next(r for r in data['parameter_layout'] if r['identifier']=='0xD906')['composite']='1'
        self.assertFalse(c.extra_definition_ok(data,'D906'))
    def test_gear_enum_gate(self):
        data=definitions();data['enum_values'].pop();self.assertFalse(c.extra_definition_ok(data,'DA10'))
        self.assertTrue(c.extra_definition_ok(data,'DA00'))
    def test_decode_candidates(self):
        for did,payload,expected in [('D905','0064',100),('D906','04E2',1250),('DA00','0BB8',3.0),('DA40','04E2',1.25),('DA10','A3',3)]:
            self.assertEqual(c.decode_extra(did,bytes.fromhex('62'+did+payload))['value'],expected)
    def test_bad_shape_range_enum_and_excluded_did(self):
        for did,raw in [('D905','62D9052711'),('D905','62D9060064'),('D905','62D90500'),('DA10','62DA1000'),('DA10','62DA1007'),('DA07','62DA070000')]:
            with self.assertRaises(ValueError):c.decode_extra(did,bytes.fromhex(raw))
    def test_identity_gate_and_order(self):
        d=definitions();self.assertEqual(dashboard(d,identity(),snapshot())['latest_attempts']['D905']['value'],100)
        self.assertIsNone(dashboard(d,snapshot(),identity(3))['latest_attempts']['D905']['value'])
        self.assertEqual(dashboard(d,identity(),snapshot(),associated=False)['samples'],[])
    def test_latest_failure_not_last_good(self):
        d=definitions();bad=snapshot(3,payload='00');r=dashboard(d,identity(),snapshot(),bad)
        self.assertEqual(r['samples'][0]['value'],100);self.assertIsNone(r['latest_attempts']['D905']['value'])
        self.assertIn('not observed',r['latest_attempts']['D906']['state'])
    def test_responder_duplicate_and_new_identity(self):
        d=definitions();bad=snapshot();bad['responses'][0]['response_id']='18DAF119'
        self.assertIsNone(dashboard(d,identity(),bad)['latest_attempts']['D905']['value'])
        bad=snapshot();bad['responses']*=2;self.assertIsNone(dashboard(d,identity(),bad)['latest_attempts']['D905']['value'])
        bad_id=identity(2);bad_id['status']='failed';self.assertIsNone(dashboard(d,identity(),bad_id,snapshot(3))['latest_attempts']['D905']['value'])
    def test_d904_and_missing_values(self):
        r=dashboard(definitions(),identity(),capture());self.assertEqual(r['latest_attempts']['D904']['value'],49)
        self.assertIsNone(r['latest_attempts']['DA10']['value']);self.assertIn('DA07',r['withheld'])
    def test_three_way_frame_join(self):
        r=review_frames(frames());self.assertEqual(r['records'][0]['frames'][0]['value'],'11.8 V');self.assertIn('symptom corroborate',r['records'][0]['state']);self.assertEqual(sum(r['orphan_rows'].values()),0)
    def test_explicit_history_and_missing_dataset(self):
        d=frames();self.assertEqual(review_frames(d,None)['records'],[]);del d['linked_frames'];self.assertIn('missing',review_frames(d)['state'])
    def test_value_and_index_mismatch(self):
        d=frames();d['linked_frames'][0]['value']='999';self.assertEqual(review_frames(d)['records'][0]['frames'],[])
        d=frames();d['freeze_frame_index'][0]['block_id']='999';self.assertEqual(review_frames(d)['records'][0]['frames'],[])
    def test_duplicate_frame_or_fault(self):
        d=frames();d['linked_frames']*=2;self.assertIn('withheld',review_frames(d)['records'][0]['state'])
        d=frames();d['faults']*=2;self.assertIn('duplicate',review_frames(d)['records'][0]['state'])
    def test_cross_readout_and_orphan(self):
        d=frames();d['linked_frames'].append(dict(d['linked_frames'][0],readout_id='2'));self.assertEqual(len(review_frames(d)['records'][0]['frames']),1)
        d['linked_frames'].append(dict(d['linked_frames'][0],frame_id='99',fault_id='9'));self.assertEqual(review_frames(d)['orphan_rows']['linked_frames'],1)
    def test_historical_only_symptom(self):
        d=frames();d['fault_details'][0]['symptom_id']='99';self.assertIn('not corroborated',review_frames(d)['records'][0]['state'])
    def test_dashboard_text_distinguishes_missing_from_zero(self):
        r=dashboard(definitions(),identity(),snapshot(payload='0000'))
        text=c.render_dashboard(r);self.assertIn('0 rpm',text);self.assertIn('not observed',text);self.assertIn('offline',text.lower())

if __name__=='__main__':unittest.main()
