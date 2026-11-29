import unittest
from research_center import build_args, validate_sql_launch

class GUIHotfix054(unittest.TestCase):
    def test_default_sqlcmd(self):
        cmd=build_args('VIDA SQL research',{})
        self.assertEqual(cmd[cmd.index('--backend')+1],'sqlcmd')
        self.assertNotIn('--allow-bundled-script',cmd)
        validate_sql_launch({})
    def test_powershell_requires_explicit_permission(self):
        with self.assertRaisesRegex(ValueError,'explicit process-only permission'):
            validate_sql_launch({'backend':'powershell','bypass':False})
        validate_sql_launch({'backend':'powershell','bypass':True})
        cmd=build_args('VIDA SQL research',{'backend':'powershell','bypass':True})
        self.assertIn('--allow-bundled-script',cmd)
    def test_sqlcmd_never_bypasses(self):
        validate_sql_launch({'backend':'sqlcmd','bypass':True})
        cmd=build_args('VIDA SQL research',{'backend':'sqlcmd','bypass':True})
        self.assertNotIn('--allow-bundled-script',cmd)
