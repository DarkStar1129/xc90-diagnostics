import copy
import unittest
from xc90.fault_review import render, latest_faults


def report(ops=()):
    return {'application': 'XC90 Workbench', 'source': 'hardware', 'volvo_diagnostics': list(ops)}


def operation(response='59 02 FE C1 20 87 6C', status='decoded', mask='0c'):
    return {'target': '10', 'module': 'ECM', 'operation': 'ECM fault codes' if mask == '0c' else 'ECM broader faults',
            'status': 'read complete', 'time_utc': 'incorrect laptop clock', 'source': 'hardware',
            'responses': [{'request': '19 02 ' + mask, 'response': response, 'status': status}]}


class FaultReviewTests(unittest.TestCase):
    def test_raw_redecoded_not_cached_labels(self):
        op = operation(); op['responses'][0]['codes'] = [{'code': 'FAKE'}]
        text = render(report([op]))
        self.assertIn('ECM-U012087', text); self.assertNotIn('FAKE', text)
        self.assertIn('status 6C', text)

    def test_masks_kept_separate(self):
        rows = latest_faults(report([operation(), operation('59 02 FE', mask='2e')]))
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[(16,12)]['decoded']['codes'])
        self.assertFalse(rows[(16,46)]['decoded']['codes'])

    def test_failed_latest_supersedes_success(self):
        r = report([operation(), operation('', 'timeout')])
        self.assertIsNone(latest_faults(r)[(16,12)]['decoded'])
        self.assertNotIn('ECM-U012087', render(r))

    def test_missing_response_supersedes_success(self):
        op = operation(); op['responses'] = []
        self.assertIsNone(latest_faults(report([operation(),op]))[(16,12)]['decoded'])

    def test_wrong_and_negative_responses_unknown(self):
        for reply in ['59 02', '59 02 FE C1', '7F 19 22', '62 F1 10', 'not hex']:
            self.assertIsNone(latest_faults(report([operation(reply)]))[(16,12)]['decoded'])

    def test_failed_operation_does_not_claim_success(self):
        op = operation(); op['status'] = 'read failed'
        self.assertIsNone(latest_faults(report([op]))[(16,12)]['decoded'])

    def test_missing_modules_and_separate_obd_scope(self):
        r = report(); r['codes'] = {'18DAF110/stored': {'status':'response received','codes':[]}}
        text = render(r)
        self.assertIn('Not captured', text); self.assertIn('Codes: none returned',text)
        self.assertIn('separate scope',text); self.assertIn('not implemented',text)

    def test_no_mutation_and_simulated_source(self):
        r = report([operation()]); r['source'] = 'simulator'; before = copy.deepcopy(r)
        self.assertIn('Report source: simulator', render(r)); self.assertEqual(r,before)

    def test_all_new_modules_empty_scopes(self):
        for target,module,reply in [('01','BCM','59 02 2A'),('1A','DEM','59 02 FF'),('32','Target 32','59 02 FF')]:
            op = operation(reply); op.update(target=target,operation=module+' fault codes')
            op['responses'][0]['request']='19 02 20'
            self.assertIn('No codes returned for requested mask 20.',render(report([op])))

    def test_invalid_import_shape(self):
        with self.assertRaises(ValueError):render({'application':'other'})

if __name__ == '__main__':unittest.main()
