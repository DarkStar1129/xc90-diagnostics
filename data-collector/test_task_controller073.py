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
