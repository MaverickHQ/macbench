"""Local-only summaries, deferred review and separate export bundles."""
import csv
import os
from pathlib import Path
import sys
import tempfile
from macbench.study import require
from macbench.study.bridge import sha
from macbench.study.context import CATALOG
from macbench.study.cli import human
from macbench.study.operator import locked
from macbench.study.paper import publish
from macbench.study.records import campaign, read, row, summary, write
from macbench.study.report import save_report
from .attribution import HEADER_OFF, MATCHED, reported
from .bench import BUDGETS, profile_for, budget_for, source_for, base, clean, lite, MODELS, LEVELS, selected, signature


def levels(root,model):
    rows={}
    for n in LEVELS:
        folder=root/"B"/model/str(n)
        file=folder/"level.json"
        if file.is_file():
            rows[str(n)]=read(file)
    return rows


def plans(root,repeat):
    choices = read(root/"choices.json") if (root/"choices.json").is_file() else {}
    a=source_for(repeat)
    for model in MODELS:
        yield "A",lite(model,a,profile=profile_for(a))
    path=root/"plan.json"
    limit=read(path)["plan"]["probe_s"] if path.is_file() else BUDGETS[budget_for(repeat)]
    for model in MODELS:
        if choices.get(model):
            n=choices[model]
            require(n==selected(levels(root,model),limit),"C context does not match recorded capacity")
            yield "C",lite(model,repeat,n,"C",profile_for(repeat))


def describe(repeat):
    root=base(repeat)
    state=root/"status.json"
    lines=[f"# MacBench ABC · repeat {repeat}"]
    a=source_for(repeat)
    lines.append("Claude profile · "+profile_for(repeat)+" · A/C only")
    if a!=repeat:
        lines.append(f"Reusing original A from repeat {a}")
    if (root/"recovery.json").is_file():
        lines.append("Original hold preserved · cleanup reconciled separately")
    if state.is_file():
        s=read(state)
        lines.append(f"Last recorded · {s['at']} · {s['status']} · {s['detail']}")
    else:
        lines.append("No execution recorded")
    lines+=["","## Timed coding tasks",""]
    for stage,p in plans(root,repeat):
        folder=campaign(p)
        info=summary(folder,p)
        labels=[]
        for r in info["rows"]:
            label=r["slot"]+" "+r["status"]
            if "elapsed_s" in r:
                label+=f" ({r['elapsed_s']}s)"
            if "score" in r:
                label+=f" {r['score']}/10"
            if r.get("checks"):
                label+=f" {r['checks']-r['wrong']}/{r['checks']}"
            labels.append(label)
        lines.append("- "+stage+" "+p["model"]+" "+str(p["context"])+" · "+" · ".join(labels)+
                     " · cleanup "+info["session"].get("cleanup","—"))
    lines+=["","## Capacity and practical selections",""]
    timing=root/"B"/"timing.json"
    if timing.exists():
        clock=read(timing)
        spent=sum(v for v in clock.values() if v is not None)
        lines.append(f"Recorded B time {spent/60:.1f} / {budget_for(repeat)} min · excludes active model")
    for model in MODELS:
        rows=levels(root,model)
        entry=[]
        for n,r in rows.items():
            detail=r["status"]
            if detail=="failed":
                detail=next((v["status"] for v in r["rows"] if v["status"]!="passed"),detail)
            entry.append(f"{n} {detail} ({len(r['rows'])}/6)")
        lines.append("- B "+model+" · "+(" · ".join(entry) or "no levels attempted"))
        if (root/"choices.json").exists():
            choice=read(root/"choices.json").get(model)
            lines.append("- C "+model+" · "+(str(choice) if choice else "skipped, no qualifying level"))
    return "\n".join(lines)+"\n"


def snapshot(repeat):
    text=describe(repeat)
    root=base(repeat)
    if root.is_dir():
        target=root/"report.md"
        with tempfile.NamedTemporaryFile(mode="w",dir=root,delete=False) as f:
            f.write(text)
        os.replace(f.name,target)
    print(text)


def review(repeat):
    root=base(repeat)
    require(sys.stdin.isatty(),"Review from Terminal")
    require((root/"plan.json").is_file(),"No bench run")
    with locked(root):
        for stage,p in plans(root,repeat):
            folder=campaign(p)
            if not folder.is_dir():
                continue
            with locked(folder):
                clean(folder)
                if any(r["status"]=="review" for r in summary(folder,p)["rows"]):
                    print(stage,p["model"],p["context"])
                    human(folder,p)
                    if stage=="A":
                        save_report(folder,p)
        snapshot(repeat)


