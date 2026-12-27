"""Acceptance checks through the simulated operator and command boundaries."""
from pathlib import Path
import tempfile
import unittest


class Pilot(unittest.TestCase):
    def scope(self):
        import time
        now=int(time.time())
        return dict(source='a'*64,wheel='b'*64,evidence='c'*64,plan='d'*64,model='Cascade',
            settings='e'*64,client='opencode',binary='f'*64,task='repair-c',fixture='1'*64,
            host='machine',endpoint='http://127.0.0.1:8000',session='engine',home='/fixture',
            purpose='pilot',window='unique',start=now-1,expires=now+3300,
            actions=['load','qualify','warmup','attempt','grade','cleanup','notify'])


    def test_duplicate_grant(self):
        from concurrent.futures import ThreadPoolExecutor
        from macbench.consent import Grant
        from macbench.host import Coordinator
        from macbench.protocol import Problem
        with tempfile.TemporaryDirectory() as tmp:
            scope=self.scope()
            current=['fixture-id']
            def reserve(i):
                coord=Coordinator(scope['endpoint'],tmp)
                grant=Grant(coord,dict(scope,home=str(Path(tmp)/str(i))),lambda s:current[0])
                try:
                    grant.consume('req')
                    return grant
                except Problem:
                    return None
            with ThreadPoolExecutor(2) as pool:
                winners=list(filter(None,pool.map(reserve,range(2))))
            winner,=winners
            self.assertTrue(winner.valid())
            with self.assertRaises(Problem):
                winner.consume('changed')
            current[0]=None
            self.assertFalse(winner.valid())
            self.assertIsNone(reserve(3))


    def test_pilot_drift(self):
        from macbench.planner import pilot_plan,verify_pilot
        from macbench.protocol import Problem
        info=pilot_plan()
        plan=info['plan']
        expected=info['plan_digest']
        self.assertEqual(info['maximum_timed_seconds'],1200)
        self.assertEqual(plan['budget'],2700)
        self.assertEqual(len(plan['slots']),1)
        self.assertTrue(info['blockers'][0])
        actual=plan['slots'][0]['inputs']
        verify_pilot(plan,expected,actual)
        with self.assertRaises(Problem):
            verify_pilot(plan,expected,dict(actual,model='foreign'))
        plan['slots'][0]['inputs']['prompt']='dirty'
        with self.assertRaises(Problem):
            verify_pilot(plan,expected,actual)

    def make_pilot(self,root,home='jobs'):
        from macbench.pilot import PilotQueue
        from macbench.host import Coordinator
        from macbench.planner import pilot_plan
        from macbench.protocol import digest
        from macbench.journal import Journal
        from macbench.consent import Grant
        self.window=getattr(self,'window',self.scope())
        plan=pilot_plan()['plan']
        self.inputs=plan['slots'][0]['inputs']
        folder=(Path(root)/home).resolve()
        scope=dict(self.window,home=str(folder),plan=digest(plan),settings=digest(self.inputs),
                   fixture=self.inputs['fixture'],binary=self.inputs['binary'])
        coord=Coordinator(scope['endpoint'],Path(root)/'endpoint')
        return PilotQueue(Journal(folder),coord,Grant(coord,scope,lambda s:'fixture'),plan)

    def test_pilot_replay(self):
        from macbench.protocol import Problem
        with tempfile.TemporaryDirectory() as tmp:
            q=self.make_pilot(tmp)
            cid,new=q.submit('request',self.inputs)
            self.assertTrue(new)
            self.assertEqual(self.make_pilot(tmp).submit('request',self.inputs),(cid,False))
            self.assertEqual(q.jobs.read(cid)['state'],'queued')
            with self.assertRaises(Problem):
                self.make_pilot(tmp,'other').submit('request',self.inputs)
            with self.assertRaises(Problem):
                q.submit('request',dict(self.inputs,model='different'))
            q.reserve(cid)
            self.assertTrue(q.jobs.read(cid)['slots'][0]['attempt_id'])
            with self.assertRaises(Problem):
                q.reserve(cid)

    def test_shared_stop(self):
        from macbench.protocol import Problem
        from macbench.pilot import Device
        with tempfile.TemporaryDirectory() as tmp:
            q=self.make_pilot(tmp)
            q.submit('req',self.inputs)
            device=FixtureDevice(self.inputs)
            guard=Device(q,device)
            for key in device.state:
                if key=='owner':
                    continue
                device.omit=key
                with self.subTest(key=key),self.assertRaises((Problem,KeyError)):
                    guard.load()
            device.omit=None
            self.assertEqual(device.loads,0)
            guard.load()
            for delta in (dict(ac=False),dict(foreign=1),dict(session='other')):
                original=device.state.copy()
                device.state.update(delta)
                with self.assertRaises(Problem):
                    guard.poll()
                device.state=original
            self.assertTrue(guard.close(sleep=lambda _:None))
            self.assertEqual((device.loads,device.unloads,device.final),(1,1,1))


class FixtureDevice:
    def __init__(self,inputs):
        self.inputs=inputs
        self.omit=None
        self.loads=self.unloads=self.final=0
        self.state=dict(ac=True,permission=True,exclusive=True,fresh=True,watcher=True,local=True,
            settings_match=True,session='engine',host='machine',runtime='omlx',available=27*2**30,
            disk=32*2**30,overhead=2**30,pressure='normal',active=0,queued=0,loading=0,
            foreign=0,resident=0,models=[],owner=None)

    def read(self,timeout):
        return {k:v for k,v in self.state.items() if k!=self.omit}

    def load(self,token,timeout):
        self.loads+=1
        self.state.update(models=[self.inputs['model']],resident=18664196972,owner=token)
        return True

    def stop_owned(self,timeout):
        pass

    def unload(self,model,timeout):
        self.unloads+=1
        self.state.update(models=[],resident=0)
        return True

    def confirm(self,timeout):
        self.final+=1
        return self.read(timeout)
