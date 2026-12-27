"""Study front end. Offline commands work without the private Mac operator."""
import argparse
import json
from pathlib import Path
import sys
from . import MODES, PROFILES, plan, require, RUBRIC
from .report import compare, save_report
from .context import cold_budget, estimate, GIB, CATALOG, MILLION
from .records import campaign, summary, export, review, row


def parser():
    app = argparse.ArgumentParser(prog="macbench study", allow_abbrev=False)
    commands = app.add_subparsers(dest="action", required=True)
    commands.add_parser("profiles")
    matrix = commands.add_parser("paper",help="Show paired Lite runs or export all reviewed trials")
    matrix.add_argument("--mode", choices=MODES, help="Limit the cohort to one mode")
    matrix.add_argument("--repeats",type=int,default=1)
    matrix.add_argument("--context",type=int,default=32768)
    matrix.add_argument("--out",type=Path,help="New directory for a complete cohort")
    matrix.add_argument("--json",action="store_true")
    ctx = commands.add_parser("context")
    ctx.add_argument("--model", choices=sorted(CATALOG))
    ctx.add_argument("--tokens", type=int, nargs="+", default=[32768,65536,128000,131072,262144,524288,MILLION])
    ctx.add_argument("--available-gib", type=float, help="Usable memory budget, after other applications")
    ctx.add_argument("--json", action="store_true")
    for name in ("report","plan","preflight","run","status","grade","review","export"):
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument("--model", choices=sorted(CATALOG), required=name!="report", default="glm")
        sub.add_argument("--profile", choices=PROFILES, default="lite")
        sub.add_argument("--mode", choices=MODES, default="timed")
        sub.add_argument("--minutes", type=int, help="Scale the whole timed budget proportionally")
        sub.add_argument("--context", type=int, default=32768)
        sub.add_argument("--repeat", type=int, default=1)
        if name in ("plan","status"):
            sub.add_argument("--json", action="store_true")
        if name == "export":
            sub.add_argument("--out", type=Path, required=True)
    return app


def describe(p):
    print(p["profile"], p["model"], p["mode"], "·", len(p["tasks"]), "trials ·",
          str(p["budget_s"]//60)+" timed min" if p["budget_s"] else "no task deadlines",
          "· Docker" if p["docker"] else "· no Docker")


def human(root, p):
    from .operator import review_material
    require(sys.stdin.isatty(), "Interactive owner review required")
    for t in p["tasks"]:
        r = row(root,t)
        if r["status"] != "review":
            continue
        print(t["slot"], review_material(root/t["slot"], t, r))
        analysis = t["group"] == "analysis"
        if analysis:
            print("Score each 0–2 in order ·", *RUBRIC)
        answer = input("Five space-separated scores or Return to defer: " if analysis else
                       "Check eight views. Type accept or reject, Return to defer: ").split()
        if not answer:
            return
        review(root,t,list(map(int, answer)) if analysis else answer)


def main(args):
    a = parser().parse_args(args)
    if a.action == "profiles":
        for name in PROFILES:
            p = plan(name,"timed","glm")
            print(name, len(p["tasks"]), "trials ·", p["budget_s"]//60, "min or untimed ·",
                  "Docker" if p["docker"] else "no Docker")
        return 0
    if a.action == "paper":
        from .paper import design, snapshot, publish
        plans = [p for p in design(a.repeats,a.context) if a.mode in (None,p["mode"])]
        if a.out:
            print(json.dumps(publish(plans,a.out)))
        elif a.json:
            print(json.dumps(list(snapshot(plans)),indent=2))
        else:
            print("Lite",a.mode or "pairs","· suggested order · no model operations")
            for r in snapshot(plans):
                print(r["finished"],"/ 3",*r["states"],"· macbench study run --model",
                      r["model"],"--mode",r["mode"],"--repeat",r["repeat"],"--context",r["context"])
        return 0
    if a.action == "context":
        if a.available_gib is not None:
            require(0 < a.available_gib <= 100000, "Invalid memory budget")
        budget = None if a.available_gib is None else int(a.available_gib*GIB)
        rows = [dict(estimate(m,n,budget),**cold_budget(m,n,budget)) for m in ([a.model] if a.model else CATALOG) for n in a.tokens]
        if a.json:
            print(json.dumps(rows))
        else:
            print("Model      Tokens    Model cap  Tokenizer   KV GiB   Text min GiB  Cold GiB  Cold input est.  Estimate only")
            for r in rows:
                print(f"{r['model']:9} {r['context']:8} {r['positions']:10} {r['tokenizer']:10} "
                      f"{r['cache_bytes']/GIB:8.2f} {r['text_floor_bytes']/GIB:14.2f}  {r['cold_peak_bytes']/GIB:8.2f}  "
                      f"{str(r['cold_estimate_tokens'] if budget and r['status']!='outside_declared_limits' else '—'):>15}  {r['status']}")
            print("Cold estimates reserve 4,096 output positions. GLM uses local measurements. Others are uncalibrated.")
            print("FP16 KV estimate for one text session, weights and reserve. Unsupported rows are extrapolations only.")
        return 0
    p = plan(a.profile,a.mode,a.model,a.context,a.minutes,a.repeat)
    root = campaign(p)
    if a.action == "report":
        print(compare(p))
    elif a.action == "plan":
        if a.json:
            print(json.dumps(p,indent=2))
        else:
            describe(p)
            for t in p["tasks"]:
                print(t["slot"], t["group"], t["client"], t["limit_s"] or "untimed", t["grader"])
            print("Context",p["context"],"· output",p["output"],"· 12 h session safety window")
            print("Campaign",root.name,"· offline plan only")
    elif a.action == "status":
        info = summary(root,p)
        if a.json:
            print(json.dumps(info))
        else:
            describe(p)
            print("Last recorded session",info["session"])
            for r in info["rows"]:
                print(r["slot"], r["group"], r["client"], r["status"], r.get("elapsed_s",""))
    elif a.action == "export":
        print(export(root,p,a.out),"rows written")
    else:
        try:
            from .operator import execute, locked
        except ImportError as exc:
            raise ValueError("Use the operator wheel or a provisioned Mac checkout") from exc
        with locked(root):
            if a.action == "review":
                human(root,p)
                if (root/"session.json").exists():
                    save_report(root,p)
            else:
                execute(a.action,root,p)
    return 0
