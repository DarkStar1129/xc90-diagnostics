import copy, json, tempfile, unittest
from pathlib import Path
from manufacturer_service import analyze_bytes
from trace_index import index_bytes,allowed_request
from driver_preflight import evaluate
from readout_diff import compare_data
from research_center import build_args

# Synthetic messages reproduce framing only; no raw vehicle capture fixtures.
def call(t,write,raw,proto='CAN_PS',channel=2,flags=None,sent=True):
    data=bytes.fromhex(raw);n=len(data);num={'CAN_PS':32772,'ISO15765':6}[proto]
    if write:
        return ('>> %.3fs PTWriteMsgs(%d, 0, 1, 1000)\n   Msg[0] %d:%s. %d bytes. TxF=%08X\n   \\__  %s\n%s\n'%(t,channel,num,proto,n,0x100 if flags is None else flags,data.hex(' '),'   Sent 1/1' if sent else '   Sent 0/1')).encode()
    return ('<< %.3fs PTReadMsgs(%d, 0, 1, 60)\n   Msg[0] %.3fs. %d:%s. Actual data %d of %d bytes. RxS=%08X\n   \\__  %s\n'%(t,channel,t,num,proto,n,n,0x100 if flags is None else flags,data.hex(' '))).encode()

def trace():
    return (call(1,True,'18DA10F114FFFFFF','ISO15765')+call(1.1,False,'18DAF1107F1478','ISO15765')+call(1.2,False,'18DAF11054','ISO15765')+
            call(2,True,'000FFFFECB2EAF1100000000')+call(2.1,False,'00800101CC2E7EAF23000000')+call(2.2,False,'00800101CB2EEF1100000000')+
            call(3,True,'000FFFFECB51B20100000000')+call(3.1,False,'00800009CB51F20100000000'))

class Manufacturer058(unittest.TestCase):
    def test_passive_recognition_and_privacy(self):
        r=analyze_bytes(trace());self.assertEqual(r['counts'],{'acknowledged':3});self.assertEqual([x['pending_count'] for x in r['events']],[1,1,0]);self.assertEqual(r['events'][-1]['operation'],'DIM SRI reset')
        s=json.dumps(r).upper();self.assertNotIn('14FFFFFF',s);self.assertNotIn('B201',s);self.assertNotIn('PAYLOAD":',s);self.assertFalse(index_bytes(trace())['exchanges'])
    def test_wrong_channel_address_flags_and_unconfirmed_write(self):
        tx=call(1,True,'000FFFFECB51B20100000000');reply='00800009CB51F20100000000'
        for rx in (call(1.1,False,reply,channel=3),call(1.1,False,reply,flags=0x109),call(1.1,False,'00800003CB51F20100000000'),call(1.1,False,'00800009CB40F20100000000')):
            self.assertEqual(analyze_bytes(tx+rx)['counts'],{'unverified':1})
        self.assertEqual(analyze_bytes(call(1,True,'000FFFFECB51B20100000000',sent=False)+call(2,False,reply))['counts'],{'unverified':1})
    def test_no_pair_across_buffer_clear_and_no_pending_success(self):
        tx=call(1,True,'18DA10F114FFFFFF','ISO15765');pending=call(2,False,'18DAF1107F1478','ISO15765');ack=call(3,False,'18DAF11054','ISO15765')
        for bound in (b'** 2.100s PTIoctl(2, 8:CLEAR_RX_BUFFER, 0, 0)\n',b'-- 2.100s PTDisconnect(2)\n',b'++ 0.100s PTOpen(0, 0)\n'):
            self.assertEqual(analyze_bytes(tx+pending+bound+ack)['counts'],{'unverified':1})
        self.assertEqual(analyze_bytes(tx+pending)['counts'],{'unverified':1})
        self.assertEqual(analyze_bytes(tx+call(2,False,'18DAF1107F1431','ISO15765'))['counts'],{'negative':1})
    def test_preflight_size_and_stale(self):
        self.assertEqual(evaluate({},32*1024**2,100)['state'],'missing')
        p=Path('MonProJLR_synthetic.txt');r=evaluate({p:(25*1024**2,10*10**9,1)},32*1024**2,100);self.assertEqual(r['state'],'stale');self.assertIn('tail-only',r['warning']);self.assertEqual(r['active_bytes'],25*1024**2)
        self.assertEqual(evaluate({p:(100,99*10**9,1)},32*1024**2,100)['warning'],'')
    def test_readout_diff_and_unknown_coverage(self):
        data={'status':[{'dataset':k,'status':'ok'} for k in ('readouts','faults')], 'readouts':[{'readout_id':str(i),'workshop_id':'1','ecu_type':'0','captured_at':'2026-01-0%dT12:00:00'%i} for i in (1,2)],'faults':[{'readout_id':str(i),'ecu':m,'hex_value':c,'status':'test','mileage_km':'1'} for i,m,c in [(1,'ECM','U012087'),(1,'CCM','00A1'),(2,'CCM','00A1'),(2,'AUD','0002')]]}
        r=compare_data(data,data,'1','2');self.assertEqual(len(r['rows']),3);self.assertIn('not listed after (coverage unknown)',r['counts']);self.assertIn('still listed (may have returned)',r['counts'])
        with self.assertRaises(ValueError):compare_data(data,data,'2','1')
        bad=copy.deepcopy(data);bad['readouts'][1]['workshop_id']='2'
        with self.assertRaises(ValueError):compare_data(data,bad,'1','2')
        bad=copy.deepcopy(data);bad['status'][1]['status']='error'
        with self.assertRaises(ValueError):compare_data(data,bad,'1','2')
    def test_gui_args(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'input.zip';p.touch();out=Path(d)/'out.json'
            self.assertEqual(build_args('Manufacturer service evidence',{'source':str(p),'output':str(out)})[3],str(p.resolve(strict=True)));self.assertIn('--before-id',build_args('VIDA readout comparison',{'source':str(p),'output':str(out),'before_id':'1','after_id':'2'}))
    def test_matching_pre_post_fault_reads(self):
        raw=(call(1,True,'18DA10F119020C','ISO15765')+call(1.1,False,'18DAF1107F1978','ISO15765')+call(1.2,False,'18DAF1105902FE0123456C','ISO15765')+call(2,True,'18DA10F114FFFFFF','ISO15765')+call(2.1,False,'18DAF11054','ISO15765')+call(3,True,'18DA10F119020C','ISO15765')+call(3.1,False,'18DAF1107F1978','ISO15765')+call(3.2,False,'18DAF1105902FE','ISO15765'))
        d=analyze_bytes(raw)['fault_comparisons'][0];self.assertEqual(d['before_codes'],['P012345']);self.assertEqual(d['after_codes'],[]);self.assertEqual(d['not_observed_after'],['P012345'])
        self.assertIsNone(analyze_bytes(raw[:-100])['fault_comparisons'][0]['after_codes'])
