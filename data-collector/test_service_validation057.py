import json,tempfile,unittest
from pathlib import Path
from research_center import build_args
from service_validation import sri_report,review_audit
class ServiceValidation057(unittest.TestCase):
    def test_dim_selection_and_unknown(self):
        r=sri_report({'alternate_parameters':[{'variant_id':'1267','parenttype':'BLOFF','name':'Time at service =','unit':'Months'},{'variant_id':'1267','parenttype':'COMP','name':'Service'},{'variant_id':'194','parenttype':'REOFF','name':'Service'}]});self.assertEqual(len(r['fields']),1);self.assertIsNone(r['fields'][0]['observed_after']);self.assertNotIn('identifier',r['fields'][0])
    def test_invalid_audit_and_gui(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'audit.jsonl';p.write_text(json.dumps({'format':'xc90-active-service-1','event':'finished','data':{}}))
            with self.assertRaises(ValueError):review_audit(p)
            q=Path(d)/'out.json';v={'source':str(p),'output':str(q)}
            self.assertIn('--audit',build_args('Review active service audit',v));self.assertIn('--sri',build_args('DIM service reminder research',v))
    def test_bundle_bad_manifest(self):
        import zipfile
        from service_bundle import check_bundle
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('manifest.json','[]');z.writestr('operation.jsonl','{}');z.writestr('before.bin','test')
            with self.assertRaises(ValueError):check_bundle(p)
