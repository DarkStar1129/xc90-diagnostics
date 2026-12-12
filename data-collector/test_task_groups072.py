import unittest
import task_groups as g
from research_center import TASKS


class GroupTests(unittest.TestCase):
    def test_every_original_task_and_alias(self):
        g.validate(TASKS)
        self.assertEqual(len(TASKS),32)
        self.assertEqual(g.tasks_for(g.LEGACY,TASKS),tuple(sorted(TASKS)))
        self.assertEqual(g.tasks_for('Transmission',TASKS),('SQL-backed diagnostic intelligence',))
        self.assertEqual(g.primary_group('SQL-backed diagnostic intelligence'),'Research')
        self.assertEqual(g.names(),('Capture','Verify','VIDA SQL','Research','Compare','Transmission','Service Evidence','Export',g.LEGACY))

    def test_unknown_tasks_refused(self):
        with self.assertRaises(ValueError):g.validate(dict(TASKS,new_task=None))
        with self.assertRaises(ValueError):g.validate({k:v for k,v in TASKS.items() if k!='Live capture'})
