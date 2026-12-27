"""ABC rehearsal using temporary evidence, synthetic responses and no model operations."""
import base64
import contextlib
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from macbench.study.records import campaign, read, review, update, write
from tools.abcbench import bench, probes, status


class Capacity(unittest.TestCase):
    def test_pair_and_scorer(self):
        p,a=probes.problem(1,"test",650,False)
        q,b=probes.problem(1,"test",650,True)
        self.assertEqual(p.split("Return four")[0],q.split("Return four")[0])
        self.assertEqual(a[:3],b[:3])
        self.assertNotEqual(a[3],b[3])
        self.assertEqual(sum(probes.scores(json.dumps(a),a)),4)
        self.assertEqual(sum(probes.scores(json.dumps(a),b)),3)
        self.assertFalse(any(probes.scores("wrong",a)))
        self.assertEqual(p.count("CORE "),4)
        self.assertNotEqual(probes.problem(2,"test",650,False)[1],a)

    def test_sizing(self):
        for n in probes.LEVELS:
            target=n-4096
            _,sizes=probes.fit(target,lambda count,warm:count*17+130+int(warm))
            self.assertTrue(all(.99*target<=v<=target for v in sizes))
        with self.assertRaises(ValueError):
            probes.fit(12288,lambda count,warm:1)

    def test_live_response_contract(self):
        answer=["one","two","three","four"]
        content=json.dumps(answer)
        frame=b"data: "+json.dumps(dict(choices=[dict(delta=dict(content=content))])).encode()
        metric=dict(input=12200,cached=0,output=23)
        def relay(message,send,job):
            job["requests"].append(metric)
            send(dict(chunk=base64.b64encode(frame)))
        lab=NS(model="x",p={"model":"glm"},route=lambda *a:contextlib.nullcontext(),
               capture=NS(text=content),c=NS(b=NS(relay=relay)))
        machine=NS(device=NS(start_swap=0),samples=[],poll=lambda:dict(memory=1,resident=1,swap=0))
        def check(warm=False):
            return probes.probe(lab,machine,"prompt",answer,12200,warm)
        with patch.object(probes.signal,"alarm") as alarm:
            probes.probe(lab,machine,"prompt",answer,12200,False,limit=90)
            self.assertEqual([c.args for c in alarm.call_args_list],[(90,),(0,)])
        result=check()
        self.assertEqual(result["status"],"passed")
        self.assertIn("first_visible_s",result)
        self.assertEqual(check(True)["status"],"cache_mismatch")
        metric["cached"]=12000
        self.assertEqual(check(True)["status"],"passed")
        self.assertEqual(check()["status"],"cache_mismatch")
        metric["cached"]=None
        self.assertEqual(check()["status"],"unknown_cache")
        metric["input"]=12000
        self.assertEqual(check()["status"],"length_mismatch")
        lab.c.b.relay=Mock(side_effect=RuntimeError("oMLX HTTP 400 · memory guard"))
        self.assertEqual(check()["status"],"memory_guard")
        lab.c.b.relay=Mock(side_effect=RuntimeError("Wrong model"))
        with self.assertRaises(RuntimeError):
            check()


