"""Record an explicitly supplied GPT assessment against a verified L2 answer."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lite
from lite import r
from macbench.study import RUBRIC
from macbench.study.records import row, update

def validate(card,answer):
    r.require(set(card)=={"answer","judge","rubric","reasons","scores"} and
              card["answer"]==answer and card["judge"]=="GPT-6 Codex session" and
              card["rubric"]=="lite-v1","Wrong submission or judge")
    for key in ("scores","reasons"):
        r.require(isinstance(card[key],dict) and set(card[key])==set(RUBRIC),"Missing rubric dimension")
    r.require(all(type(v) is int and 0<=v<=2 for v in card["scores"].values()),"Use integers 0–2")
    r.require(all(isinstance(v,str) and v.strip() for v in card["reasons"].values()),"Explain every score")
    return sum(card["scores"].values())

def record(p,file):
    root=r.campaign(p)
    with r.op.locked(root):
        r.require(r.read(root/"plan.json")==p and r.read(root/"session.json")["cleanup"]=="verified",
                  "Check identity and cleanup")
        t=p["tasks"][1]
        item=row(root,t)
        r.require(t["group"]=="analysis" and item["status"]=="review","No gradeable L2")
        answer=r.op.review_material(root/"L2",t,item)
        if not file:
            print(answer,item["submission_hash"])
            return
        card=json.loads(file.read_text())
        score=validate(card,item["submission_hash"])
        update(root,t,"scored",rubric=card["scores"],score=score,assessment=card)
        r.report(root,p)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model",choices=lite.baseline.MODELS)
    cli.add_argument("client",choices=["codex","opencode"])
    cli.add_argument("--card",type=Path)
    args=cli.parse_args()
    record(r.make_plan("lite","timed",args.model,4,args.client),args.card)
