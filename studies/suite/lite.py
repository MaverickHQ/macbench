"""Fixed publication cohort. Each run uses a separate operator process and approval."""
import argparse
import csv
import io
import json
import subprocess
import sys
import html
from string import Template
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
    cards="".join(
        f'<p>{name}<strong>{n} / {total}</strong>'
        f'<meter aria-label="{name}" value="{n}" max="{max(total,1)}"></meter></p>'
        for name,n,total in metrics)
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
    lines="".join("<li>"+html.escape(d.replace("Claude","Claude Code").replace("Opencode","OpenCode").replace("Glm","GLM"))+"</li>" for d in details)
    return (f'<section><h2>Results at a glance</h2><div class="cards">{cards}</div><ul>{lines}</ul>'
            '<p class="hint">One project, one defect, one attempt per started task. Blocked tasks are excluded from task denominators.</p></section>')


def comparison_html(data):
    clients = {'claude':'Claude Code', 'opencode':'OpenCode', 'codex':'Codex'}
    groups = {}
    for row in data:
        groups.setdefault((row[2],row[0]),{})[row[3]] = row
    output = []
    for (model, client), tasks in sorted(groups.items()):
        classes = []
        cells = []
        for slot, name in [('L1','Tools'),('L2','Review'),('L3','Repair')]:
            row = tasks.get(slot)
            status, seconds, score = row[4:] if row else ('planned','','')
            if status == 'scored':
                classes.append('scored')
            if slot == 'L3' and status == 'accepted':
                classes.append('fixed')
            style = status if status in TERMINAL else 'pending'
            desc = {'accepted':'Pass', 'scored':f'{score}/10'}.get(status,status.replace('_',' ').capitalize())
            time = '' if seconds in (None,'') else f'<span>{float(seconds):.2f} s</span>'
            cells.append(f'<td data-name="{name}"><b class="{style}">{html.escape(desc)}</b>{time}</td>')
        display = 'GLM' if model == 'glm' else model.title()
        output.append(f'<tr class="{" ".join(classes)}"><th scope="row">{html.escape(display)}</th>'
                      f'<td>{clients[client]}</td>{"".join(cells)}</tr>')
    return ''.join(output)


def render(data,web=False,*,publication=False):
    fields=("Harness","Repeat","Model","Task","Status","Seconds","L2 / 10")
    if not web:
        out=io.StringIO()
        csv.writer(out,lineterminator="\n").writerows([fields,*data])
        return out.getvalue()
    count=sum(x[4] in TERMINAL for x in data)
    table="".join("<tr>"+"".join(f"<td>{html.escape(str(v))}</td>" for v in row)+"</tr>" for row in data)
    filters = ''.join(
        f'<input type="radio" name="filter" id="{key}"{checked}><label for="{key}">{name}</label>'
        for key,name,checked in [('all','All pairs',' checked'),('review','Graded review',''),
                                 ('repair','Accepted repair',''),('both','Both','')])
    gallery = ''
    if publication:
        gallery = (HERE/'publication.html.in').read_text()
    progress = f'<p>{count} of {len(data)} slots resolved, including failures and blocks</p>'
    if count < len(data):
        progress += f'<progress aria-label="Resolved slots" value="{count}" max="{len(data)}"></progress>'
    return Template((HERE/'dashboard.html.in').read_text()).substitute(
        progress=progress, summary=summary_html(data), filters=filters, gallery=gallery,
        comparison=comparison_html(data), fields=''.join(f'<th>{v}</th>' for v in fields),
        table=table, total=len(data))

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
