import ctypes as C
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from test_tcm_check import TcmDLL
from test_volvo_uds import reply
from test_workbench import Clock, set_u32
from xc90 import volvo_uds as uds
from xc90.j2534 import J2534, Message, DriverError
from xc90.tcm_parameters import RAW_DIDS, RAW_OPERATIONS, summarize, render_rows, load_parameter_summary
from xc90.session import Session, Simulator
from xc90.vida_log import inspect_text
from xc90.review import render_review
from tk_test_support import application


OP = 'TCM parameter snapshot (raw)'
OIL = 'TCM oil candidate (raw)'
H = 'Starting new logsession: 2026-10-16 21:10:43\nVIDA release: VIDA2014D\n'
def logline(message, thread='001'):
    return '21:14:34,677 [DiagConnection][%s][VehCom] %s\n' % (thread, message)
PAIR = logline("VehComm request: Ecu '18', Message '22D904'") + logline("VehComm response: '62D9040029'")


class RawTests(unittest.TestCase):
    def session(self):
        s = Session(Simulator()); s.open(); self.addCleanup(s.close)
        return s

    def test_exact_ten_reads_only_for_tcm_and_no_arbitrary_dids(self):
        requests = uds.requests_for(0x18, OP)
        self.assertEqual(len(requests), 10)
        for target in uds.MODULES:
            for req in requests:
                if target == 0x18: uds.validate_request(target, req)
                else:
                    with self.assertRaises(ValueError): uds.validate_request(target, req)
        for req in ('22D905','22DF12','22D10E','22DA04','2ED9040029','2701','3101','1003'):
            with self.assertRaises(ValueError): uds.validate_request(0x18, bytes.fromhex(req))
        self.assertEqual(uds.requests_for(0x18, OIL), [bytes.fromhex('22D904')])

    def test_recorded_oil_candidate_keeps_bytes_without_units_or_value(self):
        row = uds.decode_response(0x18, bytes.fromhex('22D904'), bytes.fromhex('62D9040029'))
        self.assertEqual(row['raw_data_hex'], '00 29')
        self.assertEqual(row['byte_count'], 2)
        self.assertNotIn('value', row); self.assertNotIn('unit', row)

    def test_negative_wrong_did_short_long_and_signed_bytes(self):
        for response in ('7F2231','7F2278','62D9000029','62D90429','62D904002900','62D904'):
            with self.assertRaises(ValueError): uds.decode_response(0x18,bytes.fromhex('22D904'),bytes.fromhex(response))
        row=uds.decode_response(0x18,bytes.fromhex('22D904'),bytes.fromhex('62D904FFFF'))
        self.assertEqual(row['raw_data_hex'],'FF FF')
        self.assertNotIn('value',row)  # no guessed negative-temperature conversion

    def test_snapshot_has_ten_reads_note_and_distinct_raw_status(self):
        s=self.session(); original=s.transport.uds_request
        s.transport.uds_request=Mock(wraps=original)
        row=s.read_volvo_uds(0x18,OP,capture_note='Cool engine, VIDA value written by user')
        self.assertEqual(s.transport.uds_request.call_count,10)
        self.assertEqual(row['status'],'read complete')
        self.assertTrue(all(r['status']=='raw reply captured' for r in row['responses']))
        self.assertIn('User note',uds.format_result(row))
        self.assertIn('unverified units/scaling',render_review(s.report()))
        self.assertEqual(s.report()['samples'],[])
        self.assertEqual(json.loads(json.dumps(s.report()))['volvo_diagnostics'][-1]['capture_note'],row['capture_note'])

    def test_empty_negative_or_malformed_result_is_unknown(self):
        for response in (None,bytes.fromhex('7F2231'),bytes.fromhex('62D90429')):
            s=self.session(); s.transport.uds_request=lambda *a,**k: {} if response is None else {0x18DAF118:response}
            row=s.read_volvo_uds(0x18,OIL)
            self.assertIn('incomplete',row['status']);self.assertNotIn('raw_data_hex',row['responses'][0])

    def test_stop_mid_capture_retains_partial_and_no_later_reads(self):
        s=self.session(); stop=threading.Event(); original=s.transport.uds_request
        def read(*a,**k):
            result=original(*a,**k);stop.set();return result
        s.transport.uds_request=Mock(side_effect=read)
        row=s.read_volvo_uds(0x18,OP,stop)
        self.assertIn('stopped',row['status']); self.assertEqual(s.transport.uds_request.call_count,1)

    def test_invalid_note_does_not_transmit(self):
        s=self.session();s.transport.uds_request=Mock()
        for note in (None,1,'a'*241):
            with self.assertRaises(ValueError):s.read_volvo_uds(0x18,OP,capture_note=note)
        s.transport.uds_request.assert_not_called()

    def test_inspector_does_not_count_raw_as_verified_engineering_decode(self):
        r=inspect_text(H+PAIR)['sessions'][0]['records'][0]
        self.assertIn('raw_parameter',r);self.assertNotIn('decoded',r)


