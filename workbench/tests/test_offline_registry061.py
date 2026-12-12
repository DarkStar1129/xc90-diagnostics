import unittest
from xc90.offline_registry import OfflineJobRegistry

class ManualThread:
    pending=[]
    def __init__(self,target,daemon):self.target=target
    def start(self):self.pending.append(self.target)

class RegistryTests(unittest.TestCase):
    def setUp(self):
        ManualThread.pending.clear();self.allowed=True;self.called=[]
        self.r=OfflineJobRegistry(lambda e:'Safe error',lambda:self.allowed,thread_factory=ManualThread)
        def job(inputs,cancel,progress):
            self.called.append(inputs)
            for i in range(1000):progress(str(i))
            if inputs==('error',):raise ValueError('/private/path')
            return inputs
        self.r.register('review',job)
    def run_next(self):ManualThread.pending.pop(0)()
    def test_serial_and_progress_coalescing(self):
        a=self.r.submit('review',('a',),'one');b=self.r.submit('review',('b',),'two')
        self.assertNotEqual(a,b);self.assertEqual(len(ManualThread.pending),1)
        self.run_next();events=self.r.poll();self.assertEqual(events[0].result,('a',));self.assertEqual(events[0].status.progress_text,'999')
        self.run_next();self.assertEqual(self.r.poll()[0].result,('b',));self.assertTrue(self.r.drained())
    def test_cancel_queued_and_running(self):
        a=self.r.submit('review',('a',),'one');b=self.r.submit('review',('b',),'two')
        self.r.cancel_owner('two');self.r.cancel(a);self.run_next()
        self.assertEqual([e.status.state for e in self.r.poll()],['CANCELLED','CANCELLED']);self.assertEqual(self.called,[])
    def test_gate_at_delivery(self):
        self.r.submit('review',('a',),'one');self.run_next();self.allowed=False
        e=self.r.poll()[0];self.assertEqual(e.status.state,'DISCARDED');self.assertIsNone(e.result)
    def test_invalidation(self):
        self.r.submit('review',('a',),'one');self.run_next();self.r.invalidate();e=self.r.poll()[0];self.assertEqual(e.status.state,'DISCARDED');self.assertIsNone(e.result)
    def test_error_safe_and_shutdown(self):
        self.r.submit('review',('error',),'one');self.run_next();e=self.r.poll()[0];self.assertEqual(e.status.error_text,'Safe error');self.assertEqual(e.status.state,'FAILED')
        self.r.submit('review',('a',),'one');self.r.begin_shutdown();self.assertFalse(self.r.drained());self.run_next();self.assertTrue(self.r.drained())
        with self.assertRaises(ValueError):self.r.submit('review',('b',),'one')
    def test_limits_and_inputs(self):
        with self.assertRaises(ValueError):self.r.submit('transport',(),'one')
        with self.assertRaises(ValueError):self.r.submit('review',(object(),),'one')
        for i in range(5):self.r.submit('review',(i,),'one')
        with self.assertRaises(ValueError):self.r.submit('review',(6,),'one')


