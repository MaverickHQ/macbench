"""Run individual studies against the provisioned Mac lab, preserving the old registry on disk."""
import argparse
import csv
import tempfile
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE/"source" if (HERE/"source/macbench").is_dir() else HERE.parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(HERE))

from macbench.study import CLIENTS, digest, plan, require
from macbench.study import operator as op
from macbench.study.bridge import Lab, connect_lab, sha
from macbench.study.cli import human
from macbench.study.context import CATALOG, LAYOUT
from macbench.study.diagnostics import visible
from macbench.study.records import campaign, export, read, summary
from macbench.study.report import request_csv
from tools.abcbench.attribution import ObservedLab
from tools.abcbench.lifecycle import BatchMachine

BUILTINS=tuple(CATALOG)
PROFILES=("lite","quick","standard","full")
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,190}")


def pin(model,revision,window,kv):
    """Record installed bytes. The operator supplies the reviewed architecture and revision."""
    require(ID.fullmatch(model) and ID.fullmatch(revision),"Invalid model ID or revision")
    folder=Path.home()/".omlx/models/mlx-community"/model
    require(folder.resolve()==folder and folder.is_dir(),"Expected a local oMLX checkpoint directory")
    files={}
    for f in sorted(folder.iterdir()):
        if f.name==".cache":
            continue
        require(f.is_file() and not f.is_symlink() and not f.stat().st_mode & 0o111,
                "Expected regular non-executable checkpoint files")
        h=hashlib.sha256()
        with f.open("rb") as stream:
            for chunk in iter(lambda:stream.read(4*1024**2),b""):
                h.update(chunk)
        files[f.name]=[f.stat().st_size,h.hexdigest()]
    return dict(id=model,revision=revision,max_context=window,kv_bytes_per_token=kv,files=files)


def validate(spec):
    require(set(spec)=={"id","revision","max_context","kv_bytes_per_token","files"},
            "Expected model ID, revision, context, KV budget and file pins")
    require(all(isinstance(spec[k],str) and ID.fullmatch(spec[k]) for k in ("id","revision")),
            "Invalid identifier")
    require(spec["id"] not in BUILTINS and spec["id"] not in {CATALOG[k]["id"] for k in BUILTINS},
            "Use the built-in profile for a pinned model")
    require(all(type(spec[k])==int and spec[k]>0 for k in ("max_context","kv_bytes_per_token")),
            "Declare a positive window and conservative KV bytes per token")
    files=spec["files"]
    require(isinstance(files,dict) and "config.json" in files and
            any(n.endswith(".safetensors") and files[n][0]>0 for n in files),"Missing checkpoint files")
    for name,(size,h) in files.items():
        require(name not in (".","..",".cache") and Path(name).name==name and
                type(size)==int and size>=0 and re.fullmatch("[0-9a-f]{64}",h),"Invalid file pin")


@contextmanager
def register(spec):
    validate(spec)
    key=spec["id"]
    require(key not in CATALOG and key not in LAYOUT,"Duplicate model")
    # Budget the complete per-position cache instead of assuming sliding attention.
    LAYOUT[key]=(spec["max_context"],spec["max_context"],1,0,0,spec["kv_bytes_per_token"])
    CATALOG[key]=spec
    try:
        yield key
    finally:
        del CATALOG[key],LAYOUT[key]


def make_plan(profile,mode,model,repeat,harness="original",context=32768):
    require(profile in (*PROFILES,"native") and harness in ("original",*CLIENTS),"Unknown profile or harness")
    require(model in CATALOG and context<=min(LAYOUT[model][:2]),"Register a compatible model first")
    require(repeat>=4,"Repeat numbers 1–3 are reserved for the pilot")
    # Use the frozen registry for task definitions only. Rebind identity before any I/O.
    p=plan(profile,mode,model if model in BUILTINS else BUILTINS[0],context,repeat=repeat)
    p.update(model=model,checkpoint=digest(CATALOG[model]),harness=harness,
             claude_profile="matched-no-header",experiment="suite-v3")
    if harness!="original":
        if profile=="lite":
            for t in p["tasks"]:
                t["client"]=harness
        else:
            p["tasks"]=[t for t in p["tasks"] if t["client"]==harness]
        p["reference_s"]=sum(t["reference_s"] for t in p["tasks"])
        p["budget_s"]=p["reference_s"] if mode=="timed" else None
    return p


