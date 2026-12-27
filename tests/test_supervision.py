import os
import subprocess
import sys
import unittest
import tempfile
from pathlib import Path

from macbench.protocol import Problem

READY = dict(ac=True,permission=True,runtime='omlx',session='a',pressure='normal',
             disk=11*2**30,available=9000,headroom=5000,window=300,timed=30,
             warmup=5,grading=15,models=[],resident=0,loading=0,active=0,queued=0,
             settings_match=True,fresh=True,exclusive=True)


class HostTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)

    def test_two_homes_one_endpoint(self):
        from macbench.host import Coordinator
        a = Coordinator('http://localhost:8000/', self.root)
        for bad in [dict(window=40),dict(runtime='wrong'),dict(headroom=0),dict(disk=5),
                    dict(pressure='high'),dict(ac=False),dict(permission=False),dict(active=1)]:
            with self.assertRaises(Problem):
                a.acquire(dict(READY,**bad),'fixture','omlx')
        a.acquire(READY,'fixture','omlx')
        script = """from macbench.host import Coordinator
from macbench.protocol import Problem
import sys
try:
    Coordinator('http://127.0.0.1:8000',sys.argv[1]).acquire(%r,'fixture','omlx')
except Problem as e:
    sys.exit(e.code)
""" % READY
        r=subprocess.run([sys.executable,'-B','-c',script,str(self.root)],
                         env=dict(os.environ, MACBENCH_HOME=str(self.root/'other')))
        self.assertEqual(r.returncode,4)

    def test_cleanup_after_sensor_loss(self):
        from macbench.host import Coordinator
        for case in ('power','busy','restart','sensor','lost_ack','bad_final'):
            host=Coordinator('http://localhost:8000',self.root/case)
            token=host.acquire(READY,'fixture','omlx')
            clock=[0]
            signals=[]
            sends=[]
            def read(timeout):
                if case=='sensor':
                    raise OSError()
                loaded=not sends
                return dict(READY,owner=token,session='b' if case=='restart' else 'a',
                            ac=False,models=['fixture'] if loaded else [],
                            active=int(case=='busy'),queued=int(case=='busy'),
                            resident=100 if loaded or case=='bad_final' else 0)
            def send(model,timeout):
                sends.append(model)
                if case=='lost_ack':
                    raise TimeoutError()
            def wait(n):
                clock[0]+=n
            outcome=host.cleanup(token,read,send,lambda grace:signals.append(grace),
                                 clock=lambda:clock[0],sleep=wait)
            self.assertEqual(outcome,case=='power')
            self.assertLessEqual(clock[0],120)
            self.assertEqual(signals,[5])
            self.assertLessEqual(len(sends),1)
            if not outcome:
                with self.assertRaises(Problem):
                    host.acquire(READY,'fixture','omlx')

    def test_stale_republish(self):
        from macbench.signals import snapshot, publish, monitor
        from macbench.journal import Journal, simple
        j=Journal(self.root)
        c,_=j.create(simple('sample-good'),'first')
        c['worker_at']='2026-12-24T10:00:00+00:00'
        self.assertEqual(snapshot(c,'2026-12-24T12:00:00+00:00')['freshness'],'stale')
        self.assertEqual(snapshot(c,'2026-12-24T10:20:00+00:00')['freshness'],'stale')
        def broken(data):
            raise OSError()
        self.assertEqual(publish(c,broken),'display_warning')
        calls=[]
        monitor(lambda:READY,lambda x:calls.append(x),lambda:publish(c,broken),cycles=2,sleep=calls.append)
        self.assertEqual(calls,[READY,5,READY])
        self.assertEqual(j.read(c['id'])['sequence'],1)

    def test_watch_reconnect(self):
        from macbench.signals import poll, events
        from macbench.journal import Journal, simple
        import json
        j=Journal(self.root)
        c,_=j.create(simple('sample-good'),'run')
        cid=c['id']
        def watch(*args):
            return subprocess.run([sys.executable,'-B','-m','macbench','watch','--home',str(self.root),
                '--campaign',cid,'--ndjson',*args],capture_output=True,text=True,timeout=4)
        self.assertEqual(watch('--timeout','0').returncode,7)
        j.execute(cid)
        lines=[json.loads(x) for x in watch('--after','1').stdout.splitlines()]
        self.assertEqual([x['sequence'] for x in lines],[2,3,4,4])
        self.assertEqual(lines[-1]['event_type'],'snapshot')
        self.assertEqual(len(events(j,cid,1)),3)
        sent=[]
        def notify(event):
            sent.append(event['event_id'])
            if len(sent)==1:
                raise OSError()
        for _ in range(3):
            poll(Journal(self.root),notify)
        self.assertEqual(len(sent),2)
        self.assertEqual(sent[0],sent[1])

    def test_silent_worker_death(self):
        from macbench.journal import Journal,simple
        from macbench.signals import poll, events
        j=Journal(self.root)
        c,_=j.create(simple('sample-good'),'die')
        p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'])
        try:
            j.register(c['id'],p.pid)
            poll(j,lambda e:None)
            self.assertEqual(j.read(c['id'])['state'],'queued')
        finally:
            p.kill()
            p.wait()
        notices=[]
        for _ in range(3):
            poll(Journal(self.root),notices.append)
        self.assertEqual([e['event_type'] for e in notices],['worker_lost'])
        self.assertEqual(j.read(c['id'])['state'],'inspection_required')
        self.assertEqual(j.execute(c['id'])['state'],'inspection_required')

    def test_unload_intent_crashes(self):
        from macbench.host import Coordinator
        for point in ('before_intent','after_intent','before_send','after_send',
                      'after_ack','before_receipt','after_receipt','before_release','after_release'):
            host=Coordinator('http://localhost:8000',self.root/point)
            token=host.acquire(READY,'fixture','omlx')
            sent=[]
            def read(timeout):
                return dict(READY,owner=token,models=[] if sent else ['fixture'],resident=0 if sent else 5)
            def crash(where):
                if where==point:
                    raise SystemExit()
            with self.assertRaises(SystemExit):
                host.cleanup(token,read,lambda m,t:sent.append(m),lambda t:None,sleep=lambda t:None,fault=crash)
            for _ in range(2):
                self.assertEqual(host.reconcile(token,read,sleep=lambda t:None),bool(sent))
            self.assertLessEqual(len(sent),1)
            if sent:
                newer=host.acquire(READY,'fixture','omlx')
                host.reconcile(token,read,sleep=lambda t:None)
                with self.assertRaises(Problem):
                    host.acquire(READY,'fixture','omlx')
            else:
                self.assertFalse(host.reconcile(token,lambda t:dict(READY,owner='not-me'),sleep=lambda t:None))
