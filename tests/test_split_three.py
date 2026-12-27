import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from tools.split_three import Segment, abc, read, write


class Split(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        home = patch.dict("os.environ", MACBENCH_HOME=temp.name)
        home.start()
        self.addCleanup(home.stop)
        write(abc.base(3)/"plan.json", dict(plan=abc.signature(3,99,None,"matched-no-header")))

    def test_model_boundary(self):
        s = Segment("cascade")
        s.deadline = abc.time.monotonic() + abc.WINDOW
        done = set()
        s.pending = lambda m, stage="A", n=None: [] if (stage,m) in done else ["L3"]
        s.coding = Mock(side_effect=lambda stage,m,n: done.add((stage,m)))
        s.level = Mock(return_value={"status":"budget","rows":[]})
        s.preview()
        s.phases()
        s.progress("finished","done")
        self.assertEqual(read(s.root/"status.json")["status"], "paused")
        self.assertEqual(s.choices(), {"cascade":None})
        s.coding.assert_called_once_with("A","cascade",32768)
        self.assertEqual(s.level.call_count,1)
        self.assertEqual(s.level.call_args.args[0],"cascade")
        with self.assertRaises(ValueError):
            s.preview()

    def test_phase_boundary(self):
        s = Segment("A")
        done = {"glm"}
        s.pending = lambda m: [] if m in done else ["L3"]
        s.coding = Mock(side_effect=lambda stage,m,n: done.add(m))
        s.capacity = Mock()
        s.phases()
        self.assertEqual(done,set(abc.MODELS))
        self.assertEqual(s.coding.call_count,2)
        s.capacity.assert_not_called()
        with self.assertRaises(ValueError):
            Segment("B").preview()
