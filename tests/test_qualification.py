import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from macbench.protocol import Problem
from macbench.engine import CASCADE
from macbench.transport import payload, ROUTE


class Probe(unittest.TestCase):
    def test_labels(self):
        for change,label in [({'model':'secret'},'model-id'),({'tools':[{'type':'shell'}]},'tool-policy')]:
            with self.assertRaises(Problem) as error:
                payload(dict({'model':CASCADE,'messages':[]},**change))
            self.assertEqual(error.exception.message,label)

    def test_exact(self):
        from macbench.device import MacDevice
        from macbench.proof import sha
        for fault in ('ok','input','trailing','extra','client','route','timeout','exit'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                d=object.__new__(MacDevice)
                d.folder=Path(tmp)
                d.exe=Path(sys.executable).resolve()
                d.inputs=dict(binary=sha(d.exe.read_bytes()),version='2.6.6')
                d.version='other' if fault=='client' else '2.6.6'
                d.validate_binary=lambda:None
                d.relay='http://127.0.0.1:9999'
                d.calls=[dict(model=CASCADE,route='/' if fault=='route' else ROUTE,http=200,errors=0)]
                def session(device,home,work,*args):
                    token=(work/'input.txt').read_bytes()
                    (work/'answer.txt').write_bytes(token+(b' ' if fault=='trailing' else b''))
                    if fault=='input':
                        (work/'input.txt').write_bytes(b'wrong')
                    if fault=='extra':
                        (work/'extra').touch()
                    return dict(terminal=fault if fault in ('timeout','exit') else 'submitted')
                with patch('macbench.device.tool_session',session):
                    if fault=='ok':
                        self.assertTrue(d.qualify(lambda:None))
                    else:
                        with self.assertRaises(Problem) as exc:
                            d.qualify(lambda:None)
                        self.assertIsNotNone(exc.exception.message)
