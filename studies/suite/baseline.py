"""Extract the frozen repeat 3 baseline without mixing in earlier scores or phase C."""
import csv
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
LITE=HERE/"lite" if (HERE/"lite").is_dir() else HERE.parent/"repair"
MODELS=("glm","cascade","glimmer")


def records(name):
    with (LITE/(name+".csv")).open(newline="") as f:
        return [r for r in csv.DictReader(f) if r["repeat"]=="3"]


def derive():
    coding=records("coding")
    a=[r for r in coding if r["phase"]=="A"]
    c=[r for r in coding if r["phase"]=="C"]
    b=records("probes")
    levels=records("levels")
    if len(a)!=9 or len(c)!=3 or len(b)!=22 or len(levels)!=6:
        raise ValueError("Unexpected repeat 3 coverage")
    expected={(m,s) for m in MODELS for s in ("L1","L2","L3")}
    if {(r["model"],r["slot"]) for r in a}!=expected or any(r["context"]!="32768" for r in a+c):
        raise ValueError("Invalid fixed-window cohort")
    if any(r["limit_s"]!="180" for r in b+levels):
        raise ValueError("Mixed request budgets")
    if {(r["model"],r["slot"]) for r in c}!={("glimmer",s) for s in ("L1","L2","L3")}:
        raise ValueError("Selected window follow-up changed")
    return dict(study="MacBench Lite",repeat=3,claude="2.1.358",omlx="0.8.8",
                profile="matched-no-header",context=32768,output=4096,primary_a=a,
                direct_b=b,levels=levels,selected_c=c)


def verify(quiet=False):
    payload=(HERE/"baseline.json").read_bytes()
    if json.loads(payload)!=derive():
        raise ValueError("Baseline differs from underlying repeat 3 rows")
    if quiet: return
    print("Repeat 3 verified · 9 primary tasks, 22 direct requests, 3 follow-up tasks")
    print("SHA256",hashlib.sha256(payload).hexdigest())


if __name__=="__main__":
    verify()
