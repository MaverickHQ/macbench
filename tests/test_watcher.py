import json
from pathlib import Path
import tempfile
import unittest


class Status(unittest.TestCase):

    def test_watcher_loss(self):
        from macbench.journal import Journal,simple
        from macbench.signals import watcher_tick
        import subprocess,sys
        with tempfile.TemporaryDirectory() as tmp:
            j=Journal(tmp)
            c,_=j.create(simple('sample-good'),'req')
            child=subprocess.Popen([sys.executable,'-c','pass'])
            child.wait(timeout=4)
            j.register(c['id'],child.pid)
            sent=[]
            watcher_tick(j,sent.append)
            watcher_tick(Journal(tmp),sent.append)
            self.assertEqual(len(sent),1)
            self.assertEqual(sent[0]['event_type'],'worker_lost')
            self.assertEqual(j.read(c['id'])['state'],'inspection_required')
            self.assertEqual(len(list((j.root/'notifications').glob('*.json'))),1)
            self.assertEqual(j.execute(c['id'])['state'],'inspection_required')
