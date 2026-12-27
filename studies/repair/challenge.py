"""Portable paired repair experiment. Grade bounded expressions without executing generated Python."""
import argparse
import ast
import hashlib
import http.client
import itertools
import json
import operator
import os
from pathlib import Path
import re
import signal
import time

GLIMMER = "Muse-Glimmer-1.5-30B-MLX-4bit"
REVISION = "1ede117ae1ba2dc0b9fa8bc840bf5bd809d6b607"
HERE = Path(__file__).resolve()
TASKS = {
    "playback": ("start, year, end, resume", "year if year < end else start",
                 "Start at release. Resume from the selected year only before the end. At the end restart at release."),
    "pages": ("items, size", "items // size",
              "Return the number of pages needed. Empty input needs zero pages. A partial final page counts."),
    "overlap": ("a, b, c, d", "min(b, d) - max(a, c)",
                "Return the length shared by half-open intervals [a,b) and [c,d). Disjoint intervals share zero length."),
}


def cases(task):
    if task=="playback":
        for start in (0, 7, 1993):
            for end in range(start,start+10):
                for year in range(start,end+1):
                    for resume in (False,True):
                        yield (start,year,end,resume), year if resume and year!=end else start
    elif task=="pages":
        for items,size in itertools.product(range(101),range(1,14)):
            yield (items,size), len(range(0,items,size))
    elif task=="overlap":
        for a,b,c,d in itertools.product(range(-3,6),repeat=4):
            if a<=b and c<=d:
                yield (a,b,c,d),len(set(range(a,b)) & set(range(c,d)))
    else:
        raise ValueError("Unknown task")


OPS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.FloorDiv:operator.floordiv,
       ast.Mod:operator.mod, ast.Mult:operator.mul, ast.Lt:operator.lt, ast.LtE:operator.le,
       ast.Gt:operator.gt, ast.GtE:operator.ge, ast.Eq:operator.eq, ast.NotEq:operator.ne,
       ast.USub:operator.neg, ast.Not:operator.not_}


def interpret(node, names):
    if isinstance(node,ast.Name):
        return names[node.id]
    if isinstance(node,ast.Constant) and type(node.value) in (int,bool) and abs(node.value)<=10000:
        return node.value
    def visit(child):
        return interpret(child,names)
    if isinstance(node,ast.IfExp):
        return visit(node.body if visit(node.test) else node.orelse)
    if isinstance(node,ast.BoolOp):
        for child in node.values:
            value=visit(child)
            if bool(value)==isinstance(node.op,ast.Or):
                return value
        return value
    if isinstance(node,ast.Compare) and len(node.ops)==1:
        return OPS[type(node.ops[0])](visit(node.left),visit(node.comparators[0]))
    if isinstance(node,ast.UnaryOp):
        return OPS[type(node.op)](visit(node.operand))
    if isinstance(node,ast.BinOp):
        return OPS[type(node.op)](visit(node.left),visit(node.right))
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and not node.keywords and len(node.args)==2:
        return {"min":min,"max":max}[node.func.id](*map(visit,node.args))
    raise ValueError("Unsupported expression")


def grade(task, answer):
    try:
        if len(answer)>512 or not answer.isascii() or len(answer.strip().splitlines())!=1:
            return "format"
        expr=ast.parse(answer.strip(),mode="eval").body
        if sum(1 for _ in ast.walk(expr))>64:
            return "format"
        keys=TASKS[task][0].split(", ")
        for args,expected in cases(task):
            actual=interpret(expr,dict(zip(keys,args)))
            if type(actual)!=int or actual!=expected:
                return "incorrect"
        return "passed"
    except (ArithmeticError,KeyError,SyntaxError,TypeError,ValueError,RecursionError):
        return "format"


def prompt(task):
    args,bug,spec=TASKS[task]
    return (f"Repair this Python function. {spec}\n"
            f"def {task}({args}):\n    return {bug}\n"
            "Reply with ONLY the replacement expression on one line, without return or Markdown. "
            "Use its arguments, integers, comparisons, + - * // %, and/or/not, conditional expressions "
            "and two-argument min or max. No imports, attributes or other calls. "
            "Inputs are integers, resume is boolean, size is positive, intervals and dates are ordered, "
            "items is nonnegative. Return an integer. Maximum 512 ASCII characters and 64 AST nodes.")


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def plan(candidate, revision, rounds, host, runtime, baseline=GLIMMER, baseline_revision=REVISION):
    if not 1<=rounds<=20 or candidate==baseline:
        raise ValueError("Choose distinct model IDs and 1 to 20 rounds")
    for field in (candidate,revision,host,runtime,baseline,baseline_revision):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/+@-]{0,150}",field):
            raise ValueError("Use short model IDs and non-identifying labels without spaces")
    slots=[]
    for i in range(rounds):
        for j,task in enumerate(TASKS):
            roles=["reference","challenger"]
            if (i+j)%2:
                roles.reverse()
            for role in roles:
                slots.append(dict(round=i+1,task=task,role=role))
    return dict(protocol="portable-expression-v1",code=hashlib.sha256(HERE.read_bytes()).hexdigest(),
                host=host,runtime=runtime,models=dict(reference=[baseline,baseline_revision],
                challenger=[candidate,revision]),slots=slots,timeout=180,output=4096,temperature=0)


