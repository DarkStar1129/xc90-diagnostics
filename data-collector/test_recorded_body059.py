import unittest
try:from xc90 import recorded_body as r
except ImportError:import recorded_body as r

def exchange(ecu,req,response,t='12:00:01,000',thread='01'):
    prefix=t+' [DiagConnection  ]['+thread+"][VehCom]  VehComm "
    return prefix+"request: Ecu '%s', Message '%s'\n"%(ecu,req)+prefix+"response: '%s'\n"%response

def log(*lines):return ('Starting new logsession: 2026-01-01 12:00:00\n'+''.join(lines)).encode()
def ident(ecu):return exchange(ecu,'B9F0','F9F0'+'00'*8+r.IDENT[ecu].hex())
class RecordedBody(unittest.TestCase):
    def test_dim_exact_and_unknown_sri(self):
        x=r.decode(log(ident('51'),exchange('51','A50C01','E50C'+(160934).to_bytes(3,'big').hex()),exchange('51','A50101','E50164')))
        s,v=r.latest_mileage(x);self.assertEqual(v['miles'],100000);self.assertEqual(x['sessions'][0]['dim']['A50101']['value'],50);self.assertNotIn('BLOFF',str(x['sessions']))
    def test_identity_and_length(self):
        for lines in [(exchange('51','A50C01','E50C000001'),),(ident('51'),exchange('51','A50C01','E50C00000100')),(ident('51'),exchange('51','B9F0','F9F0'+'00'*15),exchange('51','A50C01','E50C000001'))]:
            x=r.decode(log(*lines));self.assertFalse(x['sessions'][0]['dim'])
    def test_alarm_clock_and_unknown_enum(self):
        times=[864000*9,864000*3,864000*5];payload=b''.join(v.to_bytes(4,'big')+bytes([cause]) for v,cause in zip(times,[32,160,254]));clock=exchange('46','A6D0D101','E6D0D1'+(864000*10).to_bytes(4,'big').hex());event=exchange('46','A66C0A01','E66C0A'+payload.hex());a=r.decode(log(ident('46'),clock,event))['sessions'][0]['alarm_history'][0];self.assertEqual(a['global_module_days'],10);self.assertEqual([x['relative_days'] for x in a['slots']],[1,7,5]);self.assertEqual(a['slots'][2]['cause'],'Unknown cause')
        self.assertFalse(r.decode(log(ident('46'),event))['sessions'][0]['alarm_history'])
    def test_session_isolation(self):
        data=log(ident('51'))+log(exchange('51','A50101','E50164'));self.assertFalse(r.decode(data)['sessions'][-1]['dim'])
