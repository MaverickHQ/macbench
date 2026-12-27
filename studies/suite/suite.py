"""Offline four-profile plan, historical replay and matched export."""
import argparse
import shlex
from contextlib import ExitStack
import csv
import io
import json
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE/"source" if (HERE/"source/macbench").is_dir() else HERE.parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(HERE))
from runner import make_plan, register, CLIENTS
from macbench.study import plan, digest, require
from macbench.study.records import campaign, export, read, summary
from macbench.study.context import CATALOG

PROFILES=("lite","quick","standard","full")
MODELS=("glm","cascade","glimmer")


def design(first=4, rounds=1, mode="timed", profiles=PROFILES, models=MODELS, harness="original"):
    require(1<=rounds<=20 and first>=4 and first+rounds<=1001,"New rounds start at 4")
    for r in range(rounds):
        for i,profile in enumerate(profiles):
            rotate=(i+r)%len(models)
            for model in models[rotate:]+models[:rotate]:
                yield make_plan(profile,mode,model,first+r,harness)


def schedule(plans):
    for order,p in enumerate(plans,1):
        for t in p["tasks"]:
            yield dict(order=order,repeat=p["repeat"],profile=p["profile"],model=p["model"],
                       revision=CATALOG[p["model"]]["revision"],claude_profile=p["claude_profile"],mode=p["mode"],context=p["context"],
                       output=p["output"],docker=p["docker"],**t)


