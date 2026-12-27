"""Build and verify the private review ZIP from an explicit file list."""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
STUDY=ROOT/"studies/repair"
FILES="""README.md DESIGN.md EVIDENCE.md PAPER.md RESULTS.md coding.csv levels.csv
probes.csv replay.py recall.py challenge.py test_lab.py""".split()
SOURCES="""tools/abc_main.py tools/bench.command tools/collect_lite.py tools/split_three.py
tools/restart_three.py tools/split-3.command tools/restart-3.command
tests/test_abc.py tests/test_abc_cleanup.py tests/test_abc_attribution.py tests/test_split_three.py
profiles/studies.json fixtures/repair.txt fixtures/check-repair.mjs""".split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive_rights():
    return (ROOT/"docs/RIGHTS.md").read_bytes().replace(b"(../LICENSE)", b"(LICENSE)")


def build():
    tracked=subprocess.check_output(["git","ls-files","macbench","tools/abcbench"],cwd=ROOT,text=True)
    code=SOURCES+[p for p in tracked.splitlines() if p.endswith(".py") or p=="macbench/study/checkpoints.json"]
    data={name:(STUDY/name).read_bytes() for name in FILES}
    data["LICENSE"] = (ROOT/"LICENSE").read_bytes()
    data["RIGHTS.md"] = archive_rights()
    for name in code:
        path=ROOT/name
        if path.is_symlink() or path.resolve()!=path:
            raise ValueError("Unexpected source path")
        data["source/"+name]=path.read_bytes()
    original=data["source/tools/abcbench/probes.py"]
    if original[original.index(b"def problem("):original.index(b"def body(")] not in data["recall.py"]:
        raise ValueError("Recall functions diverged")
    for name,body in data.items():
        if any(term in body for term in (b"/Users/",b"BEGIN PRIVATE KEY",b"sk-ant-",b"ghp_")):
            raise ValueError("Inspect "+name)
    data["SHA256SUMS"]="".join(sha(data[n])+"  "+n+"\n" for n in sorted(data)).encode()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as archive:
        for name,body in sorted(data.items()):
            info=zipfile.ZipInfo("MacBench-Repair/"+name)
            info.create_system=3
            info.external_attr=(0o100755 if name.endswith(".command") else 0o100644)<<16
            archive.writestr(info,body)
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(buf) as archive:
            archive.extractall(tmp)
        folder=Path(tmp)/"MacBench-Repair"
        for name,body in data.items():
            if (folder/name).read_bytes()!=body:
                raise ValueError(name)
        def run(*args,cwd=folder):
            return subprocess.check_output([sys.executable,"-EB",*args],cwd=cwd)
        run("test_lab.py")
        run("-m","unittest","discover","-s","tests",cwd=folder/"source")
        if run("replay.py")!=data["RESULTS.md"]:
            raise ValueError("Replay drift")
        run("challenge.py","../pilot","init","--candidate","Other","--revision","abc","--host","test","--runtime","mock")
        run("challenge.py","../pilot","status")
        run("recall.py","../pairs","generate","--context","16384","--lines","630","--deadline","180")
        run("recall.py","../pairs","score")
    return buf.getvalue()


if __name__=="__main__":
    content=build()
    target=ROOT/".local"/"research"/("MacBench-Repair-draft-"+sha(content)[:12]+".zip")
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not target.exists():
        with target.open("xb") as f:
            f.write(content)
    if target.read_bytes()!=content:
        raise ValueError("Existing archive differs")
    print(target,sha(content))
