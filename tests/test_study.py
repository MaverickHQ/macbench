"""Portable study tests. Nothing here opens a client or an oMLX connection."""
import contextlib
import csv
import io
import json
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import Mock, patch

from macbench.study import plan, digest, PROFILES, MODES
from macbench.study.bridge import instructions, signals
from macbench.study.context import estimate, MILLION, GIB, CATALOG
from macbench.study.cli import main
from macbench.study.records import campaign, row, update, review, write, export, read
from macbench.study.operator import attempt, sequence, remaining, rejected_tokens, review_material
from macbench.study.machine import Machine


class Planning(unittest.TestCase):
    def test_profiles(self):
        keys = set()
        for name,n,minutes,docker in zip(PROFILES,[3,6,6,12,24],[33,105,150,240,510],
                                         [False,True,False,True,True]):
            for model in CATALOG:
                for mode in MODES:
                    p = plan(name,mode,model)
                    self.assertEqual((n,minutes*60,docker),(len(p["tasks"]),p["reference_s"],p["docker"]))
                    self.assertTrue(all((t["limit_s"] is None)==(mode=="untimed") for t in p["tasks"]))
                    keys.add(campaign(p))
        self.assertEqual(len(keys),30)

    def test_budget(self):
        p = plan("lite","timed","glm",budget=30)
        self.assertEqual(sum(t["limit_s"] for t in p["tasks"]),1800)
        self.assertEqual(p["reference_s"],1980)
        for bad in [0,-5,601]:
            with self.assertRaises(ValueError):
                plan("lite","timed","glm",budget=bad)
        with self.assertRaises(ValueError):
            plan("lite","untimed","glm",budget=30)
        self.assertNotEqual(campaign(p),campaign(plan("lite","timed","glm",budget=30,repeat=2)))

    def test_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main(["plan","--model","glm","--mode","untimed","--json"])
        self.assertIsNone(json.loads(out.getvalue())["budget_s"])

    def test_context(self):
        self.assertEqual(estimate("glm",MILLION)["status"],"outside_declared_limits")
        self.assertEqual(estimate("glm",128001)["status"],"outside_declared_limits")
        self.assertEqual(estimate("glm",32768)["cache_bytes"],47*576*2*32768)
        self.assertEqual(estimate("cascade",MILLION)["cache_bytes"],6*GIB)
        self.assertEqual(estimate("glimmer",MILLION,28*GIB)["status"],"insufficient_budget")
        self.assertEqual(estimate("glimmer",MILLION)["cache_bytes"],(13*MILLION+39*2048)*1024)
        self.assertEqual(estimate("cascade",MILLION,30*GIB)["status"],"unmeasured")

    def test_deadline_language(self):
        self.assertEqual(instructions("Repair. You have 20 minutes."),"Repair.")