# Permanent lifecycle regressions adapted from PR #18 scratch tests.
class HardeningTests(unittest.TestCase):
    def make(self,gate=lambda:True,**kw):
        ManualThread.pending.clear()
        return OfflineJobRegistry(lambda e:'Safe error',gate,thread_factory=ManualThread,**kw)
    def drain_one(self,r):
        ManualThread.pending.pop(0)();return r.poll()

    def test_base_exception_always_terminal(self):
        for exc in (SystemExit(3),GeneratorExit(),KeyboardInterrupt()):
            with self.subTest(exc=type(exc).__name__):
                r=self.make();r.register('k',lambda i,c,p:(_ for _ in ()).throw(exc))
                r.submit('k',(),'o');e=self.drain_one(r)[0]
                self.assertEqual((e.status.state,e.status.error_text,e.result),('FAILED','Offline analysis failed',None))
                self.assertTrue(r.drained());self.assertFalse(r.active())
    def test_base_exception_after_cancel(self):
        r=self.make()
        def job(i,c,p):r.cancel_owner('o');raise SystemExit(3)
        r.register('k',job);r.submit('k',(),'o');e=self.drain_one(r)[0]
        self.assertEqual(e.status.state,'CANCELLED');self.assertIsNone(e.result);self.assertTrue(r.drained())
    def test_title_clock_and_freeze(self):
        times=iter((10.0,11.0));r=self.make(clock=lambda:next(times));r.register('k',lambda i,c,p:1,title='Synthetic analysis');r.freeze()
        with self.assertRaises(TypeError):r.kinds['k']=lambda i,c,p:2
        with self.assertRaises(ValueError):r.register('other',lambda i,c,p:1)
        a=r.submit('k',(),'o');self.assertEqual(r.status(a).started_s,10.0);self.assertIsNone(r.status(a).finished_s)
        e=self.drain_one(r)[0];self.assertEqual((e.status.title,e.status.started_s,e.status.finished_s),('Synthetic analysis',10.0,11.0))
    def test_distinct_refusals_and_owner(self):
        from xc90.offline_registry import RegistryClosed,RegistryFull,RegistryGated,UnknownOperation
        gate=[True];r=self.make(lambda:gate[0]);r.register('k',lambda i,c,p:1)
        with self.assertRaises(UnknownOperation):r.submit('x',(),'o')
        with self.assertRaises(ValueError):r.submit('k',(),object())
        gate[0]=False
        with self.assertRaises(RegistryGated):r.submit('k',(),'o')
        gate[0]=True
        for i in range(5):r.submit('k',(i,),'o')
        with self.assertRaises(RegistryFull):r.submit('k',(),'o')
        r.begin_shutdown()
        with self.assertRaises(RegistryClosed):r.submit('k',(),'o')
        self.drain_one(r);self.assertTrue(r.drained())
    def test_cancel_after_result_and_repeated_cancel(self):
        r=self.make();r.register('k',lambda i,c,p:1);a=r.submit('k',(),'o');ManualThread.pending.pop()()
        self.assertTrue(r.active());r.cancel(a);r.cancel(a);r.cancel('unknown');e=r.poll()[0]
        self.assertEqual(e.status.state,'CANCELLED');self.assertIsNone(e.result);self.assertEqual(r.poll(),())
    def test_progress_late_and_bounded(self):
        r=self.make();callbacks=[]
        def job(i,c,p):
            callbacks.append(p);p('x'*100000);r.cancel_owner('o');p('late');return 1
        r.register('k',job);r.submit('k',(),'o');e=self.drain_one(r)[0]
        self.assertEqual(e.status.state,'CANCELLED');self.assertEqual(e.status.progress_text,'x'*512)
        callbacks[0]('too late');self.assertEqual(r.poll(),())
    def test_start_failure_and_next_submission(self):
        class BadThread:
            def __init__(self,target,daemon):pass
            def start(self):raise RuntimeError('failure')
        r=OfflineJobRegistry(lambda e:'safe',lambda:True,thread_factory=BadThread)
        r.register('k',lambda i,c,p:1);r.submit('k',(),'o');r.submit('k',(),'o')
        self.assertEqual([e.status.state for e in r.poll()],['FAILED','FAILED']);self.assertTrue(r.drained())
    def test_progress_and_error_formatter_failure(self):
        class Bad:
            def __str__(self):raise RuntimeError('/private/path')
        r=self.make();r.register('k',lambda i,c,p:p(Bad()),safe_error=lambda e:(_ for _ in ()).throw(SystemExit(3)))
        r.submit('k',(),'o');e=self.drain_one(r)[0];self.assertEqual(e.status.error_text,'Offline analysis failed');self.assertTrue(r.drained())
    def test_gate_cancels_queued_and_discards_running(self):
        g=[True];r=self.make(lambda:g[0]);r.register('k',lambda i,c,p:'R');r.submit('k',(),'o');r.submit('k',(),'p');g[0]=False
        self.assertEqual([e.status.state for e in r.poll()],['RUNNING','QUEUED'])
        self.assertEqual(r.poll()[0].status.state,'CANCELLED');self.assertEqual(self.drain_one(r)[0].status.state,'DISCARDED')
    def test_generation_invalidation_then_new_job(self):
        r=self.make();r.register('k',lambda i,c,p:i);r.submit('k',('a',),'o');r.invalidate();r.submit('k',('b',),'o')
        self.assertEqual([e.status.state for e in self.drain_one(r)],['DISCARDED','QUEUED']);self.assertEqual(self.drain_one(r)[0].result,('b',))
    def test_gate_reopens_before_delivery(self):
        g=[True];r=self.make(lambda:g[0]);r.register('k',lambda i,c,p:1);r.submit('k',(),'o');g[0]=False;ManualThread.pending.pop(0)();g[0]=True
        self.assertEqual(r.poll()[0].status.state,'SUCCEEDED')
    def test_capacity_counts_terminal_pending_delivery(self):
        from xc90.offline_registry import RegistryFull
        r=self.make();r.register('k',lambda i,c,p:1);ids=[r.submit('k',(),'o') for _ in range(5)]
        for i in ids:r.cancel(i)
        with self.assertRaises(RegistryFull):r.submit('k',(),'o')
        r.poll();r.submit('k',(),'o')
    def test_pruning_and_release(self):
        import gc,weakref
        class Result:pass
        refs=[]
        def job(i,c,p):b=Result();refs.append(weakref.ref(b));return b
        r=self.make(keep_finished=3);r.register('k',job)
        for _ in range(10):r.submit('k',(),'o');events=self.drain_one(r);del events
        gc.collect();self.assertTrue(all(x() is None for x in refs));self.assertLessEqual(len(r.jobs),3)
    def test_owner_isolation_and_shutdown(self):
        r=self.make();r.register('k',lambda i,c,p:1);r.submit('k',(),'a');r.submit('k',(),'a');r.submit('k',(),'b');r.cancel_owner('a')
        self.assertEqual([e.status.state for e in self.drain_one(r)],['CANCELLED','CANCELLED','QUEUED']);r.begin_shutdown()
        self.assertEqual(self.drain_one(r)[0].status.state,'DISCARDED');self.assertTrue(r.drained())
        r=self.make();r.begin_shutdown();self.assertTrue(r.drained())
    def test_registration_and_inert_inputs(self):
        r=self.make();r.register('k',lambda i,c,p:1)
        class S(str):pass
        for bad in ([],('a',[1]),(1.5,),(b'x',),(object(),),(S('x'),)):
            with self.assertRaises(ValueError):r.submit('k',bad,'o')
        r.submit('k',(),'o')
        with self.assertRaises(ValueError):r.register('x',lambda i,c,p:1)
        self.drain_one(r)
    def test_real_threads_seeded_exactly_once(self):
        import random,time,threading
        from xc90.offline_registry import TERMINAL
        for seed in range(8):
            rnd=random.Random(seed);r=OfflineJobRegistry(lambda e:'safe',lambda:True);ran=set();duplicate_runs=[];ran_lock=threading.Lock()
            def job(i,c,p):
                with ran_lock:
                    if i[0] in ran:duplicate_runs.append(i[0]);raise AssertionError('run twice')
                    ran.add(i[0])
                for n in range(i[0]%11):
                    if c():return 'late'
                    p(n);time.sleep(.0003)
                if i[1]=='err':raise ValueError('synthetic')
                return ('ok',)+i
            r.register('k',job);submitted={};terminal={};cancelled=set();next_id=0
            def collect(events):
                for e in events:
                    s=e.status
                    if s.state in TERMINAL:
                        self.assertNotIn(s.job_id,terminal);terminal[s.job_id]=s.state
                        if s.state=='SUCCEEDED':
                            self.assertNotIn(s.job_id,cancelled);self.assertEqual(submitted[s.job_id][0],r.generation);self.assertEqual(e.result[0],'ok')
                        else:self.assertIsNone(e.result)
            end=time.monotonic()+.22
            while time.monotonic()<end:
                op=rnd.random()
                try:
                    if op<.4:
                        next_id+=1;owner=rnd.choice('xyz');j=r.submit('k',(next_id,rnd.choice(('a','err'))),owner);submitted[j]=(r.generation,owner)
                    elif op<.5 and submitted:
                        j=rnd.choice(list(submitted));r.cancel(j);cancelled.add(j)
                    elif op<.55:
                        owner=rnd.choice('xyz');r.cancel_owner(owner);cancelled.update(j for j,(_,o) in submitted.items() if o==owner)
                    elif op<.6:r.invalidate()
                except ValueError:pass
                collect(r.poll());time.sleep(.0005)
            r.begin_shutdown();end=time.monotonic()+3
            while not r.drained() and time.monotonic()<end:time.sleep(.002)
            self.assertTrue(r.drained());collect(r.poll());self.assertEqual(set(terminal),set(submitted));self.assertFalse(r.active());self.assertFalse(duplicate_runs)
    def test_noncooperative_worker_remains_active_until_exit(self):
        import threading,time
        entered=threading.Event();release=threading.Event();r=OfflineJobRegistry(lambda e:'safe',lambda:True)
        def job(i,c,p):entered.set();release.wait(3);return 'late'
        r.register('k',job);r.submit('k',(),'o');self.assertTrue(entered.wait(2))
        try:r.begin_shutdown();self.assertFalse(r.drained());self.assertEqual(r.active()[0].state,'CANCELLING')
        finally:release.set()
        end=time.monotonic()+2
        while not r.drained() and time.monotonic()<end:time.sleep(.002)
        self.assertTrue(r.drained());self.assertEqual(r.poll()[0].status.state,'DISCARDED')
