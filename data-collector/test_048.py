import tempfile,unittest,json,zipfile,csv,hashlib,io
from pathlib import Path
from research_coverage import analyze, observed_coverage

def sqlzip(path,rows=1):
    data={'variants.csv':'variant_id,diagnum,ecu_name\n1,TEST  AA,Engine\n','configs.csv':'variant_id,comm_address\n1,10\n','parameters.csv':'variant_id,identifier,parenttype\n1,0xD904,REID\n' if rows else 'variant_id,identifier,parenttype\n','carcom_schema.csv':'TABLE_NAME,COLUMN_NAME,DATA_TYPE\nT121_Config,commAddress,varchar\n'}
    data['status.csv']='dataset,status,rows,error\n'+''.join('%s,ok,%s,\n'%(n[:-4],len(v.splitlines())-1) for n,v in data.items())
    with zipfile.ZipFile(path,'w') as z:
        for k,v in data.items():z.writestr(k,v)
        z.writestr('manifest.json',json.dumps({'format':'xc90-vida-research-1','variant_ids':'1','files':{k:hashlib.sha256(v.encode()).hexdigest() for k,v in data.items()}}))
class Coverage048(unittest.TestCase):
    def test_duplicate_and_query_comparison(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'private_name.zip';q=Path(d)/'q.zip';r=Path(d)/'duplicate.zip';sqlzip(p);sqlzip(q,0);r.write_bytes(p.read_bytes());out=analyze([p,q,r],aggregate=True)
            self.assertEqual(out['archives'][2]['duplicate_of'],1);self.assertEqual(out['archives'][1]['variants_missing_parameters'],1);self.assertEqual(out['sql_comparisons'][0]['changed_dataset_count'],1);self.assertNotIn('private_name',json.dumps(out));self.assertNotIn('TEST  AA',json.dumps(out))
    def test_observation_requires_single_identity_and_typed_address(self):
        d={'variants':[{'diagnum':'TEST AA','variant_id':'1'}],'configs':[{'variant_id':'1','comm_address':'10'}],'parameters':[{'variant_id':'1','identifier':'0xD904','parenttype':'REID'}],'carcom_schema':[{'TABLE_NAME':'T121_Config','COLUMN_NAME':'commAddress','DATA_TYPE':'varchar'}]};e={'parameters':[{'module':'TCM','ecu':'10','request':'22D904'},{'module':'TCM','ecu':'10','request':'22D905'}],'identities':{'10':['TEST AA']}}
        self.assertEqual(observed_coverage(d,[e])[0]['modules']['TCM']['metadata_matched'],1);self.assertEqual(observed_coverage(d,[e])[0]['missing_definitions'][0]['identifier'],'D905');e['identities']['10'].append('other');self.assertEqual(observed_coverage(d,[e])[0]['modules']['TCM']['identity_or_address_unresolved'],2);e['identities']['10']=['TEST AA'];d['carcom_schema']=[];self.assertEqual(observed_coverage(d,[e])[0]['modules']['TCM']['identity_or_address_unresolved'],2)
    def test_invalid_file_and_service_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bad.zip';p.write_bytes(b'bad');q=Path(d)/'service.zip';b=b'<doc>private</doc>'
            with zipfile.ZipFile(q,'w') as z:z.writestr('document-00.bin',b);z.writestr('manifest.json',json.dumps({'format':'xc90-service-documents-1','items':[{'kind':'document','reference':'VCC-1-1','status':'ok','member':'document-00.bin','size':len(b),'sha256':hashlib.sha256(b).hexdigest()}]}))
            out=analyze([p,q],aggregate=True);self.assertFalse(out['archives'][0]['verified']);self.assertEqual(out['archives'][1]['successful_items'],1);self.assertNotIn('VCC-1-1',json.dumps(out))
