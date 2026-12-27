import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def crash(folder,where):
    from test_pilot import Pilot,FixtureDevice
    from macbench.pilot import run_slot
    q=Pilot()
    queue=q.make_pilot(folder)
    device=FixtureDevice(q.inputs)
    def fault(tag):
        if tag==where:
            os._exit(79)
    def attempt(ticket,poll):
        (Path(folder)/'attempt').touch(exist_ok=False)
        poll()
        return dict(started=True,terminal='timeout',elapsed=1200)
    def unload(*args):
        (Path(folder)/'unload').touch(exist_ok=False)
        return FixtureDevice.unload(device,*args)
    device.unload=unload
    run_slot(queue,'id',device,lambda poll:True,attempt,lambda event:event,
             fault=fault,sleep=lambda _:None)


class Crash(unittest.TestCase):
    def test_pilot_crash_matrix(self):
        from macbench.pilot import restart_status
        from macbench.journal import Journal
        from macbench.host import Coordinator
        for step in ('before_consumption','after_consumption','after_queue','before_reserve','after_reserve',
                     'before_handoff','after_handoff','before_intent','after_intent','before_send',
                     'after_send','after_ack','before_receipt','after_receipt','before_release','after_release'):
            with self.subTest(step=step), tempfile.TemporaryDirectory() as d:
                proc=subprocess.run([sys.executable,'-B','-c',
                    "import sys;sys.path.insert(0,'tests');from test_pilot_crash import crash;crash(*sys.argv[1:])",
                    d,step],timeout=8)
                self.assertEqual(proc.returncode,79)
                host=Coordinator('http://127.0.0.1:8000',Path(d)/'endpoint')
                def resume():
                    return restart_status(Journal(Path(d)/'jobs'),host,'unique')
                state=resume()
                self.assertEqual(state,resume())
                self.assertFalse(state['may_dispatch'])
                self.assertEqual(state['spent'],step!='before_consumption')
                self.assertEqual(state['verified'],step=='after_release')
                self.assertEqual((Path(d)/'unload').exists(),step in
                    ('after_send','after_ack','before_receipt','after_receipt','before_release','after_release'))
