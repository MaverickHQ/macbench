"""Validate six closed campaigns before writing a reviewed release candidate."""
import argparse
import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lite
import judge
from lite import r, HERE, baseline

def verify_plan():
    baseline.verify(quiet=True)
    cfg=json.loads((HERE/"experiment.json").read_text())
    r.require(cfg["baseline_sha256"]==r.sha(HERE/"baseline.json"),"Baseline hash mismatch")
    r.require(cfg["plans"]==list(lite.campaigns()),"Extension plan drift")
    for m,item in cfg["models"].items():
        r.require(item["digest"]==r.digest(r.CATALOG[m]),"Checkpoint mismatch")

def check(info,refs):
    r.require(info["finished"]==3 and info["session"].get("cleanup")=="verified","Open campaign")
    for item in info["rows"]:
        ref=refs[item["slot"]]
        if item["status"]!="blocked":
            r.require(item.get("prompt_hash")==ref["prompt"] and item.get("fixture_hash")==ref["fixture"]
                      and item["limit_s"]==int(ref["limit_s"]),"Unmatched task")
        if item["status"]=="scored":
            card=item.get("assessment",{})
            r.require(item["slot"]=="L2" and judge.validate(card,item["submission_hash"])==item["score"]
                      and item["rubric"]==card["scores"],"Unverified review")

def freeze(dest):
    verify_plan()
    r.require(not dest.exists(),"Choose a new directory")
    protocols=set()
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        path=Path(folder)
        for p in lite.campaigns():
            refs={row["slot"]:row for row in baseline.derive()["primary_a"] if row["model"]==p["model"]}
            info=lite.state(p)
            check(info,refs)
            protocols.update(x.get("protocol_hash") for x in info["rows"] if x["status"]!="blocked")
            r.export(r.campaign(p),p,path/(info["campaign"]+".csv"))
        r.require(len(protocols)==1 and None not in protocols,"Protocol mismatch")
        data=list(lite.rows())
        (path/"results.csv").write_text(lite.render(data))
        (path/"status.html").write_text(lite.render(data,True))
        for name in ("experiment.json","baseline.json","macbench.png","METHOD.md"):
            (path/name).write_bytes((HERE/name).read_bytes())
        (path/"SHA256SUMS").write_text("".join(r.sha(f)+"  "+f.name+"\n" for f in sorted(path.iterdir())))
        path.rename(dest)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    try:
        freeze(parser.parse_args().out)
    except ValueError as exc:
        sys.exit("HOLD · "+str(exc))
