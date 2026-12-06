import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from test_ecm_acceptance061 import fixture, encode, VIN, UTC, sample, EXTERNAL
import service_recovery as r
from research_center import build_args


class RecoveryReview(unittest.TestCase):
    def test_completed_and_all_interrupted_prefixes(self):
        rows=fixture()
        self.assertEqual(r.classify(encode(rows))['state'],'verified')
        for n in range(1,5):
            self.assertEqual(r.classify(encode(rows[:n]))['state'],'unresolved')

    def test_ack_without_post_read_remains_unresolved(self):
        rows=fixture();rows[-1]['data'].update(after=None,verification='failed or interrupted',status='acknowledged; post-read failed')
        self.assertEqual(r.classify(encode(rows))['state'],'unresolved')

    def test_not_sent(self):
        rows=fixture()[:2];rows.append(dict(format=r.ecm_acceptance.FORMAT,event='finished',utc=UTC,data=dict(ack=False,adapter_accepted=False,after=None,status='not sent')))
        self.assertEqual(r.classify(encode(rows))['state'],'not sent')

    def test_generic_audit(self):
        before=sample();before['diag']=before['identity']['22f110'];before['speed_kmh']=0
        before['raw']={k:v for k,v in before['raw'].items() if k not in ('22f188','19020c','19022e')}
        before['stored']=['P0300'];before['raw']['03']='43010300';before['monitor']['reported_dtc_count']=1;before['monitor']['mil_on']=True;before['raw']['0101']='410181076500'
        after=copy.deepcopy(before);after['stored']=[];after['raw']['03']='4300';after['monitor']['reported_dtc_count']=0;after['monitor']['mil_on']=False;after['raw']['0101']='410100076500'
        data=[('prepared',dict(before=before,external=dict(sha256=hashlib.sha256(EXTERNAL).hexdigest(),size=len(EXTERNAL)),conditions_user_confirmed=True)),('armed',before),('response',dict(replies={'18DAF110':'44'},positive_ecm_reply=True)),('finished',dict(ack={'18DAF110':'44'},after=after,status='ECM acknowledged; stored/pending now empty'))]
        rows=[dict(format=r.service_validation.FORMAT,event=e,utc=UTC,data=d) for e,d in data]
        self.assertEqual(r.classify(encode(rows))['state'],'verified');self.assertEqual(r.classify(encode(rows[:3]))['state'],'unresolved')

    def test_invalid_duplicate_and_sanitization(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'private-name.jsonl';p.write_bytes(encode(fixture()));q=Path(d)/'broken.jsonl';q.write_text('{')
            report=r.review([p,p,q]);self.assertEqual(report['unresolved_count'],2)
            text=json.dumps(report);self.assertNotIn(VIN,text);self.assertNotIn('private-name',text);self.assertNotIn('vehicle_hash',text);self.assertFalse(report['live_authorized'])

    def test_resolution_proposal_no_unlock(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl';p.write_bytes(encode(fixture()[:3]));q=Path(d)/'post.txt';q.write_bytes(b'Separate synthetic VIDA readout')
            report=r.review([p],q);self.assertEqual(report['unresolved_count'],1);self.assertEqual(report['resolution_proposal']['post_read_sha256'],hashlib.sha256(q.read_bytes()).hexdigest());self.assertFalse(report['resolution_proposal']['resolution_approved']);self.assertFalse(report['resolution_proposal']['unlock_available'])
            self.assertRaises(ValueError,r.review,[p],p)
            self.assertRaises(ValueError,r.review,[p,p],q)

    def test_gui_arguments_and_exclusive_cli_output(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.jsonl';p.write_bytes(encode(fixture()[:3]));q=Path(d)/'out.json';post=Path(d)/'post.txt';post.write_text('Synthetic independent evidence')
            argv=build_args('Service recovery review',{'archives':str(p),'post_read':str(post),'output':str(q)})
            self.assertIn('--post-read',argv);result=subprocess.run(argv,capture_output=True,text=True);self.assertEqual(result.returncode,0,result.stderr);old=q.read_bytes()
            result=subprocess.run(argv,capture_output=True,text=True);self.assertNotEqual(result.returncode,0);self.assertEqual(q.read_bytes(),old)
