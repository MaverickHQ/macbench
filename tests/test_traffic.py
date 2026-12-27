import unittest
from unittest.mock import patch
from types import SimpleNamespace


class Traffic(unittest.TestCase):
    @patch('macbench.device.identity',return_value=('fixture','engine'))
    def test_crossing(self,_):
        from macbench.device import MacDevice
        from macbench.protocol import Problem
        def read(total=41,active=1,waiting=0,transition=None):
            d=object.__new__(MacDevice)
            d.base,d.requests,d.inflight,d.closing,d.owner=40,1,True,True,'fixture'
            d.transport_failed=False
            def status(timeout):
                if transition=='finish':
                    d.inflight=False
                if transition=='churn':
                    d.requests+=1
                return dict(total_requests=total,active_requests=active if calls.pop() else 0,
                            waiting_requests=waiting,models_loading=0,model_memory_used=4,loaded_models=[])
            calls=[False,False,True]
            d.engine=SimpleNamespace(status=status)
            return d.read(2)['foreign']
        self.assertEqual(read(transition='finish'),0)
        self.assertEqual(read(),0)
        self.assertEqual(read(40,0),0)
        for args in [(42,1),(39,1),(41,1,1),(41,2),(40,1)]:
            self.assertEqual(read(*args),1)
        with self.assertRaises(Problem):
            read(transition='churn')
