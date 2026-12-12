"""Bounded read-only job registry; no widget, session, adapter or transport objects.

Submission, polling and owner cancellation belong to the application thread. Workers
publish through a lock; their only input is a tuple of inert file-analysis arguments.
"""
import threading
import itertools
import time
from types import MappingProxyType
from dataclasses import dataclass
from .view_models import JobStatus

TERMINAL=frozenset(('SUCCEEDED','FAILED','CANCELLED','DISCARDED'))

@dataclass(frozen=True)
class JobEvent:
    status: JobStatus
    result: object = None

class RegistryRefused(ValueError): pass
class RegistryClosed(RegistryRefused): pass
class RegistryFull(RegistryRefused): pass
class RegistryGated(RegistryRefused): pass
class UnknownOperation(RegistryRefused): pass

class OfflineJobRegistry:
    def __init__(self,safe_error,gate,max_queued=4,keep_finished=20,thread_factory=threading.Thread,clock=time.monotonic):
        self.safe_error=safe_error;self.gate=gate;self.max_queued=max_queued;self.keep_finished=keep_finished
        self.thread_factory=thread_factory;self.lock=threading.RLock();self.kinds={};self.jobs={};self.ids=itertools.count(1)
        self.generation=0;self.closed=False;self.started=False
        self.clock=clock;self.titles={};self.errors={};self.frozen=False

    def register(self,kind,function,*,title=None,safe_error=None):
        if self.started or self.closed or self.frozen or kind in self.kinds:raise ValueError('Offline registration closed or duplicate')
        self.kinds[kind]=function;self.titles[kind]=title or kind;self.errors[kind]=safe_error or self.safe_error

    def freeze(self):
        with self.lock:
            self.kinds=MappingProxyType(dict(self.kinds))
            self.titles=MappingProxyType(dict(self.titles))
            self.errors=MappingProxyType(dict(self.errors))
            self.frozen=True

    def submit(self,kind,inputs,owner):
        with self.lock:
            if self.closed:raise RegistryClosed('Offline registry closed')
            if not self.gate():raise RegistryGated('Offline work unavailable')
            if kind not in self.kinds:raise UnknownOperation('Unknown offline operation')
            if type(owner) is not str:raise ValueError('Invalid offline owner')
            if type(inputs) is not tuple or any(type(x) not in (str,int,bool,type(None)) for x in inputs):raise ValueError('Invalid offline inputs')
            if len([j for j in self.jobs.values() if j['state'] not in TERMINAL or j['dirty']])>=self.max_queued+1:raise RegistryFull('Offline queue full')
            self.started=True
            ident='job-%d'%next(self.ids)
            self.jobs[ident]=dict(kind=kind,inputs=inputs,owner=owner,state='QUEUED',generation=self.generation,cancel=threading.Event(),progress='',error='',result=None,dirty=True,started_s=None,finished_s=None)
            self._start_next();return ident

    def _start_next(self):
        if self.closed or any(j['state'] in ('RUNNING','CANCELLING') for j in self.jobs.values()):return
        for ident,j in self.jobs.items():
            if j['state']=='QUEUED':
                j['state']='RUNNING';j['dirty']=True;j['started_s']=self.clock()
                try:self.thread_factory(target=lambda ident=ident:self._run(ident),daemon=True).start()
                except Exception:j.update(state='FAILED',error='Cannot start offline analysis',dirty=True,inputs=(),finished_s=self.clock())
                return

    def _run(self,ident):
        with self.lock:j=self.jobs[ident];function=self.kinds[j['kind']];inputs=j['inputs'];cancel=j['cancel']
        def progress(message):
            with self.lock:
                if not cancel.is_set() and j['state']=='RUNNING' and j['generation']==self.generation:
                    j['progress']=str(message)[:512];j['dirty']=True
        state,result,error='FAILED',None,'Offline analysis failed'
        try:
            result=None if cancel.is_set() else function(inputs,cancel.is_set,progress)
            state,error='SUCCEEDED',''
        except Exception as exc:
            result=None
            try:error=self.errors[j['kind']](exc)
            except BaseException:error='Offline analysis failed'
        except BaseException:
            # A worker exit must not leave the application's Connect interlock stuck.
            result=None
        finally:
            with self.lock:
                if j['generation']!=self.generation:state='DISCARDED';result=None;error=''
                elif cancel.is_set():state='CANCELLED';result=None;error=''
                j.update(state=state,result=result,error=error,dirty=True,inputs=(),finished_s=self.clock())

    def _status(self,ident,j):
        return JobStatus(ident,j['kind'],j['owner'],j['state'],j['progress'],j['error'],self.titles[j['kind']],j['started_s'],j['finished_s'])
    def status(self,ident):
        with self.lock:return self._status(ident,self.jobs[ident])
    def active(self):
        with self.lock:return tuple(self._status(i,j) for i,j in self.jobs.items() if j['state'] not in TERMINAL or j['dirty'])
    def cancel(self,ident):
        with self.lock:
            j=self.jobs.get(ident)
            if j is None:return
            j['cancel'].set();j['result']=None
            if j['state']=='QUEUED':j.update(state='CANCELLED',inputs=(),dirty=True,finished_s=self.clock())
            elif j['state']=='RUNNING':j['state']='CANCELLING';j['dirty']=True
            elif j['state']=='SUCCEEDED' and j['dirty']:j['state']='CANCELLED';j['error']=''
    def cancel_owner(self,owner):
        with self.lock:
            for ident,j in self.jobs.items():
                if j['owner']==owner:self.cancel(ident)
    def invalidate(self):
        with self.lock:
            self.generation+=1
            for ident,j in self.jobs.items():
                if j['state'] in TERMINAL and j['dirty']:j.update(state='DISCARDED',result=None,error='')
                elif j['state'] not in TERMINAL:
                    self.cancel(ident)
                    if j['state']=='CANCELLED':j['state']='DISCARDED'
    def poll(self,limit=50):
        events=[]
        with self.lock:
            for ident,j in self.jobs.items():
                if len(events)>=limit:break
                if not j['dirty']:continue
                if j['state'] in ('SUCCEEDED','FAILED') and (j['generation']!=self.generation or not self.gate()):j.update(state='DISCARDED',result=None,error='')
                events.append(JobEvent(self._status(ident,j),j['result'] if j['state']=='SUCCEEDED' else None))
                j['dirty']=False;j['result']=None
            finished=[i for i,j in self.jobs.items() if j['state'] in TERMINAL and not j['dirty']]
            for ident in finished[:-self.keep_finished] if self.keep_finished else finished:del self.jobs[ident]
            if self.gate():self._start_next()
            else:
                for ident,j in self.jobs.items():
                    if j['state']=='QUEUED':self.cancel(ident)
        return tuple(events)
    def begin_shutdown(self):
        with self.lock:self.closed=True;self.invalidate()
    def drained(self):
        with self.lock:return all(j['state'] in TERMINAL for j in self.jobs.values())
