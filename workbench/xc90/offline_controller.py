"""Allowlisted read-only offline research. No GUI, service or transport calls."""
import csv
import json
import zipfile
import sqlite3
from . import fault_coverage, catalog_intelligence
from .transmission_timeline import render_timeline
from .offline_registry import OfflineJobRegistry
from .vida_db import search, library
from .definition_engine import audit

# Only known fixed application messages are displayed. Exception strings may contain
# private paths, CSV values or other input-derived data.
SAFE_ERRORS = frozenset((
    'Invalid SQL archive bounds','Oversized manifest','Invalid SQL archive manifest',
    'Unexpected dataset filename','Dataset digest mismatch','Invalid dataset columns',
    'Malformed or oversized CSV','Invalid dataset status','Dataset status mismatch',
    'Missing dataset status or variants','SQL readout missing or ambiguous',
    'Catalog retained-data limit exceeded; use a narrower SQL export','Duplicate JSON key',
    'Input exceeds 32 MiB','Oversized Workbench report',
))


def error_message(exc):
    if type(exc) is ValueError and str(exc) in SAFE_ERRORS:
        return str(exc)
    if isinstance(exc, (OSError, zipfile.BadZipFile)):
        return 'Cannot read the selected evidence file. Check the file, permissions and archive integrity.'
    if isinstance(exc, (ValueError, TypeError, KeyError, AttributeError, UnicodeError, csv.Error, RecursionError)):
        return 'Evidence format or selection is invalid. Check the source, session, readout and catalog.'
    return 'Offline analysis failed. Check the selected inputs and retry.'


def library_error(exc):
    if type(exc) is ValueError and str(exc) in ('Enter a search term of 1–200 characters','Select an existing .sqlite3 research library','Not a recognized Workbench research library'):
        return str(exc)
    if isinstance(exc,sqlite3.Error):return 'Cannot read the local research library. Close other Workbench windows and retry.'
    if isinstance(exc,OSError):return 'Cannot read the local research library. Check the file and permissions.'
    return 'Offline analysis failed. Check the selected inputs and retry.'


def analyze(inputs, dashboard, cancel, progress):
    path, catalog, wb, session, readout, sql_readout = inputs
    catalog_intelligence.check_cancel(cancel)
    progress('Reading saved evidence')
    report = fault_coverage.read_report(wb) if wb else None
    if catalog:
        data = catalog_intelligence.review(path, catalog, session, readout, report, sql_readout,
                                           cancel=cancel, progress=progress)
    else:
        data = fault_coverage.review(path, None, session, readout, report)
    catalog_intelligence.check_cancel(cancel)
    timeline = None
    if dashboard:
        research = data['catalog_intelligence']
        content = catalog_intelligence.render_dashboard(research['transmission_dashboard'])
        content += render_timeline(research['recorded_timeline'], research['vida_transmission_inventory'])
        timeline = research['recorded_timeline']
    else:
        content = json.dumps(data, indent=2, allow_nan=False)
    return content, tuple(x for x in (path, catalog, wb) if x), timeline


class OfflineResearchController:
    def __init__(self,gate):
        self.registry=OfflineJobRegistry(error_message,gate)
        self.registry.register('fault-coverage',lambda inputs,cancel,progress:analyze(inputs,False,cancel,progress),title='Volvo fault coverage')
        self.registry.register('transmission-dashboard',lambda inputs,cancel,progress:analyze(inputs,True,cancel,progress),title='Transmission dashboard')
        self.registry.register('sql-search',lambda inputs,cancel,progress:search(*inputs,cancel=cancel),title='VIDA SQL metadata search',safe_error=library_error)
        self.registry.register('definition-audit',lambda inputs,cancel,progress:audit(*inputs,cancel=cancel),title='Provisional definition audit',safe_error=library_error)
        self.registry.register('sql-library',lambda inputs,cancel,progress:library(*inputs,cancel=cancel),title='VIDA SQL research library',safe_error=library_error)
        self.registry.freeze()
