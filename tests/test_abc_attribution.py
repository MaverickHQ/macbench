"""Use only synthetic request bodies. No Claude, sandbox, oMLX or model calls."""
import base64
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from macbench.study.bridge import Lab, DryRoute
from macbench.study.records import campaign,read,write,update
from tools.abcbench import attribution as att,bench,status


class Attribution(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        scope=patch.dict(os.environ,MACBENCH_HOME=tmp.name,CLAUDE_CODE_ATTRIBUTION_HEADER="external")
        scope.start()
        self.addCleanup(scope.stop)

    def test_child_only(self):
        for mode in ("default","0"):
            lab=att.ObservedLab(bench.lite("glm",profile="header-off" if mode=="0" else "default"),None,None,None,None)
            env={"HOME":"scratch"}
            with patch.object(Lab,"prepare",return_value=({"agent":"claude"},(None,env))):
                job,setup=lab.prepare(None,None)
            self.assertEqual(job["attribution"]["setting"],mode)
            self.assertEqual(setup[1].get(att.KEY),None if mode=="default" else "0")
            self.assertEqual(os.environ[att.KEY],"external")

    def test_match_each_context_in_child_only(self):
        for n in (16384,24576,32768,65536,128000):
            for mode in att.PROFILES:
                p=bench.lite("glm",3,n,"C",mode)
                lab=att.ObservedLab(p,None,None,None,None)
                env={}
                with patch.object(Lab,"prepare",return_value=({"agent":"claude"},(None,env))):
                    job,_=lab.prepare(None,None)
                self.assertEqual(env.get(att.CONTEXT),str(n) if mode in att.MATCHED else None)
                self.assertEqual(env.get(att.OUTPUT),"4096" if mode in att.MATCHED else None)
                self.assertEqual(env.get(att.KEY),"0" if mode in att.HEADER_OFF else None)
                self.assertEqual("claude_limits" in job,mode in att.MATCHED)
        self.assertEqual(os.environ[att.KEY],"external")

    def test_preflight_context_readback(self):
        core=NS(b=NS(relay=None,observe=None,connect=None),VERSIONS={"claude":"local"})
        trials=NS(ID="x",normalize=lambda msg,job:msg["path"],COUNT="/v1/messages/count_tokens")
        lab=att.ObservedLab(bench.lite("glm",profile="matched-no-header"),core,None,trials,None)
        def run(instance,folder,job,setup,device):
            frames=[]
            with instance.route(None,job):
                core.b.relay(dict(path="/v1/messages",body=dict(system="system",max_tokens=4096,
                             stream=True)),frames.append,job)
            self.assertTrue(frames[-1]["done"])
            self.assertIn(b"MACBENCH_OK",base64.b64decode(frames[0]["chunk"]))
            (folder/"agent.log").write_text(json.dumps(dict(type="result",modelUsage={
                lab.model:dict(contextWindow=window,maxOutputTokens=4096)})))
        with patch.object(Lab,"run",run),patch.object(Lab,"prepare",
            side_effect=lambda f,t:({"agent":"claude","requests":[],"model":lab.model},(None,{}))):
            for window in (32768,1000000):
                job,setup=lab.prepare(self.root,{})
                with self.assertRaises(DryRoute if window==32768 else ValueError):
                    lab.run(self.root,job,setup,None)
                limits=read(self.root/"claude-limits.json")
                self.assertEqual(limits["reported"]["contextWindow"],window)
                self.assertEqual(limits["requested_output"],4096)

    def test_observed_relay(self):
        core=NS(b=NS(relay=None,observe=None,connect=None))
        trials=NS(ID="x",normalize=lambda msg,job:msg["path"],COUNT="/v1/messages/count_tokens")
        lab=att.ObservedLab(bench.lite("glm"),core,None,trials,None)
        for setting,header in (("0",False),("default",True),("0",True)):
            stats=dict(setting=setting,messages=0,with_block=0)
            job=dict(agent="claude",attribution=stats)
            system=[dict(type="text",text="Synthetic system prompt")]
            if header:
                system.insert(0,dict(type="text",text=att.PREFIX+" private-marker"))
            with lab.route(None,job):
                with self.assertRaises(ValueError if header and setting=="0" else DryRoute):
                    core.b.relay(dict(path="/v1/messages",body=dict(system=system)),None,job)
            self.assertEqual(stats,dict(setting=setting,messages=1,with_block=int(header)))
            self.assertIsNone(core.b.relay)
        with lab.route(None,dict(agent="opencode")):
            with self.assertRaises(DryRoute):
                core.b.relay(dict(path="/v1/chat/completions",body={}),None,{})
        self.assertIsNone(core.b.relay)

    def test_dry_control_verifies_default_and_off(self):
        core=NS(b=NS(relay=None,observe=None,connect=None),VERSIONS={"claude":"local"})
        trials=NS(ID="x",normalize=lambda msg,job:msg["path"],COUNT="/v1/messages/count_tokens")
        lab=att.ObservedLab(bench.lite("glm",profile="header-off"),core,None,trials,None)
        def run(instance,folder,job,setup,device):
            self.assertIsNone(device)
            job.update(mount_verified=True,version="claude local")
            text="system" if att.KEY in setup[1] else att.PREFIX+" private"
            with instance.route(None,job):
                core.b.relay(dict(path="/v1/messages",body=dict(system=text)),None,job)
        with patch.object(Lab,"run",run),patch.object(Lab,"prepare",
                side_effect=lambda f,t:({"agent":"claude"},(None,{}))):
            job,setup=lab.prepare(self.root/"claude",{})
            with self.assertRaises(DryRoute):
                lab.run(self.root/"claude",job,setup,None)
            lab.control(self.root)
        self.assertEqual(read(self.root/"claude"/"attribution.json")["with_block"],0)
        self.assertEqual(read(self.root/"default-control"/"attribution.json")["with_block"],1)

    def test_frozen_mode_and_comparison(self):
        for n,mode in ((1,"default"),(3,"0")):
            controller=bench.Bench(n,99,profile="header-off" if mode=="0" else "default")
            write(controller.root/"plan.json",dict(plan=controller.plan,protocol="sample"))
            self.assertEqual(bench.signature(n),controller.plan)
            p=bench.lite("glm",n,profile="header-off" if mode=="0" else "default")
            root=campaign(p)
            job=root/"L1"/"job.json"
            write(job,{} if n==1 else dict(attribution=dict(setting="0",messages=3,with_block=0)))
            update(root,p["tasks"][0],"accepted",job_hash=bench.sha(job),prompt_hash="p",
                   protocol_hash="sample",fixture_hash="f",elapsed_s=40,cache_input=100,cached_tokens=81)
        text=status.comparison(3,1)
        self.assertIn("81.0% · unknown",text)
        self.assertIn("81.0% · 0/3",text)
        self.assertNotEqual(campaign(bench.lite("glm",3)),campaign(bench.lite("glm",3,profile="header-off")))
        with self.assertRaises(ValueError):
            bench.Bench(3,99,profile="default")
        with self.assertRaisesRegex(ValueError,"same Claude setting"):
            bench.Bench(4,99,1,"header-off")
        write(job,{})
        with self.assertRaisesRegex(ValueError,"evidence changed"):
            status.comparison(3,1)