class Rehearsal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p = plan("lite","timed","glm")
        self.tasks = self.p["tasks"]
        self.machine = NS(poll=Mock(),samples=[],load_s=2,
                          device=NS(failure=None,authorized_until=float("inf"),start_swap=0))
        self.lab = Mock(p=self.p,model="GLM",c=NS(VERSIONS={}))
        self.lab.prepare.side_effect = lambda folder,t: (dict(requests=[],agent="claude",
            prompt_hash="a"*64,fixture_hash="b"*64,timeout=t["limit_s"] or 0),())
        self.lab.seal.return_value = "e"*64
        write(self.root/"plan.json",self.p)

    def test_timed_gate_stops(self):
        self.lab.run.side_effect=TimeoutError("Agent time limit")
        sequence(self.root,self.lab,self.machine,self.tasks)
        self.assertEqual([row(self.root,t)["status"] for t in self.tasks],["timeout","blocked","blocked"])
        self.assertEqual(self.lab.run.call_count,1)
        self.assertEqual(remaining(self.root,self.p),[])

    def test_interrupted_qualification_blocks_dependents(self):
        self.lab.run.side_effect=KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            sequence(self.root,self.lab,self.machine,self.tasks)
        self.assertEqual([row(self.root,t)["status"] for t in self.tasks],
                         ["cancelled","blocked","blocked"])
        with self.assertRaises(ValueError):
            export(self.root,self.p,self.root/"results.csv")

    def test_unstarted_qualification_remains_pending(self):
        self.lab.prepare.side_effect=RuntimeError("staging failed")
        with self.assertRaises(RuntimeError):
            sequence(self.root,self.lab,self.machine,self.tasks)
        self.assertEqual(remaining(self.root,self.p),self.tasks)

    def test_untimed_crosses_deadline(self):
        t = plan("lite","untimed","glm")["tasks"][0]
        def long_task(folder,job,setup,device):
            self.assertEqual(job["timeout"],0)
            job["elapsed"]=230
        self.lab.run.side_effect=long_task
        self.assertEqual(attempt(self.root,self.lab,self.machine,t),"accepted")

    def test_handoff_past_limit(self):
        self.lab.run.side_effect=lambda folder,job,*args: job.update(elapsed=181)
        self.assertEqual(attempt(self.root,self.lab,self.machine,self.tasks[0]),"timeout")
        self.lab.seal.assert_not_called()

    def test_safety_stops_untimed(self):
        self.machine.device.failure="pressure"
        self.lab.run.side_effect=KeyboardInterrupt
        t = plan("lite","untimed","glm")["tasks"][0]
        with self.assertRaises(KeyboardInterrupt):
            attempt(self.root,self.lab,self.machine,t)
        self.assertEqual(row(self.root,t)["status"],"safety_stop")

    def test_context_error_separate(self):
        self.lab.run.side_effect=RuntimeError("HTTP 400")
        with patch("macbench.study.operator.rejection",return_value={"rejected_input":38443}):
            self.assertEqual(attempt(self.root,self.lab,self.machine,self.tasks[1]),"context_limit")
        self.assertEqual(row(self.root,self.tasks[1])["rejected_input"],38443)

    def test_rejection_attribution(self):
        log=self.root/"log"
        stamp="2026-01-01T12:11:35"
        line="2026-01-01 12:11:35,000 POST /v1/messages → 400: Prompt is too long: 38443 tokens > 32768 maximum context\n"
        job=dict(requests=[dict(http=400,endpoint="/v1/messages")])
        log.write_text(line)
        self.assertEqual(rejected_tokens(job,stamp,stamp,log),38443)
        log.write_text(line+line)
        self.assertIsNone(rejected_tokens(job,stamp,stamp,log))

    def test_evidence(self):
        e=dict(kind="claude_tool",record=dict(type="tool_use",name="Read",input={"path":"private"}))
        (self.root/"events.jsonl").write_text((json.dumps(e)+"\n")*2)
        m=signals(self.root,dict(agent="claude",requests=[dict(input=1000,output=100,terminal=True,http=200)]))
        self.assertEqual((m["peak_input"],m["duplicate_reads"]),(1000,1))
        self.assertNotIn("private",str(m))

    def test_export_no_secrets(self):
        for t in self.tasks:
            update(self.root,t,"review" if t["group"]=="analysis" else "accepted",
                   elapsed_s=10,secret="SECRET",protocol_hash="b"*64)
        out=self.root/"results.csv"
        with self.assertRaises(ValueError):
            export(self.root,self.p,out)
        with self.assertRaises(ValueError):
            review(self.root,self.tasks[1],[0,1,1,1,3])
        review(self.root,self.tasks[1],[2,1,2,1,0])
        with self.assertRaises(ValueError):
            export(self.root,self.p,out)
        write(self.root/"session.json",dict(cleanup="verified"))
        self.assertEqual(export(self.root,self.p,out),3)
        self.assertNotIn("SECRET",out.read_text())
        self.assertEqual(list(csv.DictReader(out.read_text().splitlines()))[1]["scope"],"1")
        with self.assertRaises(FileExistsError):
            export(self.root,self.p,out)
        with self.assertRaises(ValueError):
            update(self.root,self.tasks[1],"accepted")

    def test_stale_lock(self):
        update(self.root,self.tasks[0],"running")
        with self.assertRaises(ValueError):
            remaining(self.root,self.p)

    def test_approval_tamper(self):
        (self.root/"answer.txt").write_text("changed")
        with self.assertRaises(ValueError):
            review_material(self.root,self.tasks[1],{"submission_hash":"d"*64})

    def test_session_cleanup_after_interruption(self):
        machine=Machine.__new__(Machine)
        machine.folder=self.root/"live"
        machine.device=NS(floor=200,read=Mock(),engine=Mock())
        machine.p=self.p
        machine.check=Mock(return_value=dict(swap=0))
        machine.host=Mock()
        machine.host.acquire.return_value="lease"
        machine.source={}
        machine.target={"max_context_window":32768}
        machine.model="glm"
        machine.done=Mock()
        machine.change=Mock(side_effect=KeyboardInterrupt)
        machine.cleanup=Mock(return_value=True)
        with self.assertRaises(KeyboardInterrupt):
            with machine.session(self.root):
                self.fail()
        machine.cleanup.assert_called_once_with("lease",False)
        self.assertEqual(read(self.root/"session.json")["cleanup"],"verified")


