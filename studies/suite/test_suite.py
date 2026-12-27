from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import suite as s


class Suite(unittest.TestCase):
    def test_contract(self):
        plans=list(s.design())
        self.assertEqual(len(plans),12)
        self.assertEqual(sum(p["budget_s"] for p in plans),2664*60)
        rows=list(s.schedule(plans))
        self.assertEqual(len(rows),135)
        self.assertEqual(s.table(rows),(s.HERE/"schedule.csv").read_text())
        self.assertEqual(len({s.digest(p) for p in plans}),12)
        for name,count in zip(s.PROFILES,(3,6,12,24)):
            group=[p for p in plans if p["profile"]==name]
            self.assertEqual({p["model"] for p in group},set(s.MODELS))
            self.assertTrue(all(len(p["tasks"])==count for p in group))

    def test_rotation_and_modes(self):
        plans=list(s.design(rounds=3,mode="untimed"))
        for i in range(12):
            self.assertEqual({p["model"] for p in plans[i::12]},set(s.MODELS))
        self.assertTrue(all(p["budget_s"] is None for p in plans))
        self.assertEqual(len(list(s.schedule(s.design(profiles=("native",))))),18)

    def test_history(self):
        h=s.load("history.csv")
        a=s.load("lite/coding.csv" if (s.HERE/"lite").exists() else "../repair/coding.csv")
        self.assertEqual(s.historical(h,a),(s.HERE/"COVERAGE.md").read_text())
        for bad in (h[:-1],h[:-1]+h[:1]):
            with self.assertRaises(ValueError):
                s.historical(bad,a)

    def test_weighting(self):
        tasks=s.plan("full","timed","cascade")["tasks"]
        rows=[dict(t,model="cascade",profile="full",repeat="4",mode="timed",
                   outcome="accepted" if t["group"]=="duration" else "timeout") for t in tasks]
        self.assertEqual(s.score(rows)[-1]["fraction"],0.25)
        for row in rows:
            if row["group"]=="Astropy":
                row["outcome"]="blocked"
        self.assertEqual(s.score(rows)[-1]["fraction"],"")

    def test_freeze(self):
        from macbench.study.records import write,update
        with tempfile.TemporaryDirectory() as tmp,patch.dict("os.environ",MACBENCH_HOME=tmp):
            plans=list(s.design())
            dest=Path(tmp)/"data"
            with self.assertRaises((ValueError,FileNotFoundError)):
                s.freeze(plans,dest)
            self.assertFalse(dest.exists())
            for p in plans:
                root=s.campaign(p)
                write(root/"plan.json",p)
                write(root/"session.json",{"cleanup":"verified"})
                for task in p["tasks"]:
                    update(root,task,"timeout",protocol_hash="1"*64,fixture_hash="2"*64,prompt_hash="3"*64)
            s.freeze(plans,dest)
            self.assertEqual(s.read(dest/"manifest.json")["count"],135)
            with self.assertRaises(FileExistsError):
                s.freeze(plans,dest)


if __name__=="__main__":
    unittest.main()
