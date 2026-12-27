"""Reconcile an already unloaded Glimmer 24K timeout. Never load or unload."""
import re
from macbench.host import empty
from macbench.study import digest,require
from macbench.study.bridge import connect_lab
from macbench.study.machine import Machine
from macbench.study.operator import locked,protocol
from macbench.study.records import read,now,write
from .bench import base,lite

ORIGINAL=dict(max_context_window=16384,max_tokens=4096,skip_vision_encoder=True)
TEMPORARY=dict(ORIGINAL,max_context_window=24576)


def evidence(root):
    folder=root/"B"/"glimmer"/"24576"
    receipt=read(folder/"session.json")
    name=receipt["session"]
    require(re.fullmatch("session-[a-f0-9]{16}",name) and receipt["cleanup"]=="uncertain"
            and read(root/"status.json")["status"]=="hold","Expected held 24K session")
    session=folder/name
    require(session.resolve()==session and read(session/"receipt.json")==receipt,
            "Mismatched cleanup receipts")
    level=read(folder/"level.json")
    require(level["context"]==24576 and level["status"]=="failed"
            and level["rows"][-1]["status"]=="timeout","Expected timed-out 24K probe")
    lease=read(session/"lease.json")
    require(lease["source"]==ORIGINAL and lease["target"]==TEMPORARY,
            "Unexpected source or target profile")
    return session,lease


def reconcile(machine,lease):
    io=machine.device
    host=machine.host
    token=lease["token"]
    require(machine.target==TEMPORARY and lease["source"]==ORIGINAL
            and lease["target"]==TEMPORARY,"Unknown profile transition")
    io.owner=token
    def sample(timeout):
        s=io.read(min(4,timeout))
        require(s["fresh"] and s["owner"]==token and s["session"]==io.session
                and s["host"]==io.host and s["local"] and not s["foreign"]
                and s["pressure"]=="normal" and empty(s),"Recovery requires unchanged idle Mac")
        return s

    with host.store.transaction() as db:
        retained=db.execute("SELECT * FROM lease").fetchone()
        verified=db.execute("SELECT 1 FROM verified WHERE token=? AND session=?",
                            (token,io.session)).fetchone()
    if retained:
        require(retained["token"]==token and retained["model"]==machine.model and
                retained["session"]==io.session and retained["intent"] and
                retained["alert"]=="cleanup-required","Different lease, model or server session")
    else:
        require(verified,"No matching lease or verified receipt")

    def restore(timeout):
        sample(timeout)
        actual=machine.profile()
        require(actual in (ORIGINAL,TEMPORARY),"Settings changed since timeout")
        if actual!=ORIGINAL:
            machine.change(TEMPORARY,ORIGINAL)
        require(machine.profile()==ORIGINAL,"Original profile not restored")
        return sample(timeout)

    sample(4)
    require(host.reconcile(token,sample,final_check=restore),"Lease retained. Inspect Glimmer and oMLX")
    sample(4)
    require(machine.profile()==ORIGINAL,"Profile verification failed")
    with host.store.transaction() as db:
        require(not db.execute("SELECT 1 FROM lease").fetchone() and
                db.execute("SELECT 1 FROM verified WHERE token=? AND session=?",
                           (token,io.session)).fetchone(),"Unconfirmed lease release")


def recover(repeat):
    root=base(repeat)
    p=lite("glimmer",repeat,24576)
    lab=connect_lab(p)
    with locked(root),lab.c.resources.acquire(lab.c.STATE/"worker.lock"):
        spec=read(root/"plan.json")
        require(spec["protocol"]==protocol(lab) and spec["plan"]["repeat"]==repeat,
                "Original study protocol changed")
        session,lease=evidence(root)
        print("Checking original oMLX session and idle Glimmer · no load or inference")
        machine=Machine(lab,session)
        reconcile(machine,lease)
        path=root/"recovery.json"
        if not path.exists():
            write(path,dict(at=now(),session=session.name,lease_digest=digest(lease),
                            restored=ORIGINAL,cleanup="verified"))
        print("PASS verified empty engine, restored 16K/4K text profile and released lease")
