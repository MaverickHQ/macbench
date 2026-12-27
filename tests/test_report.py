import tempfile
import unittest
from pathlib import Path
from test_diagnosis import simulate
from macbench.cli import dispatch,arguments


class Projection(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            c=simulate('model-id',d,False)
            out=Path(d)/'result.md'
            reply=dispatch(arguments(['report','--diagnostic','--out',str(out),'--campaign',c['id'],
                                      '--json','--home',str(Path(d)/'jobs')]))
            data=reply['data']
            self.assertEqual(data['attempted'],0)
            self.assertEqual(data['evidence']['cause'],'model-id')
            self.assertEqual(data['evidence']['cleanup'],'uncertain')
            self.assertIn('qualification',out.read_text())
            self.assertEqual(data['evidence']['comparison'],'no verified baseline')
