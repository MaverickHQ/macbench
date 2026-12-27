"""Comparable trial outcomes, never transcript content. Offline reader safe."""
import csv
import io
import os
import secrets

from . import require
from .context import cold_budget, GIB
from .records import campaign, read, summary, TERMINAL
from ..interactive import VERSION


def number(n):
    if n is None:
        return "—"
    require(type(n) in (int,float) and n>=0,"Invalid report metric")
    return str(n)


def comparable(p):
    """Match task definitions, budget, repeat, context and mode."""
    for model in ("glm","cascade","glimmer"):
        current = dict(p,model=model)
        for version,selector in ((VERSION,current),("1.4.0",dict(current,schema="macbench-study-1"))):
            root = campaign(selector)
            if version!=VERSION and not (root/"plan.json").exists():
                continue
            if (root/"plan.json").exists():
                require(read(root/"plan.json")==selector,"Unmatched plan")
            yield version,model,summary(root,selector)


def compare(p):
    lines = [f"# MacBench · {p['profile']} · {p['mode']} · repeat {p['repeat']}", "",
             f"Context {p['context']:,} · response limit {p['output']:,} · "
             f"agent budget {p['budget_s'] or 'untimed'} {'seconds' if p['budget_s'] else ''}".rstrip(),
             "", "Each release is a separate observation. Dashes mean unavailable. "
             "A peak is the largest reported input on a completed request, not verified recall.", ""]
    groups = list(comparable(p))
    for version,model,info in groups:
        rows = info["rows"]
        cleanup = info["session"].get("cleanup","—")
        require(cleanup in ("—","pending","uncertain","verified"),"Unexpected receipt")
        lines += [f"## {model} · {version} · {info['finished']}/{len(rows)} recorded · cleanup {cleanup}", "",
                  "| Slot | Task | Client | Outcome | Seconds | Peak input | Rejected input | Shortfall GiB | Cache reuse | Tool errors | Quality |",
                  "|---|---|---|---|---:|---:|---:|---:|---:|---:|---|"]
        for t,r in zip(p["tasks"],rows):
            require(r["status"] in TERMINAL+("running","planned","review","awaiting_grade"),"Unknown state")
            cache = "—"
            if r.get("cache_input"):
                cache = f"{100*r['cached_tokens']/r['cache_input']:.1f}%"
            quality = "—"
            if r["status"]=="scored":
                quality = number(r["score"])+"/10"
            if r.get("checks") is not None:
                quality = number(r["checks"]-r["wrong"])+"/"+number(r["checks"])
            cells = [t["slot"],t["group"],t["client"],r["status"]]
            cells += [number(r.get(k)) for k in ("elapsed_s","peak_input","rejected_input","shortfall_gib")]
            lines.append("| "+" | ".join(cells+[cache,number(r.get("tool_errors")),quality])+" |")
        forecast = cold_budget(model,p["context"],output=p["output"])
        if version==VERSION:
            lines += ["",f"Full uncached prompt estimate {forecast['cold_peak_bytes']/GIB:.2f} GiB "
                      f"({forecast['calibration']})."]
        measured = [x["peak_input"] for x in rows if x.get("peak_input")]
        blocked = [x["rejected_input"] for x in rows if x.get("rejected_input")]
        lines += ["",f"Highest completed input {number(max(measured,default=None))} · "
                  f"smallest observed rejection {number(min(blocked,default=None))}. "
                  "Cache reuse is weighted by input tokens where reported.",""]
    lines += ["Compare individual outcomes and quality before elapsed times. "
              "An early stop is not a speed improvement. Historical trials did not record all fields.",""]
    return "\n".join(lines)


def request_csv(root,p):
    stream = io.StringIO()
    writer = csv.writer(stream,lineterminator="\n")
    keys = ("http","input","cached","output","tools","loop_chars")
    writer.writerow(["slot","request",*keys,"uncached","complete"])
    for t in p["tasks"]:
        path = root/t["slot"]/"job.json"
        if not path.is_file():
            continue
        for i,r in enumerate(read(path)["requests"],1):
            values = [r.get(k) for k in keys]
            require(all(x is None or (type(x) is int and x>=0) for x in values),"Invalid request metric")
            uncached = None
            if values[1] is not None and values[2] is not None and values[1]>=values[2]:
                uncached = values[1]-values[2]
            writer.writerow([t["slot"],i,*values,uncached,bool(r.get("terminal") and r.get("http")==200)])
    return stream.getvalue()


def save_report(root,p):
    for name,body in (("report.md",compare(p)),("requests.csv",request_csv(root,p))):
        tmp = root/("."+secrets.token_hex(12))
        with tmp.open("x",encoding="utf-8",newline="") as f:
            os.fchmod(f.fileno(),0o600)
            f.write(body)
        os.replace(tmp,root/name)
    print("Local report",root/"report.md")