class Paper(unittest.TestCase):
    def test_design_rotation(self):
        from macbench.study.paper import design
        with self.assertRaises(ValueError):
            design(context=MILLION)
        items=design(3)
        self.assertEqual(len({digest(p) for p in items}),18)
        for i in (0,6,12):
            self.assertEqual({(p["model"],p["mode"]) for p in items[i:i+6]},
                             {(m,v) for m in CATALOG for v in MODES})

    def test_complete_matrix(self):
        from macbench.study.paper import design,publish
        with tempfile.TemporaryDirectory() as temp,patch.dict("os.environ",MACBENCH_HOME=temp):
            plans=design()
            output=Path(temp)/"paper"
            with self.assertRaises((OSError, ValueError)):
                publish(plans,output)
            for p in plans:
                root=campaign(p)
                write(root/"plan.json",p)
                write(root/"session.json",dict(cleanup="verified"))
                for task in p["tasks"]:
                    update(root,task,"timeout",elapsed_s=10,protocol_hash="f"*64,
                           fixture_hash="a"*64,prompt_hash="b"*64,secret="SENSITIVE")
            self.assertEqual(publish(plans,output)["rows"],18)
            text=(output/"trials.csv").read_text()
            self.assertEqual(len(text.splitlines()),19)
            self.assertNotIn("SENSITIVE",text)
            self.assertIn("untimed",text)
            changed=campaign(plans[0])/"L1"/"state.json"
            write(changed,dict(read(changed),protocol_hash="5"*64))
            with self.assertRaises(ValueError):
                publish(plans,Path(temp)/"bad")

    def test_live_guards_select_model(self):
        for model in CATALOG.values():
            m=Machine.__new__(Machine)
            m.model=model["id"]
            m.check_profile=Mock()
            m.device=Mock(session="s",host="h",owner="owner",failure=None,
                          start_swap=0,authorized_until=float("inf"))
            sample=dict(session="s",host="h",runtime="omlx",fresh=True,ac=True,permission=True,
                        exclusive=True,local=True,foreign=0,pressure="normal",disk=20*GIB,
                        models=[m.model],resident=100,owner="owner",swap=0,memory=100,
                        available=100,active=0,queued=0)
            m.device.read.return_value=sample
            self.assertEqual(m.poll()["resident"],100)
            sample["models"]=["other"]
            with self.assertRaises(ValueError):
                m.poll()