def table(rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def load(name):
    with (HERE/name).open(newline="") as f:
        return list(csv.DictReader(f))


def historical(history,coding):
    by_model={m:{} for m in MODELS}
    for row in history:
        model=row["model"]
        source={"glimmer":"standard","cascade":"full"}[model]
        task={t["slot"]:t for t in plan(source,"timed",model)["tasks"]}[row["slot"]]
        require(row["slot"] not in by_model[model] and row["source_profile"]==source
                and all(row[k]==str(task[k]) for k in ("group","client","limit_s")),"Archive drift")
        require(row["status"] in ("accepted","timeout","infrastructure","skipped","token-limit",
                                  "model-id-rejection","broken-pipe"),"Unknown outcome")
        if row["status"]!="skipped":
            require(float(row["elapsed_s"])>=0,"Missing elapsed time")
        by_model[model][row["slot"]]=row
    require(len(history)==36,"Incomplete history")
    lines=["# Coverage before the new comparison","",
           "Publication baseline · Lite repeat 3 phase A in qualification / analysis / repair order.",
           "Other cells show accepted / scheduled from the historical schedules. A subset reuses the listed slots.",
           "", "| Profile | GLM | Cascade | Glimmer |","|---|---|---|---|"]
    for profile in PROFILES:
        cells=[]
        for m in MODELS:
            if profile=="lite":
                pairs=[]
                for n in ("3",):
                    group=[r for r in coding if r["model"]==m and r["phase"]=="A" and r["repeat"]==n]
                    require(sorted(r["slot"] for r in group)==["L1","L2","L3"],"Incomplete Lite group")
                    pairs.append(" / ".join(r["status"] for r in sorted(group,key=lambda r:r["slot"])))
                cells.append(" → ".join(pairs))
                continue
            slots=[t["slot"] for t in plan(profile,"timed",m)["tasks"]]
            rows=[by_model[m][s] for s in slots if s in by_model[m]]
            if len(rows)!=len(slots):
                cells.append("No complete schedule")
                continue
            accepted=sum(r["status"]=="accepted" for r in rows)
            starts=sum(r["status"]!="skipped" for r in rows)
            label="archive" if profile==rows[0]["source_profile"] else "subset"
            cells.append(f"{accepted}/{len(rows)} {label}, {starts} started")
        lines.append("| "+profile.title()+" | "+" | ".join(cells)+" |")
    lines.extend(["","## Archived workload breakdown","","| Schedule | Task | Accepted | Started | Scheduled |",
                  "|---|---|---:|---:|---:|"])
    for m in ("cascade","glimmer"):
        records=list(by_model[m].values())
        for task in dict.fromkeys(r["group"] for r in records):
            group=[r for r in records if r["group"]==task]
            lines.append(f"| {m} {group[0]['source_profile']} | {task} | "+
                         f"{sum(r['status']=='accepted' for r in group)} | {sum(r['status']!='skipped' for r in group)} | {len(group)} |")
    lines.extend(["","Do not sum rows across profiles. The two archives differ in versions and execution conditions.",
                  "Glimmer phase C is a separate selected follow-up. See the [dataset card](DATASET.md) for the publication sample."])
    return "\n".join(lines)+"\n"


def score(records):
    """One row per profile and model. Keep human analysis separate from binary tasks."""
    groups={}
    for r in records:
        key=(r["repeat"],r["profile"],r["model"],r["mode"])
        family="Watchlist" if r["group"].startswith("P08") else r["group"]
        groups.setdefault(key,{}).setdefault(family,[]).append(r)
    result=[]
    for key,families in groups.items():
        repeat,profile,model,mode=key
        rates=[]
        for family,items in families.items():
            n=len(items)
            started=sum(r["outcome"]!="blocked" for r in items)
            accepted=sum(r["outcome"]=="accepted" for r in items)
            analysis=family=="analysis"
            if not analysis:
                rates.append(accepted/n if started else None)
            result.append(dict(repeat=repeat,profile=profile,model=model,mode=mode,family=family,
                scheduled=n,started=started,accepted="" if analysis else accepted,
                fraction="" if analysis or not started else round(accepted/n,6),
                review_total=items[0]["review_total"] if analysis else ""))
        if profile=="full":
            require(set(families)=={"duration","Astropy","Watchlist","Test C"},"Missing family")
            result.append(dict(repeat=repeat,profile=profile,model=model,mode=mode,family="equal_family_mean",
                scheduled="",started="",accepted="",fraction="" if None in rates else round(sum(rates)/4,6),
                review_total=""))
    return result


def freeze(plans,dest):
    records=[]
    protocol=set()
    controls={}
    with tempfile.TemporaryDirectory() as tmp:
        for p in plans:
            target=Path(tmp)/(digest(p)+".csv")
            export(campaign(p),p,target)
            with target.open(newline="") as f:
                for r in csv.DictReader(f):
                    require(r["protocol_hash"],"Missing protocol")
                    protocol.add(r["protocol_hash"])
                    if r["outcome"]!="blocked":
                        key=(p["profile"],r["slot"])
                        pair=(r["prompt_hash"],r["fixture_hash"])
                        require(all(pair) and controls.setdefault(key,pair)==pair,"Changed prompt or fixture")
                    records.append(r)
    require(len(protocol)==1,"Mixed protocols")
    scores=score(records)
    dest.mkdir(parents=True,exist_ok=False)
    (dest/"scores.csv").write_text(table(scores))
    (dest/"trials.csv").write_text(table(records))
    (dest/"schedule.csv").write_text(table(list(schedule(plans))))
    (dest/"manifest.json").write_text(json.dumps(dict(protocol=protocol.pop(),plans=[digest(p) for p in plans],
        trials=digest(records),count=len(records)),indent=2)+"\n")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("plan","status","replay","commands","freeze"))
    cli.add_argument("--first",type=int,default=4)
    cli.add_argument("--rounds",type=int,default=1)
    cli.add_argument("--mode",choices=("timed","untimed"),default="timed")
    cli.add_argument("--profile",choices=PROFILES+("native",))
    cli.add_argument("--out",type=Path)
    cli.add_argument("--harness",choices=("original",*CLIENTS),default="original")
    cli.add_argument("--model-file",action="append",type=Path,default=[],
                     help="Add a pinned challenger to the schedule. Repeat for more models.")
    cli.add_argument("--model",action="append",choices=MODELS,help="Select built-in references")
    args=cli.parse_args()
    with ExitStack() as stack:
        files={stack.enter_context(register(read(path))):path for path in args.model_file}
        models=tuple(args.model or MODELS)+tuple(files)
        require(len(set(models))==len(models),"Duplicate reference")
        process(args,models,files)


def process(args,models,files):
    plans=list(design(args.first,args.rounds,args.mode,(args.profile,) if args.profile else PROFILES,
                      models,args.harness))
    if args.action=="freeze":
        require(args.out and not args.profile,"Use all four profiles and a new --out directory")
        freeze(plans,args.out)
        return
    require(not args.out,"Only freeze takes --out")
    if args.action=="replay":
        lite="lite" if (HERE/"lite").is_dir() else "../repair"
        print(historical(load("history.csv"),load(lite+"/coding.csv")),end="")
    elif args.action=="plan":
        print(table(list(schedule(plans))),end="")
    else:
        for p in plans:
            key=p["model"]
            model_flag="--model-file "+shlex.quote(str(files[key])) if key in files else "--model "+key
            flags=model_flag+" "+" ".join("--"+k+" "+str(p[k]) for k in ("profile","mode","repeat","context","harness"))
            if args.action=="commands":
                print("Campaign",digest(p)[:24],"· individual steps for the provisioned checkout")
                for action in ("preflight","run","status","grade","review"):
                    print("python3 -IB runner.py",action,flags)
            else:
                info=summary(campaign(p),p)
                print(flags,info["finished"],"/",len(p["tasks"]),info["session"].get("cleanup","—"),
                      " ".join(r["status"] for r in info["rows"]))


if __name__=="__main__":
    main()
