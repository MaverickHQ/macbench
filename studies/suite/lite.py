"""Fixed publication cohort. Each run uses a separate operator process and approval."""
import argparse
import csv
import io
import json
import subprocess
import sys
import html
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import baseline
import runner as r
from macbench.study.records import TERMINAL

def campaigns():
    for client in ("codex","opencode"):
        for model in baseline.MODELS:
            yield r.make_plan("lite","timed",model,4,client)

def state(p):
    root=r.campaign(p)
    if (root/"plan.json").exists():
        r.require(r.read(root/"plan.json")==p,"Campaign mismatch")
    return r.summary(root,p)

def pending(info):
    statuses={x["status"] for x in info["rows"]}
    if info["session"] or statuses!={"planned"}:
        r.require(info["session"].get("cleanup")=="verified","Check cleanup before continuing")
    r.require(statuses<=set(TERMINAL)|{"planned","review"},"Inspect unfinished work")
    return "planned" in statuses

def launch():
    for p in campaigns():
        if not pending(state(p)):
            continue
        subprocess.run([sys.executable,"-IBu",str(HERE/"runner.py"),"run",
                        "--profile","lite","--model",p["model"],"--repeat","4",
                        "--harness",p["harness"]],check=True)
        r.require(not pending(state(p)),"Campaign deferred or incomplete")

def rows(snapshot=False):
    baseline.verify(quiet=True)
    for x in baseline.derive()["primary_a"]:
        yield ("claude",3,x["model"],x["slot"],x["status"],x["elapsed_s"],x["score"])
    for p in campaigns():
        for x in (p["tasks"] if snapshot else state(p)["rows"]):
            yield (p["harness"],4,p["model"],x["slot"],x.get("status","planned"),
                   x.get("elapsed_s",""),x.get("score",""))

def summary_html(data):
    if any(x[4] not in TERMINAL for x in data):
        return ""
    started=[x for x in data if x[4]!="blocked"]
    metrics=[("Started",len(started),len(data))]
    for slot,name,success in [("L1","Qualified","accepted"),("L2","Reviews graded","scored"),("L3","Repairs passed","accepted")]:
        tasks=[x for x in started if x[3]==slot]
        metrics.append((name,sum(x[4]==success for x in tasks),len(tasks)))
    cards="".join(f"<p>{name}<br><strong>{n} / {total}</strong></p>" for name,n,total in metrics)
    ranked=[x for x in started if x[4]=="scored"]
    fixed=[x for x in started if x[3]=="L3" and x[4]=="accepted"]
    details=[]
    if ranked:
        best=max(int(x[6]) for x in ranked)
        for row in ranked:
            if int(row[6])==best:
                details.append(f"Highest review score · {row[2].title()} / {row[0].title()} · {best}/10")
    if fixed:
        fast=min(fixed,key=lambda x:float(x[5]))
        details.append(f"Fastest accepted repair · {fast[2].title()} / {fast[0].title()} · {float(fast[5]):.2f} s")
    lines="".join("<li>"+html.escape(d.replace("Opencode","OpenCode").replace("Glm","GLM"))+"</li>" for d in details)
    return (f'<section><h2>Results at a glance</h2><div class="cards">{cards}</div><ul>{lines}</ul>'
            '<p>One project, one defect, one attempt per started task. Blocked tasks are excluded from task denominators.</p></section>')


def render(data,web=False):
    fields=("Harness","Repeat","Model","Task","Status","Seconds","L2 / 10")
    if not web:
        out=io.StringIO()
        csv.writer(out,lineterminator="\n").writerows([fields,*data])
        return out.getvalue()
    count=sum(x[4] in TERMINAL for x in data)
    table="".join("<tr>"+"".join(f"<td>{html.escape(str(v))}</td>" for v in row)+"</tr>" for row in data)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MacBench Lite · Campaign status</title>
<style>body{{font:16px system-ui;color:#132d46;background:#f3f7fa;max-width:860px;margin:4% auto;padding:1rem}}
img{{max-width:45%;float:right}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:.6rem}}.cards p{{background:#12314a;color:white;padding:1rem;margin:0;border-radius:8px}}strong{{color:#88ebd7;font-size:1.7rem}}li{{line-height:1.75}}progress,table{{width:100%;accent-color:#087b72}}table{{border-collapse:collapse;background:white}}
td,th{{padding:.6rem;text-align:left}}th{{background:#132d46;color:white}}tr:nth-child(3n+1){{border-top:2px solid #b1d7d3}}div{{overflow:auto}}</style>
<img src="macbench.png" width="185" alt="MacBench"><h1>MacBench Lite</h1>
<p>{count} of 27 slots resolved · 32K · Timed snapshot</p><progress value="{count}" max="27"></progress>
<p>L1 qualification · L2 analysis · L3 repair. Resolved includes failures and blocks. Blank scores are ungraded.</p>
<div><table><thead><tr>{''.join('<th>'+v+'</th>' for v in fields)}</tr></thead><tbody>{table}</tbody></table></div>{summary_html(data)}
<footer>© 2026 MaverickHQ · Research and results under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Logo reserved</footer></html>
"""

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["status","board","run"])
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    if bool(args.out)!=(args.action=="board"):
        parser.error("Only board requires --out NEW_DIRECTORY")
    if args.action=="run":
        launch()
    elif args.action=="board":
        args.out.mkdir(mode=0o700)
        (args.out/"macbench.png").write_bytes((HERE/"macbench.png").read_bytes())
        (args.out/"status.html").write_text(render(list(rows()),True))
    else:
        print(render(list(rows())),end="")