def freeze(repeat,dest):
    root=base(repeat)
    require(not dest.exists() and (root/"status.json").is_file(),"Choose a new directory after the run")
    with locked(root):
        require(read(root/"status.json")["status"]=="finished","Incomplete run")
        spec=read(root/"plan.json")
        require(spec["plan"]==signature(repeat),"Different bench revision")
        choices=read(root/"choices.json")
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            tmp=Path(temp)/"bundle"
            tmp.mkdir()
            require(set(choices)==set(MODELS),"Missing capacity decision")
            for stage in ("A","C"):
                group=[p for s,p in plans(root,repeat) if s==stage]
                if group:
                    info=publish(group,tmp/stage)
                    require(info["protocol"]==spec["protocol"],"Protocol mismatch")
            fields=("seed","condition","rendered","actual","cached","output","first_visible_s",
                    "elapsed_s","peak_host_bytes","peak_resident_bytes","swap_growth_bytes",
                    "rejected_input","shortfall_gib")
            with (tmp/"B.csv").open("x",newline="") as stream:
                w=csv.writer(stream)
                w.writerow(["model","context","level","room_bytes","forecast_bytes","outcome",
                            "correct_of_four",*fields])
                for model in MODELS:
                    data=levels(root,model)
                    require(choices.get(model)==selected(data,spec["plan"]["probe_s"]),"Changed capacity selection")
                    for n,item in data.items():
                        clean(root/"B"/model/n)
                        require(item["status"] in ("budget","unsupported","passed","failed","time_budget"),
                                "Incomplete level")
                        require(all(v is None or type(v) is int for v in
                                    (item.get("available_bytes"),item.get("forecast_bytes"))),
                                "Invalid memory evidence")
                        for r in item["rows"] or [{}]:
                            outcome=r.get("status","")
                            require(outcome in ("","passed","incorrect","length_mismatch","timeout",
                                    "repetition","memory_guard","context_limit","unknown_cache","cache_mismatch"),
                                    "Unknown outcome")
                            values=[r.get(k) for k in fields]
                            require(r.get("condition") in (None,"cold","warm") and
                                    all(v is None or type(v) in (int,float) for i,v in enumerate(values)
                                        if i!=1),"Non-numeric evidence")
                            require("checks" not in r or (len(r["checks"])==4 and
                                    all(type(x) is bool for x in r["checks"])),"Invalid scoring data")
                            w.writerow([model,n,item["status"],item.get("available_bytes"),item.get("forecast_bytes"),
                                        outcome,sum(r["checks"]) if "checks" in r else None,*values])
            write(tmp/"manifest.json",dict(plan=spec,choices=choices,
                files={str(f.relative_to(tmp)):sha(f) for f in tmp.rglob("*") if f.is_file()}))
            tmp.rename(dest)
    print("Local numeric export",dest)


def comparison(repeat,against):
    """Compare A only, with identical coding tasks and no context tuning."""
    require(against!=repeat,"Choose two distinct repeats")
    old,new=against,repeat
    modes=profile_for(old),profile_for(new)
    specs=[read(base(n)/"plan.json") for n in (old,new)]
    require(specs[0]["protocol"]==specs[1]["protocol"] and
            specs[0]["plan"]["catalog"]==specs[1]["plan"]["catalog"],
            "Different coding protocols or checkpoint catalogs")
    require(all(source_for(n)==n for n in (old,new)),"Compare independent A runs only")
    lines=[f"32K A · {modes[0]} repeat {old} → {modes[1]} repeat {new}",
           "Each entry shows outcome, elapsed seconds, peak input, cached input share, attribution blocks/messages and reported window.",
           "Unobserved block counts are unknown. Time includes unsuccessful attempts."]
    if (modes[0] in MATCHED)!=(modes[1] in MATCHED) and (modes[0] in HEADER_OFF)!=(modes[1] in HEADER_OFF):
        lines.append("Both token settings and attribution changed. Interpret as a combined comparison.")
    def describe_row(root,t,r,mode,model):
        total=r.get("cache_input")
        reused=r.get("cached_tokens")
        cache=f"{100*reused/total:.1f}%" if total and reused is not None else "—"
        marker="unknown"
        window="unknown"
        if r.get("job_hash"):
            job=root/t["slot"]/"job.json"
            require(sha(job)==r["job_hash"],"Job evidence changed")
            saved=read(job)
            stats=saved.get("attribution")
            if mode in MATCHED:
                limits=saved.get("claude_limits",{})
                require(limits.get("context")==32768 and limits.get("output")==4096,
                        "Missing matched Claude settings")
                usage=limits.get("reported")
            else:
                usage=reported(job.parent,CATALOG[model]["id"])
            if usage:
                window=usage.get("contextWindow") or "unknown"
            if stats is not None:
                require(stats["setting"]==("0" if mode in HEADER_OFF else "default") and
                        (mode not in HEADER_OFF or not stats["with_block"]),
                        "Unexpected attribution evidence")
                marker=f"{stats['with_block']}/{stats['messages']}"
            elif mode!="default":
                raise ValueError("Missing attribution evidence")
        detail=r["status"]
        if "score" in r:
            detail+=f" {r['score']}/10"
        if "checks" in r:
            detail+=f" {r['checks']-r['wrong']}/{r['checks']}"
        return f"{detail} · {r.get('elapsed_s','—')}s · {r.get('peak_input','—')} · {cache} · {marker} · {window}"
    for model in MODELS:
        a,b=[lite(model,n,profile=profile_for(n)) for n in (old,new)]
        for t in a["tasks"]:
            left,right=[row(campaign(p),t) for p in (a,b)]
            for r in (left,right):
                if r["status"] not in ("running","planned"):
                    require(r.get("protocol_hash")==specs[0]["protocol"],"Task protocol changed")
            if left.get("job_hash") and right.get("job_hash"):
                require(all(left.get(k) and left[k]==right.get(k) for k in ("prompt_hash","fixture_hash")),
                        "Different user prompt or fixture")
            lines.append(f"{model} {t['slot']} · "+describe_row(campaign(a),t,left,modes[0],model)+
                         " → "+describe_row(campaign(b),t,right,modes[1],model))
    return "\n".join(lines)
