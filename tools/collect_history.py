"""Project the two legacy schedules onto one row per original trial."""
import csv
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from macbench.study import plan, require


def extract(source):
    with (source/"schedule.csv").open(newline="") as f:
        cascade=list(csv.DictReader(f))
    with (source/"private-a/standard/comparison.csv").open(newline="") as f:
        standard=list(csv.DictReader(f))
    rows=[]
    for model,profile,raw in (("cascade","full",cascade),("glimmer","standard",standard)):
        tasks=plan(profile,"timed",model)["tasks"]
        require(len(raw)==len(tasks),"Unexpected schedule length")
        for task,item in zip(tasks,raw):
            for k,key in (("group","group"),("slot","slot"),("client","harness"),("limit_s","seconds")):
                require(str(task[k])==item[key],"Schedule drift")
            if model=="glimmer":
                original=cascade[int(item["slot"])-1]
                require(all(item[k]==original[k] for k in ("cascade_attempt","cascade_source_sha256","cascade_outcome","prompt_sha256")),
                        "Unmatched archive")
            result=item["cascade_outcome" if model=="cascade" else "glimmer_status"]
            require(result in ("accepted","infrastructure","timeout","skipped","token-limit",
                               "broken-pipe","model-id-rejection"),"Unknown historical outcome")
            elapsed=item[model+"_elapsed_s"]
            rows.append(dict(model=model,source_profile=profile,slot=task["slot"],group=task["group"],
                             client=task["client"],limit_s=task["limit_s"],status=result,
                             elapsed_s="" if elapsed=="unknown" else float(elapsed)))
    return rows


if __name__=="__main__":
    rows=extract(ROOT.parent/"macbench-comparison")
    with Path(sys.argv[1]).open("x",newline="") as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
