"""Build a private candidate snapshot from the ABC journals. No publication or uploads."""
import argparse
import csv
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.abcbench.bench import MODELS, LEVELS, CATALOG, base, clean, verify_level
from tools.abcbench.status import plans
from macbench.study import RUBRIC
from macbench.study.records import campaign, read, row, digest

METRICS = "score elapsed_s requests tools tool_errors tool_result_chars first_edit_s peak_input rejected_input cached_tokens output_tokens loop_chars peak_host_bytes swap_growth_bytes checks wrong"
PROBE = "seed condition rendered actual cached output elapsed_s first_visible_s peak_host_bytes swap_growth_bytes"


def check(ok):
    if not ok:
        raise ValueError("Evidence mismatch or active session. Inspect before collecting.")


def metrics(data, fields):
    out = {k:data.get(k) for k in fields.split()}
    check(all(v is None or type(v) in (float,int) or (k=="condition" and v in ("cold","warm"))
              for k,v in out.items()))
    return out


def collect(dest):
    coding, probes, levels = [], [], []
    binding = read(base(1)/"plan.json")["protocol"]
    for n in (1,3):
        root = base(n)
        spec = read(root/"plan.json")
        check(spec["protocol"]==binding and spec["plan"]["catalog"]==digest(CATALOG))
        check(read(root/"status.json")["status"] in ("paused","hold","finished"))
        limit = spec["plan"]["probe_s"]
        for stage, plan in plans(root,n):
            folder = campaign(plan)
            clean(folder)
            check(read(folder/"plan.json")==plan and read(folder/"session.json")["cleanup"]=="verified")
            for task in plan["tasks"]:
                r = row(folder,task)
                check(r["protocol_hash"]==binding and r["status"] in
                      ("accepted","review","scored","repetition","infrastructure","context_limit","timeout","rejected","memory_guard"))
                marks={k:r.get("rubric",{}).get(k) for k in RUBRIC}
                if r["status"]=="scored":
                    check(task["group"]=="analysis" and all(type(x)==int and 0<=x<=2 for x in marks.values())
                          and sum(marks.values())==r["score"])
                else:
                    check(r.get("score") is None and all(x is None for x in marks.values()))
                coding.append(dict(repeat=n,phase=stage,model=plan["model"],context=plan["context"],
                                   slot=task["slot"],limit_s=task["limit_s"],status=r["status"],
                                   prompt=r["prompt_hash"],fixture=r["fixture_hash"],**metrics(r,METRICS),**marks))
        for model in MODELS:
            for context in LEVELS:
                folder = root/"B"/model/str(context)
                if not (folder/"level.json").exists():
                    continue
                level = read(folder/"level.json")
                status = level["status"]
                check(status in ("passed","failed","budget","unsupported","time_budget"))
                cleanup = "unstarted"
                if (folder/"session.json").exists():
                    session = read(folder/"session.json")
                    cleanup = session["cleanup"]
                    if cleanup!="verified":
                        recovery = read(root/"recovery.json")
                        check(recovery["session"]==session["session"] and recovery["cleanup"]=="verified")
                        cleanup="recovered"
                check(not level["rows"] or cleanup!="unstarted")
                if status=="passed":
                    verify_level(level,context,limit)
                identity=dict(repeat=n,model=model,context=context,limit_s=limit)
                levels.append(dict(**identity,status=status,attempts=len(level["rows"]),cleanup=cleanup))
                for r in level["rows"]:
                    check(r["status"] in ("passed","incorrect","timeout","memory_guard","context_limit","repetition","cache_mismatch","length_mismatch","unknown_cache"))
                    checks=r.get("checks")
                    check(checks is None or (len(checks)==4 and all(type(x)==bool for x in checks)))
                    probes.append(dict(**identity,status=r["status"],correct=sum(checks) if checks else None,fields="".join("Y" if x else "N" for x in checks) if checks else None,**metrics(r,PROBE)))
    dest.mkdir(mode=0o700,parents=True,exist_ok=False)
    for name,rows in (("coding",coding),("levels",levels),("probes",probes)):
        with (dest/(name+".csv")).open("x",newline="") as f:
            writer=csv.DictWriter(f,list(rows[0]),lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(name,len(rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest",type=Path)
    collect(parser.parse_args().dest)
