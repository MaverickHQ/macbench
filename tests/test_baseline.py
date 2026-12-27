import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
import test_pilot as fixture
from macbench.protocol import digest,Problem
from macbench.pilot import run_slot


class Final(unittest.TestCase):
    def test_nomination(self):
        for action in ('keep','remove','alter'):
            with self.subTest(action=action),tempfile.TemporaryDirectory() as tmp:
                base=fixture.Pilot()
                queue=base.make_pilot(tmp)
                device=fixture.FixtureDevice(base.inputs)
                device.calls=[dict(errors=0,usage=(480,0,90))]
                plan=json.loads(json.dumps(queue.plan))
                plan['slots'][0]['inputs']['version']='previous'
                raw=dict(started=True,terminal='timeout',elapsed=1200,residency='unloaded',
                         reuse=[[480,0]],cleanup='verified')
                data=dict(run='earlier',plan=plan,event=raw)
                path=Path(tmp)/'baseline.json'
                path.write_text(json.dumps(data))
                queue.nominate(path,digest(data),'harness')
                def attempt(ticket,poll):
                    if action=='remove':
                        path.unlink()
                    if action=='alter':
                        path.write_text('{}')
                    return dict(started=True,terminal='timeout',elapsed=1201)
                c=run_slot(queue,'demo',device,lambda poll:True,attempt,None,sleep=lambda _:None)
                self.assertEqual(c['baseline']['pin'],digest(data))
                r=c['report']
                self.assertEqual(c['cleanup'],'verified')
                expected='matched' if action=='keep' else 'no verified baseline'
                self.assertEqual(r['evidence']['comparison'],expected)
                self.assertEqual(next(csv.DictReader(io.StringIO(r['csv'])))['comparison'],expected)
                self.assertIn(expected,r['markdown'])
                if action=='keep':
                    self.assertEqual(r['evidence']['delta_elapsed'],1)
                self.assertIsNone(r['evidence'].get('delta_accepted'))
                with self.assertRaises(Problem):
                    base.make_pilot(tmp).submit('demo',base.inputs)