class SuiteLab(ObservedLab):
    def run(self,folder,job,setup,device):
        if job["agent"]=="claude":
            return super().run(folder,job,setup,device)
        return Lab.run(self,folder,job,setup,device)

    def preflight(self,folder,docker):
        super().preflight(folder,docker)
        if any(t["client"]=="claude" for t in self.p["tasks"]):
            self.control(folder)

    @contextmanager
    def route(self,device,job):
        # OpenCode logs mix terminal output and tool results. Retain only the last
        # model response's visible text on the already validated local route.
        self.answer=[]
        with super().route(device,job):
            if job["agent"]!="opencode" or job["group"]!="analysis":
                yield
                return
            b=self.c.b
            forward,observe=b.relay,b.observe
            def relay(msg,send,j):
                self.answer.clear()
                return forward(msg,send,j)
            def record(line,metrics):
                observe(line,metrics)
                self.answer.append(visible(line))
            b.relay,b.observe=relay,record
            try:
                yield
            finally:
                b.relay,b.observe=forward,observe

    def seal(self,folder,job,setup):
        if job["group"]!="analysis" or job["agent"]=="claude":
            return super().seal(folder,job,setup)
        work,_,_,files,_=setup
        require(self.c.atlas.snapshot(work,files,False)==files,"Review changed the project")
        if job["agent"]=="codex":
            answer=None
            for line in (folder/"agent.log").read_text().splitlines():
                try:
                    msg=json.loads(line)
                except ValueError:
                    continue
                if not isinstance(msg,dict):
                    continue
                item=msg.get("item")
                if msg.get("type")=="item.completed" and isinstance(item,dict) and item.get("type")=="agent_message":
                    answer=item.get("text")
        else:
            require(job["agent"]=="opencode","Unexpected analysis harness")
            answer="".join(self.answer)
        require(isinstance(answer,str) and answer.strip(),"No visible analysis returned")
        with (folder/"answer.txt").open("x") as f:
            f.write(answer)
        return sha(folder/"answer.txt")


def connect(p):
    lab=connect_lab(p)
    return SuiteLab(p,lab.c,lab.profile,lab.trials,lab.graders)


def report(root,p):
    info=summary(root,p)
    logo=ROOT/"docs/images/macbench.png"
    if logo.exists():
        (root/"macbench.png").write_bytes(logo.read_bytes())
    lines=['<img src="macbench.png" width="90" alt="MacBench">', "", f"# {p['model']} · {p['profile']} · {p['harness']} · repeat {p['repeat']}",
           "",f"Cleanup · {info['session'].get('cleanup','pending')}","",
           "| Slot | Client | Workload | Status | Elapsed seconds |",
           "|---|---|---|---|---|"]
    for r in info["rows"]:
        lines.append(f"| {r['slot']} | {r['client']} | {r['group']} | {r['status']} | {r.get('elapsed_s','')} |")
    for name,text in (("report.md","\n".join(lines)+"\n"),("requests.csv",request_csv(root,p))):
        with tempfile.NamedTemporaryFile("w",dir=root,delete=False) as f:
            f.write(text)
        os.replace(f.name,root/name)


