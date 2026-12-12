"""Claude scratch tests for OfflineJobRegistry (0.1.61 review). Synthetic only."""
import threading, time, random, unittest, gc, weakref
from xc90.offline_registry import OfflineJobRegistry, TERMINAL

class Manual:
    pending=[]
    def __init__(self,target,daemon):self.target=target
    def start(self):Manual.pending.append(self.target)

class FailingThread:
    def __init__(self,target,daemon):pass
    def start(self):raise RuntimeError('cannot start')

def mk(gate=lambda:True,factory=Manual,**kw):
    Manual.pending.clear()
    return OfflineJobRegistry(lambda e:'safe',gate,thread_factory=factory,**kw)

class Deterministic(unittest.TestCase):
    def test_cancel_after_result_before_delivery(self):
        r=mk();r.register('k',lambda i,c,p:'RESULT')
        a=r.submit('k',(),'o');Manual.pending.pop()();r.cancel(a)
        e=r.poll();self.assertEqual(e[0].status.state,'CANCELLED');self.assertIsNone(e[0].result)
    def test_repeated_cancel_and_unknown(self):
        r=mk();r.register('k',lambda i,c,p:1)
        a=r.submit('k',(),'o');r.cancel(a);r.cancel(a);r.cancel('nope')
        self.assertEqual([x.status.state for x in r.poll()],['CANCELLING'])
        Manual.pending.pop()();self.assertEqual([x.status.state for x in r.poll()],['CANCELLED']);self.assertEqual(r.poll(),())
    def test_progress_after_cancel_dropped(self):
        holder={}
        def f(i,c,p):holder['p']=p;holder['c']=c;return 1
        r=mk();r.register('k',f);a=r.submit('k',(),'o')
        t=Manual.pending.pop()
        # run partially: emulate by calling progress after cancel inside function
        def f2(i,c,p):p('before');r.cancel(a);p('after');return 1
        r.kinds['k']=f2;t()
        e=r.poll()[0];self.assertEqual(e.status.state,'CANCELLED');self.assertEqual(e.status.progress_text,'before')
    def test_worker_start_failure(self):
        r=mk(factory=FailingThread);r.register('k',lambda i,c,p:1)
        a=r.submit('k',(),'o');b=r.submit('k',(),'o')
        states=[x.status.state for x in r.poll()];self.assertEqual(states,['FAILED','FAILED'])
        self.assertTrue(r.drained())
    def test_exception_in_progress_and_safe_error_failure(self):
        r=OfflineJobRegistry(lambda e:1/0,lambda:True,thread_factory=Manual);Manual.pending.clear()
        class Bad:
            def __str__(self):raise RuntimeError('/secret/path')
        r.register('k',lambda i,c,p:p(Bad()))
        r.submit('k',(),'o');Manual.pending.pop()()
        e=r.poll()[0];self.assertEqual(e.status.state,'FAILED');self.assertEqual(e.status.error_text,'Offline analysis failed')
    def test_base_exception_leaves_job_running_forever(self):
        """CONFIRMED DEFECT R-01: BaseException escapes _run; job never terminal."""
        r=mk();r.register('k',lambda i,c,p:(_ for _ in ()).throw(SystemExit(3)))
        r.submit('k',(),'o')
        with self.assertRaises(SystemExit):Manual.pending.pop()()
        r.poll();self.assertFalse(r.drained())
        self.assertEqual(r.active()[0].state,'RUNNING')  # Connect interlock now stuck
        r.begin_shutdown();self.assertFalse(r.drained())
    def test_gate_false_cancels_queued_running_continues(self):
        g=[True];r=mk(gate=lambda:g[0]);r.register('k',lambda i,c,p:'R')
        r.submit('k',(),'o');r.submit('k',(),'p');g[0]=False
        ev=r.poll();self.assertEqual([x.status.state for x in ev],['RUNNING','QUEUED']);self.assertEqual(r.poll()[0].status.state,'CANCELLED')
        Manual.pending.pop()();ev=r.poll();self.assertEqual(ev[0].status.state,'DISCARDED')
    def test_gate_reopens_before_delivery(self):
        g=[True];r=mk(gate=lambda:g[0]);r.register('k',lambda i,c,p:'R')
        r.submit('k',(),'o');g[0]=False;Manual.pending.pop()();g[0]=True
        # Gate was false while running but true at delivery: result is delivered (generation unchanged).
        self.assertEqual(r.poll()[0].status.state,'SUCCEEDED')
    def test_invalidate_then_new_job(self):
        r=mk();r.register('k',lambda i,c,p:i)
        r.submit('k',('a',),'o');r.invalidate();r.submit('k',('b',),'o')
        Manual.pending.pop(0)()  # a finishes (discarded)
        ev=r.poll();self.assertEqual([x.status.state for x in ev],['DISCARDED','QUEUED'])
        Manual.pending.pop(0)();self.assertEqual(r.poll()[0].result,('b',))
    def test_capacity_counts_undelivered_terminal(self):
        r=mk();r.register('k',lambda i,c,p:1)
        ids=[r.submit('k',(),'o') for _ in range(5)]
        for i in ids:r.cancel(i)
        with self.assertRaises(ValueError):r.submit('k',(),'o')  # until polled
        r.poll();r.submit('k',(),'o')
    def test_pruning_and_result_release(self):
        class Big:pass
        refs=[]
        def f(i,c,p):b=Big();refs.append(weakref.ref(b));return b
        r=mk(keep_finished=3);r.register('k',f)
        for _ in range(10):
            r.submit('k',(),'o');Manual.pending.pop()();ev=r.poll();del ev
        gc.collect();self.assertTrue(all(x() is None for x in refs));self.assertLessEqual(len(r.jobs),3)
    def test_progress_bounded(self):
        r=mk();r.register('k',lambda i,c,p:p('x'*100000))
        r.submit('k',(),'o');Manual.pending.pop()();self.assertEqual(len(r.poll()[0].status.progress_text),512)
    def test_owner_destroyed(self):
        r=mk();r.register('k',lambda i,c,p:1)
        r.submit('k',(),'win1');r.submit('k',(),'win1');r.submit('k',(),'win2');r.cancel_owner('win1')
        Manual.pending.pop()()
        self.assertEqual([x.status.state for x in r.poll()],['CANCELLED','CANCELLED','QUEUED'])
    def test_shutdown_idle_queued(self):
        r=mk();r.begin_shutdown();self.assertTrue(r.drained())
        r=mk();r.register('k',lambda i,c,p:1);r.submit('k',(),'o');r.submit('k',(),'o');r.begin_shutdown()
        self.assertFalse(r.drained());Manual.pending.pop()();self.assertTrue(r.drained())
        self.assertEqual({x.status.state for x in r.poll()},{'DISCARDED'})
    def test_register_after_start_refused(self):
        r=mk();r.register('k',lambda i,c,p:1);r.submit('k',(),'o')
        with self.assertRaises(ValueError):r.register('x',lambda i,c,p:1)
    def test_input_types(self):
        r=mk();r.register('k',lambda i,c,p:1)
        for bad in ([],('a',[1]),(1.5,),(b'x',),(object(),)):
            with self.assertRaises(ValueError):r.submit('k',bad,'o')
        class S(str):pass
        with self.assertRaises(ValueError):r.submit('k',(S('x'),),'o')

