"""Offline regressions for cold prefill, visible partials and guarded recovery."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

import threading
from macbench.study import plan
from macbench.study.bridge import Lab
from macbench.study.context import cold_budget, GIB
from macbench.study.diagnostics import Capture, RepetitionStop, rejection, cache_metrics
from macbench.study.operator import supervise, remaining
from macbench.study.records import campaign, row, read, write, update, export
from macbench.study.report import compare, save_report


def chunk(text):
    return b"data: "+json.dumps(dict(type="content_block_delta",
                                    delta=dict(type="text_delta",text=text))).encode()


class Telemetry(unittest.TestCase):
    def test_input_warning(self):
        low = cold_budget("glm",32768,int(22.05*GIB))
        self.assertEqual(low["input_budget"],28672)
        self.assertLess(low["admission_bytes"],22*GIB)
        self.assertTrue(16000 < low["cold_estimate_tokens"] < 17665)
        self.assertGreater(low["cold_shortfall_bytes"],4*GIB)
        self.assertEqual(cold_budget("glm",32768,30*GIB)["cold_shortfall_bytes"],0)
        for m in ("glimmer","cascade"):
            self.assertEqual(cold_budget(m,32768)["calibration"],"uncalibrated")
        self.assertEqual(cold_budget("glm",8192,1)["cold_estimate_tokens"],0)

    def test_visible_only(self):
        c = Capture()
        m = {}
        for data in (dict(type="content_block_delta",delta=dict(type="thinking_delta",thinking="secret")),
                     dict(type="content_block_delta",delta=dict(type="input_json_delta",partial_json="secret")),
                     dict(type="response.output_text.delta",delta="Hi"),
                     dict(choices=[dict(delta=dict(content="!"))])):
            c.observe(json.dumps(data).encode(),m)
        self.assertEqual(c.text,"Hi!")
        c.observe(chunk(" "*500),m)
        c.observe(chunk("9,9397, "*15),m)
        c.new_response()
        c.observe(chunk("9,9397, "*20),m)
        self.assertNotIn("loop_chars",m)

    def test_loop_detected_across_frames(self):
        c = Capture()
        m = {}
        with self.assertRaises(RepetitionStop):
            for word in ["9,", "9397", ", "]*519:
                c.observe(chunk(word),m)
        self.assertGreaterEqual(m["loop_chars"],256)
        self.assertLess(len(c.text),300)

    def test_stream_abort_drains_before_recovery(self):
        original = Mock()
        bridge = NS(relay=original,observe=Mock(),connect=Mock())
        device = Mock(inflight=False,requests=0)
        calls = []
        def upstream(msg,send,j):
            metric = {"http":200}
            j["requests"].append(metric)
            for i in range(519):
                bridge.observe(chunk("9,9397, "),metric)
        def drain(d):
            self.assertTrue(d.inflight)
            calls.append("settled")
            d.inflight=False
        trials = NS(ID="prior",COUNT="/count",normalize=lambda m,j:"/v1/messages",
                    RELAY=upstream,settle=drain,connection=Mock(),observe=Mock())
        lab = Lab(plan("lite","timed","glm"),NS(b=bridge,single=NS(TRAFFIC=threading.Lock())),
                  None,trials,None)
        job = dict(requests=[],_start=0)
        with self.assertRaises(RepetitionStop):
            with lab.route(device,job):
                bridge.relay(dict(body={}),Mock(),job)
        self.assertEqual(calls,["settled"])
        self.assertIs(bridge.relay,original)
        self.assertEqual(trials.ID,"prior")
        self.assertIn("issued_at",job["requests"][0])
        self.assertIn("loop_chars",job["requests"][0])
        self.assertLess(len(lab.capture.text),300)

    def test_missing_and_zero_differ(self):
        def event(n,c):
            return dict(input=n,cached=c,terminal=True,http=200)
        stats = cache_metrics([event(10,0),event(40,25),event(20,None),event(10,11),
                               dict(http=400),dict(input=10,cached=0,http=200)])
        self.assertEqual(stats,dict(cache_samples=2,cache_input=50,cached_tokens=25,
                                    cache_misses=1,max_uncached_input=15))
        self.assertEqual(cache_metrics([]),dict(cache_samples=0))

    def test_log_correlation(self):
        stamp = "2026-12-26T13:57:52"
        msg = ("Prefill would require ~22.58 GB peak (current 16.13 GB + KV+SDPA 6.44 GB) "
               "but the prefill limit is 22.09 GB (dynamic ceiling ...)")
        when = "2026-12-26 13:57:52,585 - "
        w = when+"Preflight rejected (17665 tokens, cached=0, request_id=preflight-123): "+msg+"\n"
        e = when+"POST /v1/messages → 400: oMLX prefill memory guard rejected this prompt: "+msg+"\n"
        j = dict(requests=[dict(endpoint="/v1/messages",http=400)])
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"server.log"
            f.write_text(w+e)
            r = rejection(j,stamp,stamp,f)
            self.assertEqual((r["rejected_input"],r["prefill_cached"],r["shortfall_gib"]),(17665,0,.49))
            for bad in (w+w+e,w+e+e,e,w,w+e.replace("22.58","20.58")):
                f.write_text(bad)
                self.assertEqual(rejection(j,stamp,stamp,f),{})


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = patch.dict(os.environ,MACBENCH_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.p = plan("lite","timed","glm")
        self.root = campaign(self.p)
        write(self.root/"plan.json",self.p)
        self.lab = Mock(p=self.p,c=NS(ROOT=self.home,VERSIONS={}),capture=Capture())
        self.lab.prepare.side_effect = lambda folder,t: (dict(agent="claude",requests=[],
            prompt_hash="a"*64,fixture_hash="b"*64,group=t["group"]),())
        self.lab.seal.return_value = "c"*64
        self.actions = []
        self.lab.run.side_effect = self.run_job
        self.failure = RuntimeError("oMLX HTTP 400 · memory guard")
        self.cleanup = "verified"
        self.first = self.make_machine()
        new = patch("macbench.study.operator.Machine",side_effect=lambda *args:self.make_machine())
        self.new = new.start()
        self.addCleanup(new.stop)
        verify = patch("macbench.study.operator.verify_files")
        self.verify = verify.start()
        self.addCleanup(verify.stop)

    def make_machine(self):
        @contextmanager
        def session(root):
            self.actions.append("load")
            try:
                yield
            finally:
                self.actions.append("cleanup")
                write(root/"session.json",dict(cleanup=self.cleanup))
        device = NS(failure=None,inflight=False,host="mac",session="same",authorized_until=float("inf"))
        return NS(session=session,device=device,poll=Mock(),load_s=3,samples=[])

    def run_job(self,folder,job,setup,device):
        self.actions.append(folder.name)
        job.update(elapsed=1.5)
        job["requests"].append(dict(input=124,cached=64,http=200,terminal=True))
        if folder.name=="L2":
            self.lab.capture.observe(chunk("sensitive text"),{})
            job["requests"].append(dict(http=400))
            raise self.failure

    def run_slots(self):
        supervise(self.root,self.lab,self.first,remaining(self.root,self.p))

    def test_recovery_keeps_partial_private(self):
        self.run_slots()
        self.assertEqual(self.actions,["load","L1","L2","cleanup","load","L3","cleanup"])
        self.verify.assert_called_once_with("glm")
        self.lab.preflight.assert_called_once()
        self.assertEqual(remaining(self.root,self.p),[])
        t = self.p["tasks"][1]
        self.assertEqual(row(self.root,t)["status"],"memory_guard")
        partial = self.root/"L2/partial.txt"
        self.assertEqual(partial.read_text(),"sensitive text")
        self.assertEqual(partial.stat().st_mode & 0o777,0o600)
        update(self.root,self.p["tasks"][2],"accepted",checks=1014,wrong=0)
        save_report(self.root,self.p)
        self.assertIn("1014/1014",compare(self.p))
        self.assertIn("51.6%",compare(self.p))
        export(self.root,self.p,self.root/"trial.csv")
        for name in ("report.md","requests.csv","trial.csv"):
            self.assertNotIn("sensitive text",(self.root/name).read_text())

    def test_loop_recovery(self):
        self.failure = RepetitionStop()
        self.run_slots()
        self.assertEqual(row(self.root,self.p["tasks"][1])["status"],"repetition")
        self.assertIn("L3",self.actions)

    def test_cleanup_hold(self):
        self.cleanup="uncertain"
        with self.assertRaises(ValueError):
            self.run_slots()
        self.new.assert_not_called()
        self.assertEqual(remaining(self.root,self.p),self.p["tasks"][2:])

    def test_no_automatic_recovery_after_cancel(self):
        self.failure = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.run_slots()
        self.new.assert_not_called()

    def test_no_automatic_recovery_after_transport_loss(self):
        self.failure = RuntimeError("Unconfirmed cancellation")
        with self.assertRaises(RuntimeError):
            self.run_slots()
        self.new.assert_not_called()

    def test_preflight_failure_stops(self):
        self.lab.preflight.side_effect=ValueError("Host changed")
        with self.assertRaises(ValueError):
            self.run_slots()
        self.assertNotIn("L3",self.actions)

    def test_changed_server_stops_recovery(self):
        fresh = self.make_machine()
        fresh.device.session = "changed"
        self.new.side_effect = None
        self.new.return_value = fresh
        with self.assertRaises(ValueError):
            self.run_slots()
        self.assertEqual(self.actions.count("load"),1)

    def test_historical_is_separate(self):
        old = dict(self.p,schema="macbench-study-1")
        self.assertNotEqual(self.root,campaign(old))
        write(campaign(old)/"plan.json",old)
        self.assertIn("1.4.0",compare(self.p))
        self.assertEqual(len(remaining(self.root,self.p)),3)
