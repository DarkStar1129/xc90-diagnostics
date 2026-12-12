"""Existing reading and module result formatting, with no I/O."""
from .view_models import ReadingRow, EcuRow, FaultResult
from .polling import interval
from .volvo_uds import MODULES

class DiagnosticsController:
    @staticmethod
    def reading(item,now):
        value=item['value'];ident=item['address']+'/'+item['pid']
        return ReadingRow(ident,int(item['pid'],16),now,(item['address'],item['pid'],item['name'],
            'No response' if value is None else '%.2f'%value,item['unit'],item['time_utc'][11:23],
            '—' if value is None else '0.0 s','No response' if value is None else 'Sampled'))
    @staticmethod
    def age(when,pid,now):
        age=now-when
        return '%.1f s'%age,'Stale' if age>max(2.0,interval(pid)*3) else 'Recent'
    @staticmethod
    def empty_inventory():
        return tuple(EcuRow('%02X'%t,('SAS (32)' if t==0x32 else m,'%02X'%t,'Not checked','',''),False) for t,m in MODULES.items())
    @staticmethod
    def module(item):
        fields=item.get('fields',{})
        return EcuRow(item['target'],(item.get('display_module',item['module']),item['target'],item['status']+('; VIDA variant warning' if item.get('variant_evidence')=='historical VIDA lookup warning' else ''),fields.get('F110',''),fields.get('F191','')),item['status']=='Identified (4/4)')
    @staticmethod
    def faults(result):
        return tuple(FaultResult((row['address'],row['kind'],code,row['status'])) for row in result['codes'].values() for code in (row['codes'] or ['None reported' if row['status']=='response received' else 'Unknown']))
