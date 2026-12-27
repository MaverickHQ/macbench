"""Explicit foreground execution. Only run can enter a model session."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import secrets
import signal
import sys
import time

from . import digest, require, DOCKER, REGISTRY
from .bridge import connect_lab, LAB_SHA, sha, signals
from .context import estimate, verify_files
from .machine import Machine
from .diagnostics import RepetitionStop, rejection
from .report import save_report
from .records import read, write, row, update, now, TERMINAL


@contextmanager
def locked(root):
    os.umask(0o077)
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (root/"worker.lock").open("a") as handle:
        fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def protocol(lab):
    files = sorted(Path(__file__).parent.glob("*.py"))
    return digest(dict(lab=LAB_SHA, registry=REGISTRY, source={f.name:sha(f) for f in files},
                       catalog=sha(Path(__file__).with_name("checkpoints.json")),
                       clients=lab.c.VERSIONS, runtime="oMLX 0.8.8"))


def review_material(folder, task, record):
    if task["group"]=="analysis":
        answer = folder/"answer.txt"
        require(not answer.is_symlink() and sha(answer)==record["submission_hash"],"Answer changed")
        return answer
    target = folder/record["grade_folder"]/"candidate"
    shots = record["screens"]
    require(len(shots)==8 and all(Path(k).name==k and k.endswith(".png")
            and sha(target/k)==v for k,v in shots.items()),"Screenshot set changed")
    return target


def grade(root, lab, native_only):
    pending = [t for t in lab.p["tasks"] if row(root,t)["status"]=="awaiting_grade"]
    docker = any(t["group"] in DOCKER for t in pending)
    if docker and not native_only:
        checks = root/("docker-"+secrets.token_hex(5))
        checks.mkdir()
        lab.graders.docker_checks(checks,lab.profile)
    for t in pending:
        if native_only and t["group"] in DOCKER:
            continue
        folder = root/t["slot"]
        entry = row(root,t)
        require(entry["protocol_hash"]==protocol(lab) and sha(folder/"job.json")==entry["job_hash"],
                "Submission evidence drift")
        job = read(folder/"job.json")
        require(job["submission"]==entry["submission_hash"] and job["group"]==t["group"] and
                job["model"]==lab.model,"Wrong submission")
        target = folder/("grade-"+secrets.token_hex(5))
        target.mkdir()
        start = time.monotonic()
        passed,details = lab.grade(folder,job,target)
        write(target/"grade.json",dict(passed=passed,details=details))
        values = dict(grade_s=round(time.monotonic()-start,3),grade_folder=target.name)
        if t["group"]=="Test C":
            values.update({k:sum(x[k] for x in details["checks"].values()) for k in ("checked","wrong")})
            values["checks"] = values.pop("checked")
        if passed is None:
            require(t["group"].startswith("P08") and len(details)==8,"Missing browser evidence")
            values["screens"] = details
        else:
            require(type(passed) is bool,"Unresolved grade")
        update(root,t,"review" if passed is None else "accepted" if passed else "rejected",**values)


def rejected_tokens(job, start, end, logfile):
    return rejection(job,start,end,logfile).get("rejected_input")


def attempt(root, lab, machine, t):
    folder = root/t["slot"]
    folder.mkdir()
    job,setup = lab.prepare(folder,t)
    machine.poll()
    require(machine.device.authorized_until-time.monotonic() > (t["limit_s"] or 0)+30,
            "Session window ending. Resume unstarted slots in a fresh session")
    start = now()
    fields = dict(protocol_hash=protocol(lab), start=start, load_s=machine.load_s,
                  prompt_hash=job["prompt_hash"],fixture_hash=job["fixture_hash"])
    update(root,t,"running",**fields)
    print(start,t["slot"],t["client"],t["group"],t["limit_s"] or "untimed", flush=True)
    offset = len(machine.samples)
    begin = time.monotonic()
    outcome = "infrastructure"
    try:
        lab.run(folder,job,setup,machine.device)
        machine.poll()
        if t["limit_s"] and job["elapsed"]>t["limit_s"]:
            outcome = "timeout"
        else:
            try:
                job["submission"] = lab.seal(folder,job,setup)
            except ValueError:
                outcome = "qualification_failed" if t["group"]=="qualification" else "rejected"
            else:
                fields["submission_hash"] = job["submission"]
                outcome = {"qualification":"accepted","analysis":"review"}.get(t["group"],"awaiting_grade")
    except BaseException as exc:
        logfile = Path.home()/".omlx/logs/server.log"
        rejected = rejection(job,start,now(),logfile)
        fields.update(rejected)
        if machine.device.failure:
            outcome = "safety_stop"
            raise
        if isinstance(exc,TimeoutError) and str(exc)=="Agent time limit" and t["limit_s"]:
            outcome = "timeout"
        elif isinstance(exc,KeyboardInterrupt):
            outcome = "cancelled"
            raise
        elif isinstance(exc,RepetitionStop):
            outcome = "repetition"
        elif isinstance(exc,RuntimeError) and str(exc).startswith("oMLX HTTP 400 · memory guard"):
            outcome = "memory_guard"
        elif isinstance(exc,RuntimeError) and "HTTP 400" in str(exc) and rejected and "prefill_limit_gib" not in rejected:
            outcome = "context_limit"
        else:
            raise
    finally:
        fields.update(elapsed_s=job.get("elapsed",round(time.monotonic()-begin,3)),end=now())
        samples = machine.samples[offset:]
        if samples:
            fields.update(peak_host_bytes=max(s["memory"] for s in samples),
                peak_resident_bytes=max(s["resident"] for s in samples),
                swap_growth_bytes=max(0,max(s["swap"] for s in samples)-machine.device.start_swap))
        if outcome not in ("accepted","review","awaiting_grade"):
            capture = getattr(lab,"capture",None)
            if capture is not None:
                capture.save(folder)
        write(folder/"job.json",job)
        fields.update(signals(folder,job),job_hash=sha(folder/"job.json"))
        update(root,t,outcome,**fields)
        print(t["slot"],outcome,fields["elapsed_s"],"s",flush=True)
    return outcome


def remaining(root,p):
    tasks = []
    for t in p["tasks"]:
        state = row(root,t)["status"]
        require(state!="running","Unresolved interruption. Preserve this campaign and inspect its lease")
        if state=="planned":
            tasks.append(t)
        if t["group"]=="qualification" and state not in ("accepted","planned"):
            return []
    return tasks


def sequence(root, lab, machine, tasks):
    for t in tasks:
        try:
            result = attempt(root,lab,machine,t)
        finally:
            # Keep interruption evidence without turning a pre-start failure
            # or an unresolved running record into a completed campaign.
            if t["group"]=="qualification":
                gate = row(root,t)
                if gate["status"] in TERMINAL and gate["status"]!="accepted":
                    for skipped in tasks[1:]:
                        update(root,skipped,"blocked",protocol_hash=gate["protocol_hash"])
        if t["group"]=="qualification" and result!="accepted":
            break
        if result in ("memory_guard","repetition","context_limit"):
            return result


def supervise(root,lab,machine,tasks):
    """One owner window. No repeat attempts and no recovery from ambiguous failures."""
    end = time.monotonic()+lab.p["safety_window_s"]
    binding = protocol(lab)
    while tasks:
        machine.window_end = end
        machine.remaining_budget = sum(t["limit_s"] or t["reference_s"] for t in tasks)
        with machine.session(root):
            recovery = sequence(root,lab,machine,tasks)
        require(read(root/"session.json")["cleanup"]=="verified","Cleanup not verified")
        if not recovery:
            return
        pending = remaining(root,lab.p)
        if not pending:
            return
        require(len(pending)<len(tasks) and pending==tasks[-len(pending):],"Unexpected pending slots")
        require(not machine.device.failure and not machine.device.inflight,"Unsettled worker")
        require(end-time.monotonic()>lab.p["cleanup_reserve_s"]+210+(pending[0]["limit_s"] or 0),
                "Insufficient window for automatic continuation")
        print("Verified cleanup after", recovery, "· checking next independent slot",pending[0]["slot"],flush=True)
        folder = root/("session-"+secrets.token_hex(6))
        folder.mkdir()
        require(not (lab.c.ROOT/"film-atlas-review/restore-pending.json").exists(),"Pending restoration")
        verify_files(lab.p["model"])
        require(protocol(lab)==binding,"Protocol changed during recovery")
        lab.preflight(folder,False)
        fresh = Machine(lab,folder)
        require(fresh.device.host==machine.device.host and fresh.device.session==machine.device.session,
                "Host or server changed during recovery")
        machine,tasks = fresh,pending


def execute(action, root, p):
    try:
        return _execute(action,root,p)
    finally:
        if action in ("run","grade") and (root/"session.json").is_file():
            # A secondary report error must not hide an operational hold.
            failing = sys.exc_info()[0] is not None
            try:
                save_report(root,p)
            except Exception:
                if not failing:
                    raise
                print("Report unavailable. Inspect the session receipt.",file=sys.stderr)


def _execute(action, root, p):
    require(estimate(p["model"],p["context"])["status"]=="unmeasured",
            "Context exceeds model or tokenizer declaration. Use study context")
    lab = connect_lab(p)
    with lab.c.resources.acquire(lab.c.STATE/"worker.lock"):
        stamp = root/"plan.json"
        if stamp.exists():
            require(read(stamp)==p,"Plan changed")
        else:
            require(action!="grade","Unknown study")
            write(stamp,p)
        for task in p["tasks"]:
            previous = row(root,task)
            if previous["status"]!="planned":
                require(previous.get("protocol_hash")==protocol(lab),"Protocol changed. Use a new repeat")
        if (root/"session.json").exists():
            require(read(root/"session.json")["cleanup"]=="verified","Unresolved host cleanup")
        if action=="grade":
            grade(root,lab,False)
            return
        tasks = remaining(root,p)
        require(tasks,"No unstarted work. Check status, grade or review")
        folder = root/("session-"+secrets.token_hex(6))
        folder.mkdir()
        expected = dict(plan=digest(p),protocol=protocol(lab))
        if action=="run" and p["docker"]:
            require((root/"preflight.json").is_file(), "Complete Docker preflight for this plan first")
            receipt = read(root/"preflight.json")
            require(receipt["binding"]==expected and 0<=time.time()-receipt["at"]<86400,
                    "Repeat Docker preflight within 24 hours")
        require(not (lab.c.ROOT/"film-atlas-review/restore-pending.json").exists(),
                "Resolve pending Glimmer restoration in the original Terminal or use glimmer-32k.command --restore while idle")
        verify_files(p["model"])
        print("PASS checkpoint integrity")
        lab.preflight(folder, p["docker"] and action=="preflight")
        machine = Machine(lab,folder)
        state = machine.check()
        if action=="preflight":
            write(root/"preflight.json",dict(binding=expected,at=time.time(),host=state["host"]))
            print("PASS preflight · no model load or inference")
            return
        if p["docker"]:
            require(receipt["host"]==state["host"],"Different Mac")
        require(sys.stdin.isatty() and sys.stdout.isatty(),"Interactive owner start required")
        print(lab.model, p["profile"], p["mode"], p["context"], "context ·",p["output"],"output")
        print("Exclusive oMLX · temporary model settings, load, isolated local tasks, unload, restore.")
        print("After a memory, context or repetition stop, verified cleanup and rechecks may")
        print("reload this model for unstarted independent slots. No retries. Ctrl-C stops.")
        print("Remaining slots",[(t["slot"],t["limit_s"]) for t in tasks],
              "· seconds, None means untimed · 12h safety cap")
        phrase = "RUN "+secrets.token_hex(3)
        if input("Type "+phrase+" or Return to defer: ")!=phrase:
            print("Deferred. No model operations.")
            return
        for t in tasks:
            slot = root/t["slot"]
            if slot.exists():
                # Pre-start staging failed. Keep the abandoned folder for diagnosis.
                require(not (slot/"state.json").exists(),"Unexpected slot state")
                slot.rename(folder/("unstarted-"+t["slot"]))
        prior = signal.signal(signal.SIGTERM,lambda *_:signal.raise_signal(signal.SIGINT))
        try:
            supervise(root,lab,machine,tasks)
        finally:
            signal.signal(signal.SIGTERM,prior)
        grade(root,lab,True)
        print("Idle · verified cleanup. Use status for manual reviews and deferred Docker grades.")
