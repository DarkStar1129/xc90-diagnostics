import json,unittest,copy
from pathlib import Path
from trace_index import index_bytes,allowed_request,valid_reply
from body_variants import candidates

SAMPLE=b'''++ 0.000s PTOpen(0, 1)\n** 0.001s PTIoctl(1, 3:READ_VBATT, 0, 1)\n   Battery Voltage 11.900000 V\n>> 0.002s PTWriteMsgs(2, 0, 0, 1000)\n   Msg[0] 6:ISO15765. 6 bytes. TxF=00000140\n   \\__  18 db 33 f1 01 0c\n   Sent 1/1\n<< 0.003s PTReadMsgs(2, 0, 16, 100)\n   Msg[0] 0.003s. 6:ISO15765. Actual data 8 of 8 bytes. RxS=00000100\n   \\__  18 da f1 10 41 0c\n        0a 64\n   0.100s Returning 9:ERR_TIMEOUT 'Only read 1 of 16 messages'\n>> 0.110s PTWriteMsgs(2, 0, 0, 1000)\n   Msg[0] 6:ISO15765. 6 bytes. TxF=00000140\n   \\__  18 db 33 f1 09 02\n   Sent 1/1\n<< 0.111s PTReadMsgs(2, 0, 16, 100)\n   Msg[0] 0.111s. 6:ISO15765. Actual data 9 of 9 bytes. RxS=00000100\n   \\__  18 da f1 10 49 02 01 41 42\n-- 0.120s PTClose(1)\n'''

class Collector044Tests(unittest.TestCase):
    def test_partial_and_privacy(self):
        d=index_bytes(SAMPLE);self.assertEqual(d['counts']['scoped_exchanges'],1);self.assertEqual(d['counts']['partial_timeout_batches'],1);self.assertEqual(d['exchanges'][0]['reads'][0]['replies'][0]['payload'],'410C0A64');self.assertNotIn('4902014142',json.dumps(d));self.assertEqual(d['voltage_samples'][0]['volts'],11.9)
    def test_wrong_id_and_bad_length(self):
        self.assertFalse(valid_reply(0x18DB33F1,b'\x01\x0c',0x18DAF118,b'\x41\x0c\x00\x00'));self.assertFalse(valid_reply(0x18DB33F1,b'\x01\x0c',0x18DAF110,b'\x41\x0c\x00'));self.assertFalse(allowed_request(0x18DA50F1,b'\x22\xf1\x90'))
    def test_no_cross_channel_pairing(self):
        d=index_bytes(SAMPLE.replace(b'PTReadMsgs(2',b'PTReadMsgs(7'));self.assertEqual(d['counts']['scoped_with_reply'],0)
    def test_candidate_conflict(self):
        d={'variants':[{'variant_id':'3404','diagnum':'31346663 AA','ecu_name':'Climate control unit'}],'body_configs':[{'variant_id':'3404','comm_address':'29'}],'ecu_info':[{'variant_id':'999','diagnum':'31346663 AA','ecu':'CCM','workshop_id':'3'}]};rows,problems=candidates(d);self.assertEqual(rows[0]['state'],'Catalog only');self.assertTrue(problems);rows,problems=candidates(d,[('31346663 AA','3404')]);self.assertEqual(rows[0]['state'],'Exact evidence candidate');self.assertEqual(rows[0]['addresses'],'29')
    def test_new_queries_in_both_backends(self):
        p=Path(__file__).parent;templates=json.loads((p/'sql_templates.json').read_text());ps=(p/'vida_export.ps1').read_text()
        for n in ('body_configs','freeze_frame_index'):
            q=next(x for x in templates if x['name']==n);self.assertTrue(q['sql'].startswith('SELECT '));self.assertIn(q['sql'],ps)
