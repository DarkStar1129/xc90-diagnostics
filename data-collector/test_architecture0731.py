"""A7: presentation-only task planning, no new execution path."""
import ast
from pathlib import Path
import unittest

class ArchitectureTests(unittest.TestCase):
    def test_task_controller_imports(self):
        root=Path(__file__).resolve().parent
        for name in ('task_controller','task_groups'):
            t=ast.parse((root/(name+'.py')).read_text(encoding='utf-8'))
            for n in ast.walk(t):
                if isinstance(n,(ast.Import,ast.ImportFrom)):
                    modules={a.name.split('.')[0] for a in n.names} if isinstance(n,ast.Import) or not n.module else {n.module.split('.')[0]}
                    self.assertFalse(modules&{'tkinter','_tkinter','subprocess','socket','capture_gui'})
                    if 'research_center' in modules:
                        self.assertIsInstance(n,ast.ImportFrom)
                        self.assertEqual({a.name for a in n.names},{'TASKS','build_args','validate_sql_launch','ROOT'})
                if isinstance(n,ast.Name):self.assertNotIn(n.id,{'subprocess','socket','tkinter','capture_gui'})
