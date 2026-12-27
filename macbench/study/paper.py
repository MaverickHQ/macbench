"""Freeze a complete, paired Lite dataset, never an incomplete selection of winners."""
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
from . import MODES, digest, plan, require
from .context import CATALOG, estimate
from .records import campaign, export, read, row, TERMINAL


def design(repeats=1, context=32768):
    require(1 <= repeats <= 20, "Use 1..20 paired repetitions")
    require(all(estimate(m,context)["status"]=="unmeasured" for m in CATALOG),
            "Paper context exceeds a model or tokenizer limit. Use study context")
    models = ["glm","cascade","glimmer"]
    plans = []
    for n in range(repeats):
        order = models[n%3:]+models[:n%3]
        for i, model in enumerate(order):
            modes = MODES if (n+i)%2==0 else MODES[::-1]
            plans.extend(plan("lite",mode,model,context,repeat=n+1) for mode in modes)
    return plans


def snapshot(plans):
    for p in plans:
        root = campaign(p)
        states = [row(root,t)["status"] for t in p["tasks"]]
        yield dict(model=p["model"],mode=p["mode"],repeat=p["repeat"],context=p["context"],
                   campaign=root.name,finished=sum(s in TERMINAL for s in states),states=states)


def publish(plans, dest):
    require(not dest.exists(), "Choose a new export directory")
    controls = {}
    protocols = set()
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        for p in plans:
            root = campaign(p)
            target = Path(temp)/(root.name+".csv")
            export(root,p,target)
            with target.open(newline="") as stream:
                for record in csv.DictReader(stream):
                    require(record["protocol_hash"],"Missing protocol")
                    protocols.add(record["protocol_hash"])
                    if record["outcome"]!="blocked":
                        pair = record["prompt_hash"],record["fixture_hash"]
                        require(all(pair) and controls.setdefault(record["slot"],pair)==pair,
                                "Prompt or fixture changed between runs")
                    rows.append(record)
    require(len(protocols)==1,"Mixed protocol versions")
    output = io.StringIO()
    writer = csv.DictWriter(output,fieldnames=rows[0].keys(),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    payload = output.getvalue().encode()
    manifest = dict(schema="macbench-lite-paper-1.4.1",modes=sorted({p["mode"] for p in plans}),rows=len(rows),plans=[digest(p) for p in plans],
                    protocol=protocols.pop(),sha256=hashlib.sha256(payload).hexdigest())
    dest.mkdir(parents=True)
    (dest/"trials.csv").write_bytes(payload)
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest
