import json
import tempfile
import unittest
import test_pilot as fixture
from macbench.pilot import run_slot
from macbench.protocol import Problem


def simulate(cause,folder,cleanup=True):
    base=fixture.Pilot()
    queue=base.make_pilot(folder)
    io=fixture.FixtureDevice(base.inputs)
    if not cleanup:
        io.unload=lambda *_:False
    def qualify(poll):
        if cause=='heartbeat':
            io.state['watcher']=False
            poll()
        if cause=='cancelled':
            raise KeyboardInterrupt()
        if cause=='model-id':
            io.note_failure('model-id','relay')
        raise Problem(5,cause if cause!='model-id' else 'client-exit')
    def forbidden(*_):
        raise AssertionError()
    return run_slot(queue,'case',io,qualify,forbidden,forbidden,sleep=lambda _:None)


class Diagnosis(unittest.TestCase):
    def test_interruptions(self):
        for cause in ('heartbeat','model-id','cancelled','deadline','client-exit','/synthetic/redaction-case'):
            with self.subTest(cause=cause), tempfile.TemporaryDirectory() as d:
                c=simulate(cause,d,cause!='model-id')
                note=c['observation']['diagnosis']
                self.assertEqual(note['cause'],'unknown' if cause.startswith('/') else cause)
                self.assertEqual(note['phase'],'qualification')
                self.assertGreaterEqual(note['offset_ms'],0)
                self.assertEqual(c['report']['attempted'],0)
                self.assertNotIn('/synthetic/redaction-case',json.dumps(c['observation']))
                self.assertEqual(c['cleanup'],'uncertain' if cause=='model-id' else 'verified')