def compare(p,records):
    import baseline
    require(p["profile"]=="lite" and p["mode"]=="timed" and p["context"]==32768
            and p["output"]==4096 and p["claude_profile"]=="matched-no-header"
            and all(t["client"]=="claude" for t in p["tasks"]),
            "The repeat 3 baseline requires timed Claude Lite at 32K/4K")
    baseline.verify()
    primary=read(HERE/"baseline.json")["primary_a"]
    reference={r["slot"]:r for r in primary if r["model"]=="glimmer"}
    require(len(records)==3 and {r["slot"] for r in records}==set(reference),"Incomplete trial")
    lines=[]
    for row in records:
        ref=reference[row["slot"]]
        require(row["limit_s"]==ref["limit_s"] and row["client"]=="claude","Budget or client changed")
        if row["outcome"]!="blocked":
            require((row["prompt_hash"],row["fixture_hash"])==(ref["prompt"],ref["fixture"]),
                    "Different prompt or fixture")
        lines.append(f"{row['slot']} · Glimmer {ref['status']} {ref['elapsed_s']}s · "
                     f"{p['model']} {row['outcome']} {row['elapsed_s'] or '—'}s")
    return "\n".join(lines)


@contextmanager
def bindings():
    # Single-purpose CLI process. Keep the original operator and historical
    # protocol hashes untouched outside this scoped extension.
    original=op.connect_lab,op.Machine,op.protocol,op.save_report
    def binding(lab):
        return digest([original[2](lab),sha(HERE/"runner.py"),
                       sha(ROOT/"tools/abcbench/attribution.py"),sha(ROOT/"tools/abcbench/lifecycle.py")])
    op.connect_lab,op.Machine,op.protocol,op.save_report=connect,BatchMachine,binding,report
    try:
        yield
    finally:
        op.connect_lab,op.Machine,op.protocol,op.save_report=original


def dispatch(action,p,out=None):
    root=campaign(p)
    if action=="plan":
        print(json.dumps(p,indent=2))
    elif action=="status":
        print(json.dumps(summary(root,p),indent=2))
    else:
        with op.locked(root),bindings():
            if action in ("review","export","compare"):
                require(read(root/"plan.json")==p,"Unmatched campaign")
            if action=="review":
                require(read(root/"session.json")["cleanup"]=="verified","Cleanup required")
                human(root,p)
                report(root,p)
            elif action=="compare":
                with tempfile.TemporaryDirectory() as temp:
                    file=Path(temp)/"accepted-and-failed.csv"
                    export(root,p,file)
                    with file.open(newline="") as stream:
                        print(compare(p,list(csv.DictReader(stream))))
            elif action=="export":
                require(out is not None,"Choose a new export path")
                export(root,p,out)
            else:
                require(action in ("preflight","run","grade"),"Unexpected action")
                op.execute(action,root,p)


def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("pin","plan","status","preflight","run","grade","review","export","compare"))
    choice=cli.add_mutually_exclusive_group(required=True)
    choice.add_argument("--model")
    choice.add_argument("--model-file",type=Path)
    cli.add_argument("--profile",choices=(*PROFILES,"native"),default="lite")
    cli.add_argument("--harness",choices=("original",*CLIENTS),default="original")
    cli.add_argument("--mode",choices=("timed","untimed"),default="timed")
    cli.add_argument("--context",type=int,default=32768)
    cli.add_argument("--repeat",type=int,default=4)
    cli.add_argument("--out",type=Path)
    cli.add_argument("--revision")
    cli.add_argument("--max-context",type=int)
    cli.add_argument("--kv-bytes-per-token",type=int)
    args=cli.parse_args()
    require(bool(args.out)==(args.action in ("export","pin")),"Only pin and export require --out")
    if args.action=="pin":
        require(args.model and args.revision and args.max_context and args.kv_bytes_per_token,
                "Supply model, revision, max-context and kv-bytes-per-token")
        spec=pin(args.model,args.revision,args.max_context,args.kv_bytes_per_token)
        validate(spec)
        with args.out.open("x") as f:
            json.dump(spec,f,indent=2)
        return
    require(all(v is None for v in (args.revision,args.max_context,args.kv_bytes_per_token)),
            "Use pin for checkpoint settings")
    def go(model):
        p=make_plan(args.profile,args.mode,model,args.repeat,args.harness,args.context)
        dispatch(args.action,p,args.out)
    if args.model_file:
        with register(read(args.model_file)) as key:
            go(key)
    else:
        go(args.model)


if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,RuntimeError) as exc:
        sys.exit("HOLD · "+str(exc)[:240])
