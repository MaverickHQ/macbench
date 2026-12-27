import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools.package import VERSION, build


class Candidate(unittest.TestCase):
    def test_isolated_wheels(self):
        for role in ('reader','operator'):
            with self.subTest(role=role),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                wheel=build(role,root/'one')
                self.assertIn('-'+VERSION+'-',wheel.name)
                self.assertEqual(wheel.read_bytes(),build(role,root/'two').read_bytes())
                with zipfile.ZipFile(wheel) as z:
                    info=f'{wheel.name.split("-py3-")[0]}.dist-info/'
                    metadata=z.read(info+'METADATA').decode().splitlines()
                    self.assertIn('License-Expression: MIT',metadata)
                    self.assertIn('License-File: LICENSE',metadata)
                    self.assertEqual(z.read(info+'licenses/LICENSE'),(Path(__file__).resolve().parents[1]/'LICENSE').read_bytes())
                    meta=json.loads(z.read('macbench/distribution.json'))
                    self.assertEqual((meta['role'],meta['version']),(role,VERSION))
                    self.assertIn('macbench/interactive/omlx.py',meta['files'])
                    self.assertEqual('macbench/device.py' in z.namelist(),role=='operator')
                    self.assertIn('macbench/study/checkpoints.json',meta['files'])
                    self.assertEqual('macbench/study/operator.py' in meta['files'],role=='operator')
                    z.extractall(root/'lib')
                def run(*args):
                    return subprocess.run([sys.executable,'-B','-m','macbench',*args],cwd=tmp,
                        env=dict(PATH='',HOME=tmp,PYTHONNOUSERSITE='1',PYTHONPATH=str(root/'lib')),
                        text=True,capture_output=True,timeout=5)
                self.assertEqual(run('--version').stdout.strip(),VERSION)
                preview=run('claude','glimmer','.','--offline')
                self.assertEqual(preview.returncode,0,preview.stderr)
                self.assertIn('Muse-Glimmer-1.5-30B-MLX-4bit',preview.stdout)
                planned=run('study','plan','--model','glm','--mode','untimed','--json')
                self.assertEqual(planned.returncode,0,planned.stderr)
                self.assertIsNone(json.loads(planned.stdout)['budget_s'])
                self.assertEqual(run('study','context','--model','glm').returncode,0)
                self.assertEqual(len(json.loads(run('study','paper','--json').stdout)),6)
                self.assertEqual(len(json.loads(run('study','paper','--mode','timed','--json').stdout)),3)
                report=run('study','report')
                self.assertEqual(report.returncode,0,report.stderr)
                self.assertIn('Highest completed input',report.stdout)
                answer=run('readiness','--json')
                self.assertEqual(answer.returncode,5)
                self.assertFalse(json.loads(answer.stdout)['data']['may_launch'])
                scope=json.loads(run('release','status','--json').stdout)['data']['release_scope']
                # Historical approval metadata refers to the original lab.
                self.assertEqual(scope['candidate']['version'],'1.2.0')
                self.assertFalse(scope['historical']['approved'])
                self.assertFalse(scope['candidate']['approved'])
                self.assertFalse(scope['may_launch'])
                self.assertFalse((root/'.macbench').exists())