class BenchRehearsal(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        def apply_patch(p):
            self.addCleanup(p.stop)
            return p.start()
        apply_patch(patch.dict(os.environ,MACBENCH_HOME=tmp.name))
        self.suite=bench.Bench(1,99)
        self.calls=[]
        self.open=None
        self.stop=False
        self.lab=Mock()
        self.lab.c.resources.acquire.return_value=contextlib.nullcontext()
        self.lab.c.STATE=Path(tmp.name)
        self.lab.c.VERSIONS={}
        self.suite.preflight=Mock()
        def ready(p,folder):
            lab=NS(p=p,c=self.lab.c)
            machine=NS(device=NS(authorized_until=float("inf"),failure=None,inflight=False))
            @contextlib.contextmanager
            def session(root):
                self.assertIsNone(self.open)
                self.open=p["model"]
                self.calls.append((self.open,p["context"],p.get("experiment")))
                write(root/"session.json",dict(cleanup="pending"))
                try:
                    yield
                finally:
                    write(root/"session.json",dict(cleanup="uncertain" if self.stop else "verified"))
                    self.open=None
            machine.session=session
            return lab,machine
        self.suite.ready=ready
        self.suite.check_room=lambda m:22*2**30
        def code(root,lab,machine,tasks):
            for t in tasks:
                fields=dict(prompt_hash="a"*64,fixture_hash="b"*64,protocol_hash=self.suite.binding)
                if t["slot"]=="L2":
                    answer=root/"L2"/"answer.txt"
                    answer.parent.mkdir(exist_ok=True)
                    answer.write_text("Test analysis")
                    fields["submission_hash"]=bench.sha(answer)
                update(root,t,"review" if t["slot"]=="L2" else "accepted",**fields)
        def result(lab,machine,prompt,expected,count,warm,limit):
            return dict(actual=count,rendered=count,condition="warm" if warm else "cold",
                        checks=[True]*4,elapsed_s=2,cached=count-32 if warm else 0,status="passed")
        apply_patch(patch.object(bench,"connect_lab",return_value=self.lab))
        apply_patch(patch.object(bench,"sequence",side_effect=code))
        apply_patch(patch.object(bench,"tokenize",side_effect=lambda l,x:len(x.splitlines())*18))
        self.probe=apply_patch(patch.object(bench,"probe",side_effect=result))
        self.confirm=apply_patch(patch("builtins.input",side_effect=lambda s:s.split("Type ")[1].split(" or")[0]))
        apply_patch(patch.object(bench.sys.stdin,"isatty",return_value=True))
        apply_patch(patch.object(bench.sys.stdout,"isatty",return_value=True))

    def test_all_phases_review_and_export(self):
        self.suite.start()
        self.confirm.assert_called_once()
        self.assertIsNone(self.open)
        root=self.suite.root
        self.assertEqual(read(root/"status.json")["status"],"finished")
        choices=read(root/"choices.json")
        self.assertEqual(choices["glm"],16384)
        self.assertTrue(all(c.kwargs["limit"]==180 for c in self.probe.call_args_list))
        self.assertEqual(bench.signature(1),self.suite.plan)
        with self.assertRaises(ValueError):
            bench.Bench(1,360)
        data=read(root/"B"/"glm"/"16384"/"level.json")
        levels={"16384":data,"24576":{"status":"time_budget","rows":[]}}
        self.assertEqual(bench.selected(levels,180),16384)
        data["rows"][0]["elapsed_s"]=181
        with self.assertRaises(ValueError):
            bench.selected(levels,180)
        self.assertEqual(bench.selected(levels,600),16384)
        self.assertGreaterEqual(choices["cascade"],32768)
        self.assertEqual([x[0] for x in self.calls[:3]],list(bench.MODELS))
        self.assertTrue(all(x[2]=="C" for x in self.calls[-3:]))
        self.assertIn("C glm 16384",status.describe(1))
        target=root/"export"
        with self.assertRaises(ValueError):
            status.freeze(1,target)
        self.assertFalse(target.exists())
        for stage,p in status.plans(root,1):
            review(campaign(p),p["tasks"][1],[2,1,1,2,1])
        status.freeze(1,target)
        self.assertTrue((target/"B.csv").is_file())
        for stage in ("A","C"):
            self.assertEqual(read(target/stage/"manifest.json")["rows"],9)
        self.assertNotEqual(campaign(bench.lite("glm")),campaign(bench.lite("glm",stage="C")))
        calls=len(self.calls)
        with self.assertRaises(ValueError):
            self.suite.start()
        self.assertEqual(len(self.calls),calls)

    def test_reuse_preserves_a_and_restarts_b(self):
        self.suite.start()
        prior=self.suite.root
        source=(prior/"B"/"glm"/"16384"/"level.json").read_bytes()
        self.calls.clear()
        self.probe.reset_mock()
        fresh=bench.Bench(2,99,1)
        fresh.ready=self.suite.ready
        fresh.check_room=self.suite.check_room
        fresh.preflight=Mock()
        self.suite=fresh
        fresh.start()
        self.assertTrue(self.probe.called)
        self.assertEqual(set(c[2] for c in self.calls if c[2]),{"C"})
        self.assertEqual(source,(prior/"B"/"glm"/"16384"/"level.json").read_bytes())
        self.assertEqual([p["repeat"] for stage,p in status.plans(fresh.root,2)],[1,1,1,2,2,2])
        self.assertEqual(bench.signature(2),fresh.plan)
        for stage,p in status.plans(fresh.root,2):
            review(campaign(p),p["tasks"][1],[2,1,1,2,1])
        status.freeze(2,fresh.root/"export")
        self.assertIn("Reusing original A from repeat 1",status.describe(2))
        self.assertEqual(read(fresh.root/"export"/"manifest.json")["plan"]["plan"]["probe_s"],180)
        (campaign(bench.lite("glm"))/"L2"/"answer.txt").write_text("altered")
        with self.assertRaises(ValueError):
            bench.Bench(2)

    def test_matched_profile_propagates_to_a_and_c(self):
        fresh=bench.Bench(3,99,profile="matched-no-header")
        fresh.ready=self.suite.ready
        fresh.check_room=self.suite.check_room
        fresh.preflight=Mock()
        self.suite=fresh
        fresh.start()
        choices=read(fresh.root/"choices.json")
        for stage,p in status.plans(fresh.root,3):
            self.assertEqual(p["claude_profile"],"matched-no-header")
            self.assertEqual(p["context"],32768 if stage=="A" else choices[p["model"]])
            self.assertEqual(read(campaign(p)/"plan.json"),p)
            self.assertEqual(p["output"],4096)
        self.assertEqual(bench.signature(3),fresh.plan)
        self.assertIn("matched-no-header",status.describe(3))
        for c in self.probe.call_args_list:
            self.assertNotIn("claude_profile",c.args[0].p)

    def test_default_budget(self):
        original=bench.Bench(2)
        self.assertEqual(original.plan["b_minutes"],360)
        self.assertEqual(original.plan["capacity_s"],7200)
        self.assertEqual(original.limit,600)

    def test_budget_resume(self):
        self.suite.deadline=50000
        with patch.object(bench.time,"monotonic",side_effect=[100,200,300,350]):
            with self.suite.capacity_clock("glm"):
                self.assertEqual(self.suite.capacity_end,2080)
            with self.suite.capacity_clock("glm"):
                self.assertEqual(self.suite.capacity_end,2180)
        self.assertEqual(read(self.suite.root/"B"/"timing.json")["glm"],150)

    def test_no_work_after_budget(self):
        self.suite.capacity_end=0
        for _ in range(2):
            data=self.suite.level("glm",16384,self.suite.root/"B"/"glm"/"16384")
            self.assertEqual(data["status"],"time_budget")
        self.assertEqual(self.calls,[])
        self.probe.assert_not_called()

    def test_slow_tokenization_reserves_cleanup(self):
        self.suite.deadline=50000
        self.suite.capacity_end=1980
        with patch.object(bench.time,"monotonic",side_effect=[0,0,0,0,0,1531]):
            data=self.suite.level("glm",16384,self.suite.root/"B"/"glm"/"16384")
        self.assertEqual(data["status"],"time_budget")
        self.assertIsNone(self.open)
        self.probe.assert_not_called()

    def test_request_timeout_report(self):
        self.probe.side_effect=None
        self.probe.return_value=dict(status="timeout",elapsed_s=180)
        self.suite.start()
        self.assertIn("16384 timeout",status.describe(1))
        self.assertFalse(any(x[2]=="C" for x in self.calls))

    def test_no_approval_no_session(self):
        self.confirm.side_effect=None
        self.confirm.return_value=""
        self.suite.start()
        self.assertEqual(self.calls,[])

    def test_preflight_never_starts(self):
        self.suite.start(check_only=True)
        self.confirm.assert_not_called()
        self.assertEqual(self.calls,[])

    def test_cleanup_failure_stops_rotation(self):
        self.stop=True
        with self.assertRaises(ValueError):
            self.suite.start()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(read(self.suite.root/"status.json")["status"],"hold")

    def test_no_unqualified_c(self):
        self.probe.side_effect=None
        self.probe.return_value=dict(status="memory_guard",elapsed_s=3)
        self.suite.start()
        self.assertEqual(self.probe.call_count,3)
        self.assertEqual(set(read(self.suite.root/"choices.json").values()),{None})
        self.assertFalse(any(x[2]=="C" for x in self.calls))

    def test_no_retry_of_interrupted_probe(self):
        self.probe.side_effect=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.suite.start()
        self.assertIsNone(self.open)
        with self.assertRaises(ValueError):
            self.suite.start()
        self.probe.assert_called_once()

    def test_reject_fabricated_pass(self):
        with self.assertRaises(ValueError):
            bench.selected({"16384":dict(status="passed",rows=[])})
