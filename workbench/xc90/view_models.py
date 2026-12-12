"""Frozen display data; never consumed by service authorization."""
from dataclasses import dataclass, replace
from typing import Mapping, Optional, Tuple
from types import MappingProxyType
from .design_tokens import provenance, present

@dataclass(frozen=True)
class Provenance:
    origin: str
    freshness: str = 'not_applicable'
    verification: str = 'unknown'
    availability: str = 'value'
    reason: str = ''
    def __post_init__(self):self.as_dict()
    def as_dict(self):return provenance(self.origin,self.freshness,self.verification,self.availability,self.reason)

@dataclass(frozen=True)
class Observation:
    value: Optional[float]
    unit: str
    source: Provenance
    def __post_init__(self):
        if self.value is not None and (type(self.value) not in (int,float) or self.value!=self.value or self.value in (float('inf'),float('-inf'))):raise ValueError('Invalid numeric observation')
        if self.value is not None and (self.source.availability!='value' or self.source.verification=='withheld'):raise ValueError('Unavailable observation contains value')
        if self.value is None and self.source.availability=='value':object.__setattr__(self,'source',replace(self.source,availability='missing',reason=self.source.reason or 'value unavailable'))
    def display(self):return present(self.value,self.unit,self.source.as_dict())

@dataclass(frozen=True)
class ControlState:
    enabled: Mapping[str,bool]
    readonly: Mapping[str,bool]

@dataclass(frozen=True)
class ModeStatus:
    interface: str
    banner_text: str
    banner_kind: str
    connection: str = 'disconnected'
    source: Optional[str] = None
    link_text: str = ''

@dataclass(frozen=True)
class VoltageView:
    key: str
    display: Mapping
    low_supply_advisory: bool
    age_s: Optional[float]
    observation: Observation
    def __post_init__(self):
        d=dict(self.display);d['provenance']=MappingProxyType(dict(d['provenance']));object.__setattr__(self,'display',MappingProxyType(d))

@dataclass(frozen=True)
class SessionSummary:
    recordings: int
    unexported_recordings: int
    tcm_runs: int
    unexported_tcm_runs: int
    status_text: str

@dataclass(frozen=True)
class ReadingRow:
    iid: str
    pid: int
    when: float
    values: Tuple

@dataclass(frozen=True)
class EcuRow:
    target: str
    values: Tuple
    identified: bool

@dataclass(frozen=True)
class FaultResult:
    values: Tuple

@dataclass(frozen=True)
class TransmissionMeasurement:
    text: str
    detail: str

@dataclass(frozen=True)
class JobStatus:
    job_id: str
    kind: str
    owner: str
    state: str
    progress_text: str = ''
    error_text: str = ''
    title: str = ''
    started_s: Optional[float] = None
    finished_s: Optional[float] = None
