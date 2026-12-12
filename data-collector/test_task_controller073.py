import unittest
from unittest.mock import patch
from datetime import datetime
from research_center import TASKS, build_args, validate_sql_launch
from task_controller import TaskSelection, plan_launch, outcome, save_extension
import task_groups as groups

class TaskControllerTests(unittest.TestCase):
    def test_all_tasks_selection_and_legacy(self):
        for t in TASKS:
            s=TaskSelection().choose_task(t);self.assertIn(t,s.task_names)
            self.assertEqual(s.choose_group(groups.LEGACY).task,t)
        self.assertEqual(TaskSelection().choose_group(groups.LEGACY).task_names,tuple(TASKS))
    @patch("research_center.datetime.datetime")
    def test_default_launch_equivalence(self, clock):
        clock.now.return_value=datetime(2026,12,11,20,0,0)
        for t in TASKS:
            with self.subTest(task=t):
                values={k:v[2] for k,v in TASKS[t][1].items()}
                try:
                    if t=='VIDA SQL research':validate_sql_launch(values)
                    cmd=build_args(t,values)
                except (ValueError,OSError) as exc:
                    with self.assertRaises(type(exc)):plan_launch(t,values,'nt')
                else:
                    plan=plan_launch(t,values,'nt');self.assertEqual(list(plan.command),cmd)
                    self.assertEqual('powershell_bypass' in plan.confirmations,'--allow-bundled-script' in cmd)
    def test_outcomes_and_extension(self):
        self.assertEqual(outcome('done',2).severity,'warning');self.assertEqual(outcome('done',0).severity,'success');self.assertEqual(outcome('error','failure').severity,'error')
        self.assertEqual(save_extension('VIDA SQL research'),'.zip')


