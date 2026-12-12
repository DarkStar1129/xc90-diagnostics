"""Presentation-only task categories. Existing task names and commands stay intact."""
GROUPS = (
    ('Capture', ('Live capture','Associate Workbench exports','Build unified session')),
    ('Verify', ('Check capture / SQL archive','Check service archive','Check associated exports','Check unified session','Environment health')),
    ('VIDA SQL', ('VIDA SQL research','Service documents','Service title search','Extract referenced illustrations')),
    ('Research', ('SQL-backed diagnostic intelligence','Volvo fault coverage','Body variant review','Coverage review','Trace index','Discover service dependencies','Recorded REM / DIM')),
    ('Compare', ('VIDA readout comparison','Post-drive / service readiness','Compare service evidence')),
    ('Transmission', ()),
    ('Service Evidence', ('Manufacturer service evidence','Service recovery review','ECM candidate audit acceptance','Review active service audit','Build active service bundle','Service operation plan','DIM service reminder research','Guided measurement worksheet','Verify completed worksheet')),
    ('Export', ('Sharing summary',)),
)
ALIASES = {'Transmission': ('SQL-backed diagnostic intelligence',)}
LEGACY = 'All tasks (legacy)'


def validate(tasks):
    primary=[name for _,group in GROUPS for name in group]
    if len(primary)!=len(set(primary)) or set(primary)!=set(tasks):raise ValueError('Task grouping does not cover all existing tasks exactly once')
    if set(ALIASES)-{name for name,_ in GROUPS} or any(t not in tasks for values in ALIASES.values() for t in values):raise ValueError('Invalid task alias')


def names():return tuple(name for name,_ in GROUPS)+(LEGACY,)


def tasks_for(group,tasks):
    validate(tasks)
    if group==LEGACY:return tuple(sorted(tasks))
    return dict(GROUPS)[group]+ALIASES.get(group,())


def primary_group(task):
    return next(name for name,tasks in GROUPS if task in tasks)