class RawDLL(TcmDLL):
    def WriteMsgs(self,channel,pointer,count,timeout):
        m=C.cast(pointer,C.POINTER(Message)).contents;data=bytes(m.Data[:m.DataSize]);req=data[4:]
        if data[:4]!=bytes.fromhex('18DA18F1') or req!=bytes.fromhex('22D904'):
            return super().WriteMsgs(channel,pointer,count,timeout)
        self.sent.append(data)
        self.queued=[reply(0x18DAF118,bytes.fromhex('62D9040029'))]
        set_u32(count,1);return 0


class RawTransportTests(unittest.TestCase):
    def test_raw_request_removes_filter_and_preserves_obd(self):
        fake=RawDLL();d=J2534('fake.dll',dll=fake,clock=Clock());d.open();self.addCleanup(d.close)
        r=d.uds_request(0x18,bytes.fromhex('22D904'))
        self.assertEqual(r[0x18DAF118],bytes.fromhex('62D9040029'))
        self.assertEqual(fake.sent[-1],bytes.fromhex('18DA18F122D904'))
        self.assertEqual(d.filters,[1]);self.assertEqual(fake.stopped_filters,[2])
        self.assertIn(0x18DAF110,d.request(bytes.fromhex('010C')))


class SummaryTests(unittest.TestCase):
    def test_counts_separate_negative_missing_invalid_and_latest_failure(self):
        rows=[dict(target='18',request='22D904',response=r) for r in
              ('62D9040029','62D904002A','62D9040029','7F2231','62D90429',None)]
        row=summarize(rows)[0]
        self.assertEqual((row['attempts'],row['valid_shape'],row['negative'],row['missing'],row['malformed']),(6,3,1,1,1))
        self.assertEqual((row['distinct'],row['first'],row['last']),(2,'00 29','00 29'))
        self.assertFalse(row['last_attempt_valid'])
        self.assertIn('Latest attempt is not valid','\n'.join(render_rows(rows)))

    def test_other_target_unlisted_request_and_bad_request_type_ignored(self):
        self.assertEqual(summarize([dict(target=t,request=q,response='62D9040029') for t,q in
                         [('10','22D904'),('18','22F191'),('18',3)]]),[])

    def test_pending_is_not_final_success(self):
        r=summarize([dict(target='18',request='22D904',response='7F2278')])[0]
        self.assertEqual((r['missing'],r['negative'],r['valid_shape']),(1,0,0))

    def test_session_boundaries_do_not_cross_pair_or_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'vida.log'
            p.write_text(H+PAIR+H+logline("VehComm response: '62D9040030'"))
            text=load_parameter_summary([p])
            self.assertEqual(text.count('DID D904: 1 attempts'),1)
            self.assertIn('SESSION 2',text)
            self.assertIn('No fixed TCM parameter requests',text)

    def test_simulation_json_note_and_empty_legacy_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=Session(Simulator());s.open();s.read_volvo_uds(0x18,OIL,capture_note='User-entered 41 C');s.close()
            p=Path(tmp)/'capture.json';p.write_text(json.dumps(s.report()))
            text=load_parameter_summary([p])
            self.assertIn('SIMULATED DATA',text);self.assertIn('55 55',text);self.assertIn('User-entered 41 C',text)
            p.write_text(json.dumps(dict(application='XC90 Workbench')))
            self.assertIn('No TCM raw captures',load_parameter_summary([p]))

    def test_path_count_bounded(self):
        for paths in ([],['x']*9):
            with self.assertRaises(ValueError):load_parameter_summary(paths)

    def test_ui_summary_protects_input_files_when_saving(self):
        Application = application()
        app=Application.__new__(Application);app.busy=False;app.show_review=Mock()
        with patch('xc90.ui.filedialog.askopenfilenames',return_value=('a.log','b.json')),patch('xc90.ui.load_parameter_summary',return_value='summary'):
            app.tcm_parameters_open()
        self.assertEqual(app.show_review.call_args[0][2],('a.log','b.json'))


if __name__=='__main__':unittest.main()
