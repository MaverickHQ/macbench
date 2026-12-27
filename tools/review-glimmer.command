#!/bin/zsh -f
set -eu
umask 077
cd "${0:A:h}/.."
/usr/bin/python3 -IB - "$PWD" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from tools.abcbench.status import plans,base
from macbench.study.records import campaign,row
from macbench.study.operator import review_material
p=next(p for stage,p in plans(base(1),1) if stage=="A" and p["model"]=="glimmer")
task=p["tasks"][1]
root=campaign(p)
r=row(root,task)
if r["status"]!="review":
    sys.exit("No pending Glimmer analysis grade")
answer=review_material(root/task["slot"],task,r).read_text()
print("Glimmer · repeat 1 · human review")
print("".join(c for c in answer if c.isprintable() or c in "\n\t"))
print("0 missing or wrong, 1 partial, 2 accurate and specific.")
print("Architecture, scope, evidence, open tasks, usefulness. Return defers. Saved grades are final.")
PY
exec ./tools/bench.command review --repeat 1