def request(port, model, task, spec):
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=spec["timeout"])
    data=dict(model=model,messages=[dict(role="user",content=prompt(task))],
              temperature=spec["temperature"],max_tokens=spec["output"],stream=False)
    headers={"Content-Type":"application/json"}
    key=os.getenv("MACBENCH_LOCAL_KEY")
    if key:
        headers["Authorization"]="Bearer "+key
    try:
        conn.request("POST","/v1/chat/completions",json.dumps(data).encode(),headers)
        response=conn.getresponse()
        if response.status!=200:
            return dict(status="http_error",http=response.status)
        raw=response.read(2**20+1)
        if len(raw)>2**20:
            return dict(status="oversize")
        obj=json.loads(raw)
        if obj.get("model")!=model:
            return dict(status="identity_mismatch")
        choice=obj["choices"][0]
        if choice.get("finish_reason")=="length":
            return dict(status="output_limit")
        if choice.get("finish_reason")!="stop":
            return dict(status="incomplete")
        answer=choice["message"]["content"]
        if not isinstance(answer,str):
            return dict(status="format")
        return dict(status=grade(task,answer),answer_sha256=fingerprint(answer))
    finally:
        conn.close()


def save(path,data):
    with path.open("x") as f:
        json.dump(data,f,indent=2)
        f.flush()
        os.fsync(f.fileno())


def load(root):
    spec=json.loads((root/"plan.json").read_text())
    expected=plan(*spec["models"]["challenger"],len(spec["slots"])//6,
                  spec["host"],spec["runtime"],*spec["models"]["reference"])
    if spec!=expected:
        raise ValueError("Plan or runner changed")
    return spec


def results(root,spec):
    records=[]
    for i,slot in enumerate(spec["slots"]):
        path=root/f"{i:03}.json"
        if not path.exists():
            break
        receipt=json.loads(path.read_text())
        if receipt["plan"]!=fingerprint(spec) or receipt["slot"]!=slot:
            raise ValueError("Mismatched receipt")
        if not (root/f"{i:03}.start").exists() or receipt["status"] not in (
            "passed","timeout","incorrect","format","http_error","identity_mismatch",
            "output_limit","incomplete","oversize","cancelled","infrastructure"):
            raise ValueError("Missing start or unknown result")
        records.append(receipt)
    return records


def run_one(root,spec,i,port,send=request):
    slot=spec["slots"][i]
    model=spec["models"][slot["role"]][0]
    meta=dict(plan=fingerprint(spec),slot=slot)
    save(root/f"{i:03}.start",meta)
    start=time.monotonic()
    def expire(*_):
        raise TimeoutError()
    old = signal.signal(signal.SIGALRM,expire)
    try:
        signal.alarm(spec["timeout"])
        record=send(port,model,slot["task"],spec)
    except TimeoutError:
        record=dict(status="timeout")
    except (OSError,http.client.HTTPException,ValueError,KeyError,IndexError,TypeError,AttributeError):
        record=dict(status="infrastructure")
    except KeyboardInterrupt:
        record=dict(status="cancelled")
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM,old)
    elapsed=time.monotonic()-start
    if elapsed>spec["timeout"]:
        record["status"]="timeout"
    save(root/f"{i:03}.json",dict(**meta,elapsed_s=round(elapsed,3),**record))
    return record["status"]


def report(spec,records):
    print(f"Recorded {len(records)}/{len(spec['slots'])} · all started outcomes count")
    for role in ("reference","challenger"):
        sample=[r for r in records if r["slot"]["role"]==role]
        wins=sum(r["status"]=="passed" for r in sample)
        print(role,spec["models"][role][0],f"{wins}/{len(sample)}",
              [r["slot"]["task"]+"="+r["status"] for r in sample])
    if len(records)==len(spec["slots"]):
        tally=dict(both=0,reference=0,challenger=0,neither=0)
        for i in range(0,len(records),2):
            passed=[r["slot"]["role"] for r in records[i:i+2] if r["status"]=="passed"]
            tally[passed[0] if len(passed)==1 else "both" if passed else "neither"]+=1
        print("Paired outcomes",tally)


def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    commands=cli.add_subparsers(dest="action",required=True)
    init=commands.add_parser("init")
    for name in ("candidate","revision","host","runtime"):
        init.add_argument("--"+name,required=True)
    init.add_argument("--rounds",type=int,default=3)
    init.add_argument("--reference",nargs=2,default=(GLIMMER,REVISION),metavar=("MODEL","REVISION"))
    commands.add_parser("status")
    run=commands.add_parser("run-one")
    run.add_argument("--port",type=int,default=8000)
    run.add_argument("--model",required=True)
    args=cli.parse_args()
    root=args.folder
    if args.action=="init":
        spec=plan(args.candidate,args.revision,args.rounds,args.host,args.runtime,*args.reference)
        root.mkdir(parents=True,exist_ok=False)
        save(root/"plan.json",spec)
    spec=load(root)
    records=results(root,spec)
    if args.action=="run-one":
        if not hasattr(signal,"SIGALRM"):
            cli.error("Live runs need POSIX timers. Use macOS or Linux.")
        i=len(records)
        if i>=len(spec["slots"]):
            cli.error("Already finished")
        next_model=spec["models"][spec["slots"][i]["role"]][0]
        if args.model!=next_model or not 1<=args.port<=65535:
            cli.error("Check model order and port")
        if (root/f"{i:03}.start").exists():
            cli.error("Unresolved start. Preserve this directory and inspect the service.")
        run_one(root,spec,i,args.port)
        records=results(root,spec)
    report(spec,records)
    if len(records)<len(spec["slots"]):
        slot=spec["slots"][len(records)]
        print("Next",slot,*spec["models"][slot["role"]])


if __name__=="__main__":
    main()
