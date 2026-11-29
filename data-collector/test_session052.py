import unittest,tempfile,json,zipfile
from pathlib import Path
from unified_session import create,inspect
class Session052(unittest.TestCase):
    def test_roundtrip_and_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);c=p/'capture.zip';r=p/'rec.json';out=p/'bundle.zip';bad=p/'bad.zip'
            a='2026-01-01T00:00:00+00:00';b='2026-01-01T00:01:00+00:00'
            with zipfile.ZipFile(c,'w') as z:
                for n,v in [('session.json',{'started':a,'test_context':{'application':'Workbench'}}),('summary.json',{'ended':b}),('checkpoints/0001.json',{'files':[]})]:z.writestr(n,json.dumps(v))
            r.write_text(json.dumps({'application':'XC90 Workbench','source':'hardware','started_utc':a,'exported_utc':b}))
            result=create(c,[r],out);self.assertEqual(inspect(out),result);self.assertTrue(result['recordings'][0]['time_contained'])
            with zipfile.ZipFile(out) as z,zipfile.ZipFile(bad,'w') as dest:
                for n in z.namelist():dest.writestr(n,z.read(n)+(b' ' if n=='recording-01.json' else b''))
            with self.assertRaises(ValueError):inspect(bad)
            with self.assertRaises(FileExistsError):create(c,[r],out)