# Permanent adaptation of Claude's 146-case synthetic matrix (PR #18,
# evidence_061_073/matrix.py). Frozen 0.7.2 launch policy; no tool execution.
class LaunchMatrixTests(unittest.TestCase):
    def test_unchanged_command_builder(self):
        import ast,hashlib
        from pathlib import Path
        s=Path(__file__).with_name('research_center.py').read_text(encoding='utf-8');t=ast.parse(s)
        expected=COMMAND_SOURCE_HASHES
        for name,digest in expected.items():
            node=next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name==name or isinstance(n,ast.Assign) and any(isinstance(a,ast.Name) and a.id==name for a in n.targets))
            self.assertEqual(hashlib.sha256(ast.get_source_segment(s,node).encode()).hexdigest(),digest,name)

    @patch('research_center.datetime.datetime')
    def test_146_case_legacy_equivalence(self,clock):
        import tempfile
        from pathlib import Path
        clock.now.return_value=datetime(2026,12,11,20,0,0)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp);a=f/'evidence one.zip';b=f/'evidence two.json';d=f/'a folder';a.touch();b.touch();d.mkdir()
            file1,file2,folder,newout=str(a),str(b),str(d),str(f/'new dir with space'/'out put.json')
            text_valid={'term':'blower','profile':'','ids':'2015,1323','workshop':'12345','before_id':'1','after_id':'2','vcc':'VCC-123456','graphic':'','interval':'30','minutes':'10','session':'1','readout':'1','sql_readout':''}
            def valid(task):
                v={}
                for k,(_,kind,default) in TASKS[task][1].items():
                    if kind=='file':v[k]=file1 if k=='source' else file2
                    elif kind=='dir':v[k]=folder
                    elif kind=='multi':v[k]=file1+'|'+file2
                    elif kind=='save':v[k]=newout
                    elif kind=='bool':v[k]=default
                    else:v[k]=text_valid.get(k,default)
                return v
            cases=[]
            sql_tasks=('VIDA SQL research','Service documents','Service title search','Extract referenced illustrations')
            windows_tasks=('Live capture',)+sql_tasks+('Environment health',)
            for t in TASKS:
                fields=TASKS[t][1];cases.extend([(t,'defaults','nt',{k:s[2] for k,s in fields.items()}),(t,'valid spaces','nt',valid(t))])
                files=[k for k,s in fields.items() if s[1] in ('file','multi')]
                if files:
                    v=valid(t);v[files[0]]=str(f/'missing file.zip');cases.append((t,'nonexistent path','nt',v))
                if 'output' in fields:
                    v=valid(t);v['output']=file2;cases.append((t,'existing output','nt',v))
                if t in windows_tasks:cases.append((t,'posix refusal','posix',valid(t)))
            for name,override in [('powershell no consent',dict(backend='powershell',bypass=False)),('powershell consent',dict(backend='powershell',bypass=True)),('sqlcmd with bypass ticked',dict(backend='sqlcmd',bypass=True)),('remote server',dict(server='10.0.0.5')),('bad ids',dict(ids='abc'))]:
                v=valid('VIDA SQL research');v.update(override);cases.append(('VIDA SQL research',name,'nt',v))
            for t,name,override in [('Live capture','interval low',dict(interval='5')),('Live capture','minutes high',dict(minutes='999')),('Live capture','non-numeric',dict(interval='x')),
                ('Service documents','bad vcc',dict(vcc='ABC')),('Service documents','13 refs',dict(vcc=','.join('VCC-%d'%i for i in range(13)))),('Service documents','bad profile',dict(profile='xyz')),('Service documents','good profile',dict(profile='0123456789abcdef')),
                ('VIDA readout comparison','non-numeric id',dict(before_id='a')),('Guided measurement worksheet','bad workshop',dict(workshop='')),('Guided measurement worksheet','bad module',dict(module='XXX')),
                ('Service operation plan','bad operation',dict(operation='Immobilizer')),('Volvo fault coverage','session 0',dict(session='0')),('SQL-backed diagnostic intelligence','bad sql readout',dict(sql_readout='-1')),('SQL-backed diagnostic intelligence','sql readout',dict(sql_readout='42')),
                ('Service title search','empty term',dict(term='')),('Environment health','default output name',dict(output='')),('Sharing summary','default output name',dict(output='')),('Coverage review','17 archives',dict(archives='|'.join([file1]*17))),('Build unified session','5 recordings',dict(recordings='|'.join([file2]*5)))]:
                v=valid(t);v.update(override);cases.append((t,name,'nt',v))
            def oracle(t,values,osn):
                if t=='VIDA SQL research':validate_sql_launch(values)
                cmd=build_args(t,values)
                if t in windows_tasks and osn!='nt':raise ValueError('This operation requires the Windows diagnostic machine')
                conf=[]
                if t in sql_tasks:conf.append('sql_private')
                if '--allow-bundled-script' in cmd:conf.append('powershell_bypass')
                parent=str(Path(cmd[cmd.index('--output')+1]).parent) if 'output' in TASKS[t][1] and '--output' in cmd else None
                return tuple(cmd),tuple(conf),t in windows_tasks,parent
            def new(t,values,osn):
                p=plan_launch(t,values,osn);return p.command,p.confirmations,p.windows_only,p.output_parent
            def outcome(fn,*args):
                try:return ('built',fn(*args))
                except (ValueError,OSError) as e:return ('refused',type(e).__name__,str(e))
            self.assertEqual(len(cases),146)
            built=refused=0
            for t,name,osn,v in cases:
                with self.subTest(task=t,case=name):
                    old=outcome(oracle,t,v,osn);actual=outcome(new,t,v,osn)
                    self.assertEqual(actual,old)
                    if old[0]=='built':built+=1
                    else:refused+=1
            # Host paths/default locations may affect validity, but no case may differ.
            self.assertGreater(built,0);self.assertGreater(refused,0)
            print('Collector launch oracle: %d built, %d refused, 146 equivalent'%(built,refused))

    def test_legacy_extension_and_completion_policy(self):
        zipped={'VIDA SQL research','Service documents','Build unified session','Extract referenced illustrations','Build active service bundle','Associate Workbench exports'}
        csvs={'Service title search','Guided measurement worksheet'}
        jsons={'Service operation plan','Compare service evidence','DIM service reminder research','Review active service audit','Manufacturer service evidence','VIDA readout comparison','Recorded REM / DIM','Post-drive / service readiness'}
        for t in TASKS:
            self.assertEqual(save_extension(t),'.zip' if t in zipped else '.csv' if t in csvs else '.json' if t in jsons else '')
        for code in (0,2,1,-9,None):
            expected=('Completed (exit 0); review reported completeness','success') if code==0 else ('Partial or incomplete result (exit 2); review output','warning') if code==2 else ('Task failed (exit %s); review output'%code,'error')
            result=outcome('done',code);self.assertEqual((result.message,result.severity),expected)
        self.assertEqual((outcome('error','boom').message,outcome('error','boom').severity),('Launch failed: boom','error'))

COMMAND_SOURCE_HASHES = {'TASKS': 'b9c2db7ab49e26ae149a2d1c9aa81bddbf9646b8850fee41afc3527c3b81f499', 'ROOT': '99100245654497bf220658140abeb11e1c4c5d7e0bafdb5e1ce31718efafd3f7', 'build_args': '0037900b07bafc6bc845ead332b86a534b1848c0b5ad29cdb5edb4819d38f7d3', 'validate_sql_launch': '3f005eace64931c76ed62612e4e36becfe93df2b34a82e6a714ffd7c3356d3ea'}
