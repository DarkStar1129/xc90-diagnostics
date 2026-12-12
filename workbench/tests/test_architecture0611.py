"""Static regression guards, not a runtime sandbox. Reviewed baseline: 07f86452."""
import ast
import hashlib
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/'xc90'
ALLOWED={
    'design_tokens':set(),
    'view_models':{'dataclasses','typing','types','design_tokens'},
    'control_state':{'dataclasses','typing','types','view_models'},
    'overview_controller':{'view_models'},
    'diagnostics_controller':{'view_models','polling','volvo_uds'},
    'transmission_controller':{'view_models','tcm_temperature','tcm_recording','transmission_timeline'},
    'offline_registry':{'threading','itertools','time','types','dataclasses','view_models'},
    'offline_controller':{'csv','json','zipfile','sqlite3','fault_coverage','catalog_intelligence','transmission_timeline','offline_registry','vida_db','definition_engine'},
}
SERVICE={'active_service','service_operations','service_interlock','ecm_service_candidate'}
TRANSPORT={'j2534','session','transport_replay','body_live','mongoose_j2534','ctypes','socket','subprocess','obd'}
GUI={'tkinter','_tkinter','tk_design','ui','integrated'}
CLOSURE=set('acceptance_summary body body_variants capture_archive catalog_intelligence compare definition_engine design_tokens fault_catalog fault_coverage knowledge offline_controller offline_registry research review tcm_parameters tcm_recording tcm_temperature transmission_timeline vida_db vida_log view_models volvo_uds'.split())
# Two pre-existing read-only UI imports are retained, not generalized exceptions.
LEGACY_UI_IMPORTS={('maintenance_ui','service_operations','history'),('service_validation_ui','service_interlock','status'),('service_validation_ui','service_interlock','default_path')}


def imports(tree):
    """Return normalized module, imported member; includes relative aliases."""
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            for a in n.names:
                parts=a.name.split('.')
                yield (parts[1] if parts[0]=='xc90' and len(parts)>1 else parts[0],None)
        elif isinstance(n,ast.ImportFrom):
            parts=(n.module or '').split('.')
            base=parts[0]
            if base=='xc90':base=parts[1] if len(parts)>1 else ''
            for a in n.names:yield (base or a.name.split('.')[0],a.name)


def tree(name):return ast.parse((ROOT/(name+'.py')).read_text(encoding='utf-8'))
def sha(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()


class ArchitectureTests(unittest.TestCase):
    def test_import_parser_catches_relative_and_absolute_forms(self):
        for src in ('from . import j2534','from xc90 import j2534','import xc90.j2534','from .j2534 import J2534'):
            self.assertIn('j2534',{m for m,_ in imports(ast.parse(src))})

    def test_direct_rules_A1_A2_A3_A5_A6(self):
        for name,allowed in ALLOWED.items():
            with self.subTest(module=name):
                t=tree(name);entries=set(imports(t));mods={m for m,_ in entries}
                self.assertFalse(mods&(GUI|TRANSPORT|SERVICE|{'concurrent'}))
                self.assertFalse(any(m.endswith('_ui') for m in mods))
                self.assertLessEqual(mods,allowed)
                if 'volvo_uds' in mods:self.assertEqual({(m,a) for m,a in entries if m=='volvo_uds'},{('volvo_uds','MODULES')})
                if name=='transmission_controller':
                    self.assertEqual({(m,a) for m,a in entries if m in ('tcm_recording','tcm_temperature')},{('tcm_recording','captures'),('tcm_temperature','latest')})
                self.assertFalse({n.id for n in ast.walk(t) if isinstance(n,ast.Name)}&{'messagebox','filedialog','simpledialog'})

    def test_transitive_offline_imports_reviewed_closure(self):
        pending=['offline_controller'];seen=set();local={p.stem for p in ROOT.glob('*.py')}
        while pending:
            name=pending.pop()
            if name in seen:continue
            seen.add(name);mods={m for m,_ in imports(tree(name))}
            self.assertFalse(mods&(TRANSPORT|SERVICE|GUI),name)
            self.assertFalse(any(m.endswith('_ui') for m in mods),name)
            pending.extend((mods&local)-seen)
        self.assertEqual(seen,CLOSURE)

    def test_existing_UI_service_imports_do_not_expand(self):
        found=set()
        for p in ROOT.rglob('*_ui.py'):
            for m,a in imports(ast.parse(p.read_text(encoding='utf-8'))):
                if m in SERVICE:found.add((p.stem,m,a))
        self.assertEqual(found,LEGACY_UI_IMPORTS)

    def test_clear_path_unchanged_A4(self):
        source=(ROOT/'ui.py').read_text(encoding='utf-8');t=ast.parse(source)
        methods={n.name:n for n in ast.walk(t) if isinstance(n,ast.FunctionDef)}
        self.assertEqual(sha(ast.get_source_segment(source,methods['prepare_clear'])),'1002df06e01a948863bbe1f6d69682fd1c7daf5335feed4b67ff589bad68a6ba')
        a=source.index('        elif name == "Prepare emissions clear":');b=source.index('        elif name == "Connect":',a)
        self.assertEqual(sha(source[a:b]),'2991e949f497a2c51d67e597d39367efcde7a765811cf1e5d44c5e8378684a65')
        self.assertEqual(source.count('enable(self.clear_button, ready and available(self.session.transport))'),1)
        self.assertEqual(source.count('self.run("Experimental emissions clear"'),1)
        def imports_execute(node):return [n for n in ast.walk(node) if isinstance(n,ast.ImportFrom) and n.module=='active_service' and any(a.name=='execute' for a in n.names)]
        self.assertEqual(len(imports_execute(t)),1);self.assertEqual(len(imports_execute(methods['finish'])),1)

    def test_fixed_registration_and_single_controller_implementations(self):
        kinds=[];registrations=[];defs=[];calls={}
        for p in ROOT.rglob('*.py'):
            for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=='register':
                    registrations.append(p.stem);kind=ast.literal_eval(n.args[0]);kinds.append(kind)
                    self.assertIsInstance(n.args[1],ast.Lambda)
                    self.assertIsInstance(n.args[1].body,ast.Call)
                    self.assertIsInstance(n.args[1].body.func,ast.Name)
                    calls[kind]=n.args[1].body.func.id
                if isinstance(n,ast.FunctionDef) and (n.name in ('compute_controls','error_message') or n.name=='analyze' and [a.arg for a in n.args.args]==['inputs','dashboard','cancel','progress']):defs.append((p.stem,n.name))
        self.assertEqual(registrations,['offline_controller']*5)
        self.assertEqual(calls,{'fault-coverage':'analyze','transmission-dashboard':'analyze','sql-search':'search','definition-audit':'audit','sql-library':'library'})
        self.assertCountEqual(kinds,['fault-coverage','transmission-dashboard','sql-search','definition-audit','sql-library'])
        self.assertCountEqual(defs,[('control_state','compute_controls'),('offline_controller','error_message'),('offline_controller','analyze')])
