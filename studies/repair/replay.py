"""Recompute the descriptive tables. No credentials, dependencies or live inference."""
from collections import Counter
import csv
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def require(value, detail):
    if not value:
        raise ValueError(detail)


def rows(name):
    with (ROOT / (name + ".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def render(coding, levels, probes):
    a = ["# Observed outcomes", "", "Times include failures and are in seconds. Blank CSV fields are unavailable.", "",
         "| Repeat | Phase | Model | Qualification | Analysis | Repair | Repair tools / errors |",
         "|---|---|---|---|---|---|---|"]
    groups = {}
    keys = {}
    for r in coding:
        k = r["repeat"], r["phase"], r["model"]
        slot = r["slot"]
        group = groups.setdefault(k, {})
        require(slot not in group and r["context"]=="32768", "Duplicate slot or mixed window")
        signature = r["prompt"], r["fixture"], r["limit_s"]
        require(keys.setdefault(slot, signature)==signature, "Task input drift")
        group[slot] = r
    expected = {(n,"A",m) for n in ("1","3") for m in ("glm","cascade","glimmer")}
    require(set(groups)==expected | {("3","C","glimmer")}, "Snapshot coverage changed")
    for k, group in groups.items():
        require(set(group)=={"L1","L2","L3"}, "Incomplete session")
        values = list(k)
        for slot in ("L1","L2","L3"):
            r = group[slot]
            status = r["status"]
            marks=[r[k] for k in ("architecture","scope","evidence","open_tasks","usefulness")]
            if status=="scored":
                require(slot=="L2" and all(x in ("0","1","2") for x in marks)
                        and sum(map(int,marks))==int(r["score"]), "Invalid analysis rubric")
                status="scored "+r["score"]+"/10"
            else:
                require(not any(marks) and not r["score"],"Unexpected score")
            if status=="accepted":
                require(0<float(r["elapsed_s"])<=float(r["limit_s"]), "Late acceptance")
                if slot=="L3":
                    require(r["checks"]=="1014" and r["wrong"]=="0", "Invalid repair grade")
                    status="1014/1014"
            values.append(status+" "+r["elapsed_s"])
        a.append("| "+" | ".join(values+[r["tools"]+" / "+r["tool_errors"]])+" |")
    a += ["", "Phase A only. The denominator is started repairs, including agent and infrastructure stops.", ""]
    for m in ("glm","cascade","glimmer"):
        sample=[groups[n,"A",m] for n in ("1","3")]
        passed=sum(g["L3"]["status"]=="accepted" for g in sample)
        a.append(f"- {m} · {passed}/{len(sample)} repairs accepted")
    a += ["", "| Repeat | Model | Window | Deadline | Correct requests / attempted | Cold median | Warm median | Outcome | Cleanup |",
          "|---|---|---|---|---|---|---|---|---|"]
    def key(r):
        return tuple(r[k] for k in ("repeat","model","context","limit_s"))
    lookup = {key(r):r for r in levels}
    require(len(lookup)==len(levels) and all(key(r) in lookup for r in probes), "Duplicate level or orphan probe")
    for k, level in lookup.items():
        sample=[r for r in probes if key(r)==k]
        require(len(sample)==int(level["attempts"]), "Attempt count mismatch")
        require(k[3]=={"1":"90","3":"180"}[k[0]], "Deadline drift")
        require(level["cleanup"] in (("verified","recovered") if sample else ("unstarted",)), "Cleanup unresolved")
        successes = 0
        for i,r in enumerate(sample):
            require((r["seed"],r["condition"])==(str(i//2+1),("cold","warm")[i%2]), "Pair order")
            if r["status"] in ("passed","incorrect"):
                bits=r["fields"]
                require(len(bits)==4 and set(bits)<=set("YN") and bits.count("Y")==int(r["correct"])
                        and (bits=="YYYY")== (r["status"]=="passed"),"Inconsistent recall fields")
            if r["status"]=="passed":
                size,cache=int(r["actual"]),int(r["cached"])
                target=int(k[2])-4096
                require(r["correct"]=="4" and int(r["rendered"])==size and target*.99<=size<=target
                        and 0<float(r["elapsed_s"])<=int(k[3]) and
                        (cache==0 if i%2==0 else .8*size<=cache<=size), "Invalid pass")
                successes+=1
        require(len(sample)<=6 and (level["status"]=="passed")==(successes==6), "Qualification mismatch")
        medians=[]
        for condition in ("cold","warm"):
            times=[float(r["elapsed_s"]) for r in sample if r["condition"]==condition and r["status"]=="passed"]
            medians.append(f"{median(times):.2f}" if times else "—")
        outcome=level["status"]
        if outcome=="failed":
            outcome=next(r["status"] for r in sample if r["status"]!="passed")
        count=f"{successes}/{len(sample)}" if sample else "unattempted"
        a.append("| "+" | ".join([*k,count,*medians,outcome,level["cleanup"]])+" |")
    a += ["", "Recall medians use successful requests only. A level requires six verified passes.",
          "The 65,536 row contains no requests. GLM and Cascade did not qualify for C.", "",
          "Coding outcomes across A and C, including qualification and analysis", ""]
    a += [f"- {s} · {v}" for s,v in sorted(Counter(r["status"] for r in coding).items())]
    return "\n".join(a)+"\n"


if __name__=="__main__":
    print(render(rows("coding"),rows("levels"),rows("probes")),end="")
