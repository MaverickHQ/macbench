import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import baseline
import runner as r
import suite
from macbench.study.bridge import DryRoute
from macbench.study.context import verify_files,cold_budget


class Adapter(unittest.TestCase):
    def test_baseline(self):
        data=baseline.derive()
        self.assertEqual(data,json.loads((baseline.HERE/"baseline.json").read_bytes()))
        for rows in (data["primary_a"],data["selected_c"]):
            row,=[row for row in rows if row["model"]=="glimmer" and row["slot"]=="L2"]
            self.assertEqual((row["status"],row["elapsed_s"],row["score"]),("timeout","602.02",""))

    def test_comparison(self):
        p=r.make_plan("lite","timed","glm",4)
        rows=[dict(slot=x["slot"],limit_s=x["limit_s"],client="claude",prompt_hash=x["prompt"],
                   fixture_hash=x["fixture"],elapsed_s=x["elapsed_s"],outcome=x["status"])
              for x in baseline.derive()["primary_a"] if x["model"]=="glm"]
        self.assertIn("Glimmer timeout",r.compare(p,rows))
        with self.assertRaises(ValueError):
            r.compare(r.make_plan("lite","timed","glm",4,"opencode"),rows)
        rows[-1]["fixture_hash"]="changed"
        with self.assertRaises(ValueError):
            r.compare(p,rows)

    def test_external_and_builtin_matrix(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(Path,"home",return_value=Path(tmp).resolve()):
            folder=Path.home()/".omlx/models/mlx-community/Example-4bit"
            folder.mkdir(parents=True)
            (folder/"config.json").write_text("{}")
            weights=folder/"model.safetensors"
            weights.write_bytes(b"test")
            spec=r.pin(folder.name,"abc123",65536,8192)
            with r.register(spec) as model:
                self.assertEqual(verify_files(model),folder)
                self.assertGreater(cold_budget(model,32768)["admission_bytes"],2**31)
                with self.assertRaises(ValueError):
                    r.make_plan("lite","timed",model,4,context=128000)
                for key in [*r.BUILTINS,model]:
                    for harness in r.CLIENTS:
                        for mode in ("timed","untimed"):
                            for profile,n in zip(r.PROFILES,(3,2,4,8)):
                                p=r.make_plan(profile,mode,key,4,harness)
                                self.assertEqual(len(p["tasks"]),n)
                                self.assertEqual({t["client"] for t in p["tasks"]},{harness})
                                self.assertEqual(p["model"],key)
                                self.assertEqual(p["checkpoint"],r.digest(r.CATALOG[key]))
                                self.assertEqual(p["budget_s"],sum(t["reference_s"] for t in p["tasks"]) if mode=="timed" else None)
                self.assertEqual(len(list(suite.schedule(suite.design(models=("glimmer",model))))),90)
                weights.write_bytes(b"oops")
                with self.assertRaises(ValueError):
                    verify_files(model)
            self.assertNotIn(model,r.CATALOG)
            self.assertNotIn(model,r.LAYOUT)
            for bad in ("glm","../glm","a/b","",r.CATALOG["cascade"]["id"]):
                with self.assertRaises(ValueError):
                    r.validate(dict(spec,id=bad))

    def test_client_output(self):
        lab=object.__new__(r.SuiteLab)
        lab.c=SimpleNamespace(atlas=SimpleNamespace(snapshot=lambda w,f,b:f))
        for agent in ("codex","opencode"):
            with tempfile.TemporaryDirectory() as tmp:
                d=Path(tmp)
                job=dict(group="analysis",agent=agent)
                with patch.object(r.Lab,"run",side_effect=DryRoute), self.assertRaises(DryRoute):
                    lab.run(d,job,None,None)
                (d/"agent.log").write_text(json.dumps(dict(type="item.completed",item=dict(type="agent_message",text="final"))))
                lab.answer=["fi","nal"]
                lab.seal(d,job,(d,{},None,{},None))
                self.assertEqual((d/"answer.txt").read_text(),"final")

    def test_original_isolation(self):
        fn=r.op.connect_lab
        with r.bindings():
            self.assertIs(r.op.connect_lab,r.connect)
        self.assertIs(fn,r.op.connect_lab)
        with self.assertRaises(ValueError):
            r.make_plan("lite","timed","glm",3)
        p=r.make_plan("lite","timed","glm",4)
        self.assertEqual(p["claude_profile"],"matched-no-header")
        self.assertEqual(set(t["client"] for t in p["tasks"]),{"claude"})
        self.assertNotEqual(r.campaign(p),r.campaign(r.plan("lite","timed","glm",repeat=4)))


if __name__=="__main__":
    unittest.main()
