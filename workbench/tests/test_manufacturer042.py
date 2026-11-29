import copy,tempfile,unittest
from pathlib import Path
from xc90.manufacturer import samples,layout_review,record_comparison,comparisons,service_coverage,document_details

class Manufacturer042(unittest.TestCase):
    def setUp(self):
        self.p=dict(variant_id='1',block_id='2',identifier='0x1234',parenttype='REID',bit_offset='0',bits='16',datatype='Unsigned',scaling='x*0.1',unit='V',name='Voltage',minrange='0',maxrange='20')
        self.d=dict(variants=[dict(variant_id='1',diagnum='AB')],configs=[dict(variant_id='1',config_id='1',comm_address='10')],ecu_info=[dict(ecu='ECM',workshop_id='379',diagnum='AB',variant_id='AB',ecu_address='16')],parameters=[self.p],parameter_layout=[dict(variant_id='1',block_id='2',identifier='0x1234',excluded='False',composite='False')])
        self.s=dict(identities={'10':['AB']},parameters=[dict(module='ECM',ecu='10',request='221234',most_common='621234007B')])
    def test_sample_exact_identity(self):
        r=samples(self.d,self.s,'379','archive','snapshot');self.assertEqual(len(r),1);self.assertAlmostEqual(r[0]['value'],12.3);self.assertEqual(r[0]['identity'],'same-snapshot');self.assertEqual(samples(self.d,self.s,'380','a','s'),[])
        for ids in ({},{'10':['CD']}):self.assertEqual(samples(self.d,dict(self.s,identities=ids),'379','a','s'),[])
    def test_conflicts_and_overlaps_held(self):
        self.d['parameters'].append(dict(self.p,scaling='x*1'));self.assertTrue(all('conflicting' in r['review'] for r in layout_review(self.d)));self.assertTrue(all('value' not in r for r in samples(self.d,self.s,'379','a','s')))
        self.d['parameters']=[self.p,dict(self.p,block_id='3',bit_offset='8')];self.assertTrue(all('overlapping' in r['review'] for r in layout_review(self.d)))
    def test_comparison_isolation(self):
        row=samples(self.d,self.s,'379','a','s')[0]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'test.sqlite3';x=record_comparison(p,row,'12.2','V','0.2','VIDA sample time and conditions');self.assertTrue(x['within_tolerance']);self.assertEqual(len(comparisons(p,row['key'])),1);self.assertEqual(comparisons(p,'other'),[])
            for unit,value,tol in [('A','12','1'),('V','nan','1'),('V','12','-1')]:
                with self.assertRaises(ValueError):record_comparison(p,row,value,unit,tol,'note')
    def test_service_coverage(self):
        d={'document_catalog':[{'document_id':'1'},{'document_id':'2'}],'document_count':[{'document_count':'3'}],'document_applicability':[{'document_id':'1','profile_id':'x'}],'document_applicability_count':[{'row_count':'4'}],'profile_descriptions':[{'profile_id':'x','engine_desc':'example'}]}
        r=service_coverage(d);self.assertEqual(r['missing_applicability'],1);self.assertEqual(r['expected_documents'],3);self.assertEqual(r['described_profiles'],1);self.assertEqual(len(document_details(d,'1')[0]['descriptions']),1)
