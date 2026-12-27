import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / 'new home'

    def call(self, *args, script=False):
        command = ['-c', 'from macbench.cli import main;raise SystemExit(main())'] if script else ['-m', 'macbench']
        return subprocess.run([sys.executable, '-B', *command, *args],
                              env=dict(os.environ, MACBENCH_HOME=str(self.home), PYTHONPATH=str(ROOT)),
                              cwd=self.home.parent, capture_output=True, text=True, timeout=10)

    def test_idle_cli(self):
        for flags in (['--version'], ['--help'], ['status'], ['status', '--json']):
            one = self.call(*flags)
            self.assertEqual(one.returncode, 0, one.stderr)
            self.assertEqual(self.call(*flags, script=True).stdout, one.stdout)
        obj = json.loads(one.stdout)
        self.assertEqual(obj['state'], 'idle')
        self.assertEqual(obj['schema_version'], 1)
        self.assertIsNone(obj['campaign_id'])
        self.assertFalse(self.home.exists())

    def test_machine_errors(self):
        for args, code in [(['bad', '/synthetic/token'], 2), (['status','--campaign','absent'],3),
                           (['run','--live','--profile','sample-good','--task','order','--dry-run'],2),
                           (['watch','--campaign','x'],2)]:
            r = self.call('--json', *args)
            self.assertEqual(r.returncode, code)
            self.assertEqual(json.loads(r.stdout)['code'], code)
            self.assertNotIn('token', r.stdout + r.stderr)
            self.assertNotIn('\\x1b', r.stdout)
        r = self.call('run','--offline','--profile','sample-good','--task','order','--dry-run','--json')
        self.assertTrue(json.loads(r.stdout)['data']['dry_run'])
        self.assertFalse(self.home.exists())
        from macbench.cli import failure
        for code in (2,3,4,5,6,7,8,130):
            self.assertEqual(failure('run',code)['code'],code)

    def test_request_replay(self):
        args = ['run','--profile','sample-good','--task','order','--offline','--request-id','r1','--json']
        first = json.loads(self.call(*args).stdout)
        self.assertEqual(first['state'], 'finished')
        self.assertEqual(first, json.loads(self.call(*args).stdout))
        cid = first['campaign_id']
        self.assertEqual(first['data']['accepted'], 1)
        self.assertEqual(json.loads(self.call('status','--request-id','r1','--json').stdout)['campaign_id'],cid)
        args[2] = 'sample-broken'
        self.assertEqual(self.call(*args).returncode,4)
        args[2],args[-2]='sample-good','r2'
        second = json.loads(self.call(*args).stdout)
        self.assertNotEqual(cid,second['campaign_id'])
        self.assertNotEqual(first['data']['slots'][0]['attempt_id'], second['data']['slots'][0]['attempt_id'])

    def test_crash_matrix(self):
        from macbench.journal import Journal, simple
        for point in ('before_reserve','after_reserve','before_sync','after_sync',
                      'before_receipt','after_receipt','before_event','after_event','after_commit'):
            with self.subTest(point=point):
                def crash(step):
                    if step == point:
                        raise InterruptedError()
                j = Journal(self.home)
                c,_ = j.create(simple('sample-good'),point)
                cid=c['id']
                with self.assertRaises(InterruptedError):
                    j.execute(cid, fault=crash)
                before = j.read(cid)
                j.recover(cid)
                self.assertEqual(j.read(cid),before)
                for _ in range(2):
                    j = Journal(self.home)
                    result = j.recover(cid, 'recover-'+point)
                self.assertEqual(result['slots'][0].get('attempt_id'),before['slots'][0].get('attempt_id'))
                if point in ('after_receipt','before_event','after_event','after_commit'):
                    self.assertEqual(result['slots'][0]['outcome'],'accepted')
                elif point != 'before_reserve':
                    self.assertEqual(result['state'],'interrupted')
                self.assertGreaterEqual(result['sequence'],before['sequence'])

    def test_pause_cancel_resume(self):
        from macbench.journal import Journal, simple
        from macbench.protocol import Problem
        j = Journal(self.home)
        with j.lock('worker'):
            r=self.call('worker','serve','--home',str(self.home),'--json')
            self.assertEqual(r.returncode,4)
        for action, final in [('pause','paused'), ('cancel','stopped')]:
            plan=simple('sample-good')
            plan['slots'].append(dict(plan['slots'][0],repetition=2))
            c,_=j.create(plan,action)
            cid=c['id']
            def control(step):
                if step=='after_reserve':
                    j.control(cid,action,action+'1')
                    with self.assertRaises(Problem):
                        j.recover(cid,'recover')
            result=j.execute(cid,control)
            self.assertEqual(result['state'],final)
            self.assertNotIn('attempt_id',result['slots'][1])
            if action=='pause':
                j.control(cid,'resume','resume')
                result=j.execute(cid)
                self.assertEqual(result['state'],'finished')
                self.assertEqual(result['slots'][1]['outcome'],'accepted')
            else:
                self.assertEqual(result['slots'][1]['reason'],'cancelled')
            self.assertEqual(Journal(self.home).read(cid),result)
