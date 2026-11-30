import unittest,tempfile,json
from pathlib import Path
from service_evidence import procedure_candidates,compare_recordings,write_report
from research_center import build_args
class ServiceResearch056(unittest.TestCase):
    def test_procedure_candidates(self):
        data={'document_catalog':[{'document_id':'1','vcc_number':'VCC-123-1','title':'Resetting the service reminder indicator (SRI)'},{'document_id':'2','vcc_number':'VCC-456-1','title':'Erasing diagnostic trouble codes'}],'document_applicability':[{'document_id':'1','profile_id':'abc'}],'profile_descriptions':[{'profile_id':'abc','full_title':'XC90, 2007'}]}
        r=procedure_candidates(data,'Service reminder reset');self.assertEqual(len(r),1);self.assertEqual(r[0]['profiles'][0]['description'],'XC90, 2007')
        self.assertEqual(procedure_candidates(data,'Engine DTC clear')[0]['reference'],'VCC-456-1')
    def test_gui_and_new_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.zip';p.touch();q=Path(d)/'report.json';v={'source':str(p),'after':str(p),'output':str(q)}
            self.assertIn('--plan',build_args('Service operation plan',v));self.assertIn('--after',build_args('Compare service evidence',v))
            write_report(q,{'ok':True})
            with self.assertRaises(FileExistsError):write_report(q,{})
    def test_refuse_simulation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'s.json';p.write_text(json.dumps({'application':'XC90 Workbench','source':'simulation'}))
            with self.assertRaises(ValueError):compare_recordings(p,p)
