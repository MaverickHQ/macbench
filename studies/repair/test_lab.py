import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import challenge as c
import replay
import recall


class Lab(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.spec=c.plan("candidate","rev1",2,"mac32","local-1")

    def test_controls(self):
        good=["year if resume and year < end else start","(items+size-1)//size",
              "max(0, min(b,d)-max(a,c))"]
        for task,answer in zip(c.TASKS,good):
            self.assertEqual(c.grade(task,answer),"passed")
            self.assertEqual(c.grade(task,c.TASKS[task][1]),"incorrect")
            self.assertEqual(c.grade(task,"open('secret')"),"format")
            self.assertEqual(c.grade(task,"a.__class__"),"format")
            self.assertEqual(c.grade(task,"1"*2048),"format")

    def test_pair_and_no_retry(self):
        spec=self.spec
        c.save(self.root/"plan.json",spec)
        self.assertEqual(spec,c.load(self.root))
        for i,slot in enumerate(spec["slots"]):
            def send(port,model,task,plan):
                if slot["role"]=="challenger":
                    raise TimeoutError()
                return dict(status="passed")
            c.run_one(self.root,spec,i,8000,send)
        with self.assertRaises(FileExistsError):
            c.run_one(self.root,spec,0,8000,send)
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            c.report(spec,c.results(self.root,spec))
        self.assertIn("'reference': 6",output.getvalue())
        self.assertIn("timeout",output.getvalue())
        self.assertEqual(spec["slots"][0]["role"],spec["slots"][7]["role"])
        with self.assertRaises(ValueError):
            c.results(self.root,c.plan("other","rev1",2,"mac32","local-1"))

    def test_interrupted(self):
        c.save(self.root/"000.start",{})
        with self.assertRaises(FileExistsError):
            c.run_one(self.root,self.spec,0,8000,lambda *args:self.fail("Unexpected call"))

    def test_local_client(self):
        with patch.object(c.http.client,"HTTPConnection") as connect:
            reply=connect.return_value.getresponse.return_value
            reply.status=200
            for model,reason,outcome in (("x","stop","passed"),("y","stop","identity_mismatch"),
                                         ("x","length","output_limit")):
                reply.read.return_value=json.dumps(dict(model=model,choices=[
                    dict(finish_reason=reason,message=dict(content="(items+size-1)//size"))])).encode()
                self.assertEqual(c.request(8000,"x","pages",self.spec)["status"],outcome)
            self.assertEqual(connect.call_args.args,("127.0.0.1",8000))
            reply.status=500
            self.assertEqual(c.request(8000,"x","pages",self.spec)["status"],"http_error")

    def test_recall(self):
        folder=self.root/"recall"
        recall.generate(folder,16384,630,180)
        self.assertFalse(recall.check(folder)["qualified"])
        for seed in (1,2,3):
            for name in ("cold","warm"):
                expected=recall.problem(seed,"other",630,name=="warm")[1]
                data=dict(status="completed",actual=12200,rendered=12200,elapsed_s=5,
                          cached=10240 if name=="warm" else 0,answer=json.dumps(expected))
                path=folder/f"{seed}-{name}.json"
                path.write_text(json.dumps(data))
        self.assertTrue(recall.check(folder)["qualified"])
        for field,val,error in (("answer","[","incorrect"),("actual",42,"length_mismatch"),
                                ("cached",0,"cache_mismatch"),("elapsed_s",181,"timeout")):
            path.write_text(json.dumps({**data,field:val}))
            self.assertEqual(recall.check(folder)["results"][-1]["status"],error)

    def test_replay(self):
        data=[replay.rows(k) for k in ("coding","levels","probes")]
        self.assertEqual(replay.render(*data),(replay.ROOT/"RESULTS.md").read_text())
        for index in range(3):
            with self.assertRaises(ValueError):
                replay.render(*(a+a[:1] if i==index else a for i,a in enumerate(data)))
        data[2][-1]["cached"]="0"
        with self.assertRaises(ValueError):
            replay.render(*data)


if __name__=="__main__":
    unittest.main()
