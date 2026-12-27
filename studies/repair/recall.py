"""Offline synthetic recall kit. problem, scores and fit match the original ABC implementation."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import secrets


def problem(seed, nonce, lines, warm):
    """Same facts per seed across checkpoints. Only the last question changes in a pair."""
    def code(key):
        return hashlib.sha256(f"lite-b-v1/{seed}/{key}".encode()).hexdigest()[:8].upper()
    keys = ("north", "middle", "south")
    records = [f"lib/module_{i:06d}.ts build={code(i)} view=default\n" for i in range(lines)]
    for key, pct in zip(keys,(5,50,95)):
        records[lines*pct//100] = f"CORE {key} build={code(key)}\n"
    prompt = ("Session "+nonce+"\nRead this synthetic repository inventory. Only CORE entries count.\n"
              + "".join(records))
    first,last = ("south","north") if warm else ("north","south")
    prompt += (f"Return four strings in this order: north build, middle build, south build, "
               f"then the first four characters of {first} followed immediately by the last four "
               f"of {last}. Reply with ONLY a JSON array of four strings.")
    return prompt, [code(k) for k in keys]+[code(first)[:4]+code(last)[-4:]]


def scores(answer, expected):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip())
    try:
        values = json.loads(text)
    except ValueError:
        values = None
    if not isinstance(values,list) or len(values)!=4:
        return [False]*4
    return [a==b for a,b in zip(values,expected)]


def fit(target, count):
    """Profile both suffixes on the loaded tokenizer, keeping the prefix identical."""
    lines = max(10,target//20)
    seen = set()
    for _ in range(12):
        require(lines not in seen and 10<=lines<=target, "Unstable tokenizer sizing")
        seen.add(lines)
        sizes = [count(lines,w) for w in (False,True)]
        require(min(sizes)>0,"Missing rendered input count")
        if min(sizes)*100>=99*target and max(sizes)<=target:
            return lines,sizes
        lines = round(lines*(target*.995)/max(sizes))
    raise ValueError("Cannot size the probe within 1% of input budget")


def assess(seed, lines, warm, answer, metrics, context, deadline):
    expected=problem(seed,"unused",lines,warm)[1]
    checks=scores(answer,expected)
    try:
        parsed=json.loads(re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", answer.strip()))
    except ValueError:
        parsed=None
    shape=isinstance(parsed,list) and len(parsed)==4 and all(isinstance(s,str) for s in parsed)
    elapsed=metrics["elapsed_s"]
    if type(elapsed) not in (int,float) or elapsed<=0 or not math.isfinite(elapsed):
        raise ValueError("Invalid elapsed time")
    actual,rendered,cached=(metrics.get(k) for k in ("actual","rendered","cached"))
    target=context-4096
    if elapsed>deadline or metrics.get("status")=="timeout":
        status="timeout"
    elif metrics.get("status")!="completed":
        status="incomplete"
    elif type(actual)!=int or type(rendered)!=int or actual!=rendered or not target*.99<=actual<=target:
        status="length_mismatch"
    elif type(cached)!=int or not 0<=cached<=actual:
        status="unknown_cache"
    elif not (cached>=actual*.8 if warm else cached==0):
        status="cache_mismatch"
    else:
        status="passed" if all(checks) else "incorrect"
    return dict(seed=seed,condition="warm" if warm else "cold",status=status,
                valid_array=shape,correct=sum(checks),finish_reason=metrics.get("finish_reason"))


def generate(folder,context,lines,deadline):
    folder.mkdir(mode=0o700,parents=True,exist_ok=False)
    manifest=dict(context=context,lines=lines,deadline=deadline,prompts={})
    for seed in range(1,4):
        nonce=secrets.token_hex(16)
        for condition in ("cold","warm"):
            name=f"{seed}-{condition}"
            text=problem(seed,nonce,lines,condition=="warm")[0]
            raw=text.encode()
            (folder/(name+".txt")).write_bytes(raw)
            manifest["prompts"][name]=hashlib.sha256(raw).hexdigest()
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2))


def check(folder):
    spec=json.loads((folder/"manifest.json").read_text())
    rows=[]
    for seed in range(1,4):
        for condition in ("cold","warm"):
            name=f"{seed}-{condition}"
            raw=(folder/(name+".txt")).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=spec["prompts"][name]:
                raise ValueError("Prompt changed")
            path=folder/(name+".json")
            if not path.exists():
                return dict(qualified=False,next_request=name,results=rows)
            data=json.loads(path.read_text())
            row=assess(seed,spec["lines"],condition=="warm",data.get("answer",""),data,
                       spec["context"],spec["deadline"])
            rows.append(row)
            if row["status"]!="passed":
                return dict(qualified=False,stopped=name,results=rows)
    return dict(qualified=True,results=rows)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    actions=cli.add_subparsers(dest="action",required=True)
    actions.add_parser("score")
    make=actions.add_parser("generate")
    make.add_argument("--context",type=int,required=True,choices=(16384,24576,32768,65536,128000))
    make.add_argument("--lines",type=int,required=True)
    make.add_argument("--deadline",type=int,choices=(90,180,600),required=True)
    args=cli.parse_args()
    if args.action=="generate":
        if not 10<=args.lines<=args.context:
            cli.error("Line count out of range")
        generate(args.folder,args.context,args.lines,args.deadline)
    print(json.dumps(check(args.folder),indent=2))
