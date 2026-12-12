"""Task selection and launch planning only. No subprocess or widget calls."""
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, Optional
from research_center import TASKS, build_args, validate_sql_launch, ROOT
import sys
import task_groups as groups

SQL_TASKS=('VIDA SQL research','Service documents','Service title search','Extract referenced illustrations')
WINDOWS_TASKS=('Live capture',)+SQL_TASKS+('Environment health',)

@dataclass(frozen=True)
class LaunchPlan:
    command: Tuple[str,...]
    confirmations: Tuple[str,...]
    windows_only: bool
    output_parent: Optional[str]

@dataclass(frozen=True)
class TaskSelection:
    group: str='VIDA SQL'
    task: str='VIDA SQL research'
    @property
    def task_names(self):return groups.tasks_for(self.group,TASKS)
    def choose_group(self,group):
        choices=groups.tasks_for(group,TASKS)
        return TaskSelection(group,self.task if self.task in choices else choices[0])
    def choose_task(self,task):
        return TaskSelection(self.group if task in self.task_names else groups.primary_group(task),task)

def plan_launch(task,values,os_name,root=ROOT,exe=sys.executable):
    if task=='VIDA SQL research':validate_sql_launch(values)
    cmd=build_args(task,values,root,exe)
    if task in WINDOWS_TASKS and os_name!='nt':raise ValueError('This operation requires the Windows diagnostic machine')
    confirmations=tuple(c for c,yes in [('sql_private',task in SQL_TASKS),('powershell_bypass','--allow-bundled-script' in cmd)] if yes)
    output=str(Path(cmd[cmd.index('--output')+1]).parent) if 'output' in TASKS[task][1] and '--output' in cmd else None
    return LaunchPlan(tuple(cmd),confirmations,task in WINDOWS_TASKS,output)

def save_extension(task):
    return '.zip' if task in ('VIDA SQL research','Service documents','Build unified session','Extract referenced illustrations','Build active service bundle','Associate Workbench exports') else '.csv' if task in ('Service title search','Guided measurement worksheet') else '.json' if task in ('Service operation plan','Compare service evidence','DIM service reminder research','Review active service audit','Manufacturer service evidence','VIDA readout comparison','Recorded REM / DIM','Post-drive / service readiness') else ''

@dataclass(frozen=True)
class TaskOutcome:
    message: str
    severity: str

def outcome(kind,value):
    msg=(('Completed (exit 0); review reported completeness' if value==0 else 'Partial or incomplete result (exit 2); review output' if value==2 else 'Task failed (exit %s); review output'%value) if kind=='done' else 'Launch failed: '+str(value))
    return TaskOutcome(msg,'success' if kind=='done' and value==0 else 'warning' if kind=='done' and value==2 else 'error')
