import json, unittest
from pathlib import Path
from vida_research import DATASETS,selection_ids
from document_extract import PROFILE
class Schema053(unittest.TestCase):
    def test_fixed_queries(self):
        p=Path(__file__).parent;qs={q['name']:q for q in json.loads((p/'sql_templates.json').read_text())};ps=(p/'vida_export.ps1').read_text()
        for name in ('status_identifiers','fault_counters','vehicle_models','model_years','document_catalog','document_profiles','document_count','block_type_coverage','alternate_layouts','profile_join_check','basedata_profile_schema','document_applicability'):
            q=qs[name];self.assertIn(q['sql'],ps);self.assertIn(name,DATASETS);self.assertTrue(q['sql'].startswith('SELECT '))
        self.assertIn('s.fkDtc JOIN',qs['status_identifiers']['sql']);self.assertIn('c.fkDtc JOIN',qs['fault_counters']['sql']);self.assertIn('statusidentifiername',qs['status_identifiers']['sql']);self.assertIn('f.fkDtcId',qs['freeze_frames']['sql'])
        self.assertIn('basedata.dbo.VehicleProfile',PROFILE);self.assertIn('dp.profileId',PROFILE);self.assertNotIn('dp.fkVehicleModel',PROFILE)
        self.assertEqual(qs['vehicle_models']['db'],'basedata');self.assertIn('Description AS name',qs['model_years']['sql']);self.assertIn('TOP 20000',qs['alternate_layouts']['sql']);self.assertNotIn('REOFF',qs['parameters']['sql']);self.assertNotIn('CompareValue',qs['alternate_layouts']['sql'])
    def test_new_preset(self):
        b=Path(__file__).with_name('START_EXPANDED_RESEARCH.bat').read_text();self.assertIn('1267,1722',b);self.assertEqual(len(selection_ids('2015,1323,416,1604,573,1267,1722',True).split(',')),24)
