"""Assemble the Lite publication and original Lite appendix for local review."""
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_repair_study import ROOT, archive_rights, build, sha

SUITE=ROOT/"studies/suite"
FILES="figures/README.md publication.html.in measures.py figures/05-delivery.png figures/06-recall.png dashboard.html.in compose.py figures.py reports/01-client.md reports/02-analysis.md reports/03-repair.md figures/01-outcomes.png figures/02-analysis.png figures/03-repair.png figures/04-summary.png DATASET.md tasks.json SUBSTACK.md CONFIG.md published.py extension.csv results.csv freeze_lite.py lite.py judge.py packet.py test_lite.py METHOD.md experiment.json status.html README.md PAPER.md COVERAGE.md history.csv schedule.csv suite.py test_suite.py runner.py test_runner.py baseline.py baseline.json".split()


def package():
    data={name:(SUITE/name).read_bytes() for name in FILES}
    data["LICENSE"]=(ROOT/"LICENSE").read_bytes()
    data["RIGHTS.md"]=archive_rights()
    data["CITATION.cff"]=(ROOT/"CITATION.cff").read_bytes()
    data["macbench.png"]=data["source/docs/images/macbench.png"]=(ROOT/"docs/images/macbench-banner.png").read_bytes()
    with zipfile.ZipFile(io.BytesIO(build())) as original:
        for name in original.namelist():
            rel=name.split("/",1)[1]
            if rel=="SHA256SUMS":
                continue
            data[rel if rel.startswith("source/") else "lite/"+rel]=original.read(name)
    for name in ("tools/collect_history.py","tools/review-glimmer.command"):
        data["source/"+name]=(ROOT/name).read_bytes()
    data["lite/README.md"]=data["lite/README.md"].replace(b"(cd source &&",b"(cd ../source &&")
    for name,raw in data.items():
        if b"/Users/" in raw or b"BEGIN PRIVATE KEY" in raw:
            raise ValueError(name)
    data["SHA256SUMS"]="".join(sha(data[n])+"  "+n+"\n" for n in sorted(data)).encode()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as archive:
        for name,raw in sorted(data.items()):
            info=zipfile.ZipInfo("MacBench-Suite/"+name)
            info.create_system=3
            info.external_attr=(0o100755 if name.endswith(".command") else 0o100644)<<16
            archive.writestr(info,raw)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(buf) as archive:
            archive.extractall(tmp)
        root=Path(tmp)/"MacBench-Suite"
        for name,raw in data.items():
            if (root/name).read_bytes()!=raw:
                raise ValueError(name)
        def run(*args,cwd=root):
            return subprocess.check_output([sys.executable,"-EB",*args],cwd=cwd)
        run("test_lite.py")
        run("-IB","measures.py")
        if run("-IB","published.py")!=data["results.csv"]:
            raise ValueError("Published comparison drift")
        run("-IB","packet.py","demo")
        run("-IB","lite.py","board","--out","board")
        run("test_suite.py")
        run("test_runner.py")
        run("baseline.py")
        run("runner.py","plan","--profile","lite","--harness","opencode","--model","glm")
        run("test_lab.py",cwd=root/"lite")
        for action,expected in (("plan","schedule.csv"),("replay","COVERAGE.md")):
            if run("suite.py",action)!=data[expected]:
                raise ValueError(action)
    return buf.getvalue()


if __name__=="__main__":
    content=package()
    target=ROOT/".local"/"research"/("MacBench-Suite-draft-"+sha(content)[:12]+".zip")
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not target.exists():
        with target.open("xb") as out:
            out.write(content)
    if target.read_bytes()!=content:
        raise ValueError("Bundle changed")
    print(target,sha(content))
