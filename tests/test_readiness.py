import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Readiness(unittest.TestCase):
    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)/'absent'
            def run(*flags):
                proc=subprocess.run([sys.executable,'-B','-m','macbench','readiness','--home',str(home),*flags],
                                    text=True,capture_output=True)
                self.assertEqual(proc.returncode,5,proc.stdout)
                return proc.stdout
            result=json.loads(run('--json'))
            self.assertEqual(result['state'],'hold')
            self.assertEqual(len(result['data']['pairings']),4)
            self.assertFalse(result['data']['may_launch'])
            self.assertEqual(result['data']['model_calls'],0)
            text=run()
            for part in [result['next_action'],'Qwen Code','Dory','Meta Glimmer','OpenCode','offline']:
                self.assertIn(part,text)
            self.assertFalse(home.exists())

    def test_decision(self):
        from macbench.readiness import guidance
        actions={guidance(key) for key in ('declined','partial','expired','revoked','changed','spent','unverifiable')}
        self.assertEqual(len(actions),7)
        self.assertIn('never retry',guidance('spent'))
        self.assertEqual(guidance('secret'),guidance('unverifiable'))
