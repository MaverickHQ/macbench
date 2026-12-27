import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Commands(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)

    def cmd(self,*args,code=0):
        result=subprocess.run([sys.executable,'-B','-m','macbench',*args,'--json','--home',str(self.root)],
                              text=True,capture_output=True,timeout=5)
        self.assertEqual(result.returncode,code,result.stdout+result.stderr)
        return json.loads(result.stdout)


    def test_profile_drift(self):
        from macbench.planner import profile, doctor
        self.assertFalse(profile('sample-good',{'temperature':'1'})['ready'])
        self.assertIn('settings',doctor('reader',{'temperature':'1'})['blockers'])
        self.assertEqual(self.cmd('doctor','--target','reader')['data']['blockers'],[])
        for name,n in [('sample-good',1),('sample-broken',0)]:
            self.assertTrue(self.cmd('profiles','show',name)['data']['ready'])
            r=self.cmd('run','--profile',name,'--task','order','--offline','--request-id',name)
            self.assertEqual(r['data']['accepted'],n)

    def test_independent_peers(self):
        from macbench.planner import readiness
        plan=dict(slots=[dict(key=x,timeout_ms=30000,exclusion=None,profile={'id':x,'ready':True})
                         for x in ['a','b','c']])
        q=dict(a='pass',b='timeout',c='pass')
        self.assertEqual(readiness(plan,q),[None,'timeout',None])
        self.assertEqual(readiness(plan,q,shared='power'),['power']*3)
        self.assertEqual(readiness(plan,q,window=30),[None,'timeout','window'])
        for name in ('qwen','dory','glimmer-1.5','qwen-code'):
            r=self.cmd('plan','--profile',name,'--task','watchlist')
            self.assertTrue(r['data']['blockers'][0])

    def pair(self):
        path=self.root/'pair.json'
        path.write_text(json.dumps(dict(schema_version=1,factor='model',dependent_settings=[],
             slots=[dict(key=k,profile='sample-'+k,task='order',repetitions=2) for k in ('good','broken')],
             exclusions=[dict(key='broken',repetition=2,reason='Example of a planned exclusion')])))
        return path

    def test_matrix_contract(self):
        from macbench.planner import validate_frozen
        from macbench.protocol import Problem
        p=self.pair()
        original=self.cmd('plan','--matrix',str(p))['data']
        plan=original['plan']
        self.assertEqual(len(plan['slots']),4)
        self.assertTrue(plan['slots'][-1]['exclusion'])
        raw=json.loads(p.read_text())
        moved=self.root/'moved.json'
        moved.write_text(json.dumps(raw,sort_keys=True))
        self.assertEqual(original,self.cmd('plan','--matrix',str(moved))['data'])
        plan['slots'][0]['profile']['model']['revision']='2'
        with self.assertRaises(Problem):
            validate_frozen(plan,original['plan_digest'])
        for invalid in [dict(raw,extra=2),dict(raw,schema_version=True),dict(raw,slots=[]),
                        dict(raw,slots=[dict(raw['slots'][0],repetitions=0)]),
                        dict(raw,slots=[raw['slots'][0],dict(raw['slots'][1],profile='dory',task='repair')])]:
            moved.write_text(json.dumps(invalid))
            self.cmd('plan','--matrix',str(moved),code=2)
        raw['slots'].reverse()
        moved.write_text(json.dumps(raw))
        self.assertNotEqual(original['plan_digest'],self.cmd('plan','--matrix',str(moved))['data']['plan_digest'])

    def test_all_commands(self):
        import zipfile
        from macbench.proof import files,sha
        pair=str(self.pair())
        run=self.cmd('run','--matrix',pair,'--offline','--request-id','pair-001','--non-interactive')
        cid=run['campaign_id']
        self.assertEqual(run['data']['attempted'],3)
        self.assertEqual(self.cmd('status','--campaign',cid)['state'],'finished')
        self.assertEqual(self.cmd('inspect','--campaign',cid)['data']['planned'],4)
        compare=self.cmd('compare','--base',cid,'--base-key','good','--candidate',cid,
                         '--candidate-key','broken','--factor','model')
        self.assertEqual(compare['data']['matched'],1)
        rows=self.cmd('report','--campaign','latest')['data']['rows']
        self.assertEqual(len(rows),4)
        output=self.root/'result.md'
        self.cmd('report','--campaign',cid,'--out',str(output))
        self.cmd('report','--campaign',cid,'--out',str(output),code=4)
        archive=self.root/'report.zip'
        with zipfile.ZipFile(archive,'w') as z:
            for name,data in files(rows).items():
                z.writestr(name,data)
        self.cmd('verify','--bundle',str(archive),'--sha256',sha(archive.read_bytes()))
        self.cmd('verify','--bundle',str(archive),'--sha256','0'*64,code=6)
        self.assertEqual(self.cmd('release','status')['state'],'hold')
        self.cmd('recover','--campaign',cid,'--dry-run')
        self.cmd('pause','--campaign',cid,'--dry-run',code=4)
        self.cmd('resume','--campaign',cid,'--dry-run',code=4)
        self.cmd('cancel','--campaign',cid,'--dry-run',code=4)
        self.cmd('worker','serve','--dry-run')
        self.cmd('watcher','serve','--dry-run')
        self.assertIn('--ndjson',self.cmd('watch','--campaign',cid,code=2)['error']['message'])
        self.cmd('profiles','list')
        self.cmd('doctor','--target','operator')
        args=['--profile','dory','--task','watchlist']
        plan=self.cmd('plan',*args)['data']['plan_digest']
        self.cmd('run',*args,'--live','--plan-digest',plan,'--exclusive','--window','none','--request-id','x',code=5)
        folder=self.root/run['data']['slots'][0]['attempt_id']
        (folder/'result.json').unlink()
        self.cmd('report','--campaign',cid,code=6)
        result=self.cmd('report','--campaign',cid,'--diagnostic','--out',str(self.root/'missing.csv'))
        self.assertFalse(result['data']['verified'])

    def test_drift_at_dispatch_and_resume(self):
        from argparse import Namespace
        from macbench.planner import resolve
        from macbench.journal import Journal
        from macbench.protocol import Problem
        j=Journal(self.root)
        data=resolve(Namespace(matrix=str(self.pair()),profile=None,task=None))
        data['plan']['policy']['cache']='changed'
        c,_=j.create(data['plan'],'request')
        with self.assertRaises(Problem):
            j.execute(c['id'])
        j.control(c['id'],'pause','pause')
        with self.assertRaises(Problem):
            j.control(c['id'],'resume','resume')
        self.assertFalse(any('attempt_id' in s for s in j.read(c['id'])['slots']))

    def test_invalid_control_creates_no_home(self):
        self.cmd('pause','--campaign','missing','--request-id','x',code=3)
        self.assertFalse((self.root/'journal.db').exists())