class Threads(unittest.TestCase):
    def test_stress_exactly_once(self):
        for seed in range(40):
            rnd=random.Random(seed)
            g=[True];r=OfflineJobRegistry(lambda e:'safe',lambda:g[0])
            def f(i,c,p):
                for k in range(rnd.randint(0,30)):
                    if c():return 'late'
                    p(k);time.sleep(0.0002)
                if i and i[0]=='err':raise ValueError('x')
                return ('ok',)+i
            r.register('k',f)
            submitted={};delivered={};deadline=time.time()+0.6
            while time.time()<deadline:
                op=rnd.random()
                try:
                    if op<0.4:
                        j=r.submit('k',(rnd.choice(['a','err']),),rnd.choice('xyz'));submitted[j]=r.generation
                    elif op<0.5 and submitted:r.cancel(rnd.choice(list(submitted)))
                    elif op<0.55:r.cancel_owner(rnd.choice('xyz'))
                    elif op<0.6:r.invalidate()
                except ValueError:pass
                for e in r.poll():
                    s=e.status
                    if s.state in TERMINAL:
                        self.assertNotIn(s.job_id,delivered,'terminal twice');delivered[s.job_id]=s.state
                        if s.state=='SUCCEEDED':
                            self.assertEqual(submitted[s.job_id],r.generation);self.assertEqual(e.result[0],'ok')
                        else:self.assertIsNone(e.result)
                time.sleep(0.0005)
            r.begin_shutdown();end=time.time()+3
            while not r.drained() and time.time()<end:time.sleep(0.005)
            self.assertTrue(r.drained())
            for e in r.poll():
                if e.status.state in TERMINAL:
                    self.assertNotIn(e.status.job_id,delivered);delivered[e.status.job_id]=e.status.state
                    self.assertNotEqual(e.status.state,'SUCCEEDED')
            self.assertEqual(set(delivered),set(submitted))
            running=[t for t in threading.enumerate() if t.daemon and t is not threading.current_thread()]
    def test_noncooperative_worker_outlives_drain(self):
        ev=threading.Event();r=OfflineJobRegistry(lambda e:'safe',lambda:True)
        r.register('k',lambda i,c,p:ev.wait(2) and 'x')
        r.submit('k',(),'o');time.sleep(0.05);r.begin_shutdown()
        t=time.time()
        while not r.drained() and time.time()-t<0.5:time.sleep(0.01)
        self.assertFalse(r.drained());self.assertEqual(r.active()[0].state,'CANCELLING')
        ev.set();time.sleep(0.05);self.assertTrue(r.drained())

if __name__=='__main__':unittest.main()
