"""Single-owner controller for the A/B/C study. Does not modify the 1.4.1 packages."""
from contextlib import contextmanager
from pathlib import Path
import secrets
import signal
import sys
import time

from macbench.interactive import VERSION
from macbench.study import digest, plan, require
from macbench.study.bridge import connect_lab, sha
from macbench.study.context import cold_budget, estimate, verify_files, CATALOG
from .attribution import instrument, PROFILES, HEADER_OFF
from .lifecycle import BatchMachine as Machine
from macbench.study.operator import grade, locked, protocol, remaining, sequence
from macbench.study.records import campaign, now, read, row, write, TERMINAL
from macbench.study.report import save_report
from .probes import LEVELS, LIMIT, fit, probe, problem, tokenize

MODELS = ("glm","cascade","glimmer")
WINDOW = 12*3600
SEEDS = (1,2,3)
# Total B minutes -> maximum seconds per request.
BUDGETS = {99:180, 360:LIMIT}


class PairBudgetExceeded(Exception):
    """Insufficient time for another tokenization and a complete seed pair."""


def lite(model,repeat=1,context=32768,stage="A",profile="default"):
    p = plan("lite","timed",model,context,repeat=repeat)
    require(profile in PROFILES,"Unknown Claude profile")
    if profile!="default":
        p["claude_profile"]=profile
    if stage=="C":
        p["experiment"]="C"
    return p


def base(repeat):
    return campaign(lite("glm",repeat)).parent/"abc-v1"/str(repeat)


def budget_for(repeat,requested=None):
    path=base(repeat)/"plan.json"
    if path.exists():
        saved=read(path)["plan"].get("b_minutes",360)
        require(requested in (None,saved),"B budget already fixed. Choose a new --repeat to change it")
        requested=saved
    minutes=360 if requested is None else requested
    require(minutes in BUDGETS,"Unknown B budget")
    return minutes


def source_for(repeat,requested=None):
    path=base(repeat)/"plan.json"
    if path.exists():
        saved=read(path)["plan"].get("a_repeat",repeat)
        require(requested in (None,saved),"Different A baseline already fixed")
        return saved
    require(requested is None or 1<=requested<repeat,"Choose an earlier A repeat")
    return repeat if requested is None else requested


def profile_for(repeat,requested=None):
    path=base(repeat)/"plan.json"
    if path.is_file():
        saved=read(path)["plan"].get("claude_profile","default")
        require(requested in (None,saved),"Claude profile fixed for this repeat. Choose a fresh repeat")
        requested=saved
    require(requested is None or requested in PROFILES,"Unknown Claude profile setting")
    return requested or "default"


def baseline(source,profile="default"):
    """Bind the three original campaigns. Only subsequent human scores may change."""
    old=read(base(source)/"plan.json")
    require(profile_for(source)==profile,
            "A and C require the same Claude setting. Start a fresh run without --reuse-a")
    plans=[lite(m,source,profile=profile) for m in MODELS]
    require(old["plan"]["comparison"]==[digest(p) for p in plans] and
            old["plan"]["catalog"]==digest(CATALOG),"Different A baseline")
    rows=[]
    for p in plans:
        root=campaign(p)
        require(read(root/"plan.json")==p and read(root/"session.json")["cleanup"]=="verified",
                "Original A campaign or cleanup unresolved")
        for t in p["tasks"]:
            r=row(root,t)
            require(r.get("protocol_hash")==old["protocol"] and
                    (r["status"] in TERMINAL or (r["status"]=="review" and t["slot"]=="L2")),
                    "Original A task incomplete or changed")
            if r["status"] in ("review","scored"):
                require(sha(root/t["slot"]/"answer.txt")==r["submission_hash"],"A answer changed")
                r=dict(r,status="review")
                for key in ("score","rubric","updated"):
                    r.pop(key,None)
            rows.append(r)
    return digest([old,rows])


def signature(repeat,minutes=None,source=None,profile=None):
    mode=profile_for(repeat,profile)
    minutes=budget_for(repeat,minutes)
    a=source_for(repeat,source)
    files = sorted(Path(__file__).parent.glob("*.py"))
    files.append(Path(__file__).resolve().parent.parent/"abc_main.py")
    return dict(schema="abc-3",claude_profile=mode,version=VERSION,repeat=repeat,a_repeat=a,
                a_evidence=baseline(a,mode) if a!=repeat else None,
                sources={f.name:sha(f) for f in files},catalog=digest(CATALOG),
                models=list(MODELS),contexts=list(LEVELS),seeds=list(SEEDS),
                b_minutes=minutes,probe_s=BUDGETS[minutes],capacity_s=minutes*60//len(MODELS),window_s=WINDOW,selection="largest complete level",
                comparison=[digest(lite(m,a,profile=mode)) for m in MODELS])


def clean(folder):
    path = folder/"session.json"
    if path.exists():
        require(read(path)["cleanup"]=="verified","Check the unresolved lease and session receipt")


def scratch(parent):
    folder = parent/("session-"+secrets.token_hex(8))
    folder.mkdir(parents=True,mode=0o700)
    return folder


def selected(levels,limit=LIMIT):
    """Only an unbroken sequence of six verified requests per level qualifies."""
    best = None
    for n in LEVELS:
        state = levels.get(str(n))
        if not state or state["status"]!="passed":
            break
        verify_level(state,n,limit)
        best = n
    return best


def verify_level(state,n,limit=LIMIT):
    expected = [(seed,k) for seed in SEEDS for k in ("cold","warm")]
    rows = state["rows"]
    require([(r["seed"],r["condition"]) for r in rows]==expected,"Invalid capacity pairs")
    for r in rows:
        prompt = n-4096
        require(r["status"]=="passed" and r["checks"]==[True]*4
                and 0<=r["elapsed_s"]<=limit and r["actual"]==r["rendered"]
                and prompt*.99<=r["actual"]<=prompt and type(r["cached"]) is int
                and (r["cached"]==0 if r["condition"]=="cold" else
                     r["actual"]*.8<=r["cached"]<=r["actual"]),"Invalid capacity pass")


@contextmanager
def stop_signals():
    prior = {}
    def stop(*_):
        raise KeyboardInterrupt
    try:
        for sig in (signal.SIGTERM,signal.SIGHUP):
            prior[sig]=signal.signal(sig,stop)
        yield
    finally:
        for sig,handler in prior.items():
            signal.signal(sig,handler)


class Bench:
    def __init__(self,repeat,minutes=None,source=None,profile=None):
        self.repeat = repeat
        self.root = base(repeat)
        self.plan = signature(repeat,minutes,source,profile)
        self.profile = self.plan["claude_profile"]
        self.a_repeat = self.plan["a_repeat"]
        self.limit = self.plan["probe_s"]
        self.identity = None
        self.binding = None
        self.deadline = None

    def progress(self,status,detail):
        write(self.root/"status.json",dict(status=status,detail=detail,at=now()))
        print(now(),status,detail,flush=True)

    def ready(self,p,folder):
        lab = instrument(connect_lab(p))
        require(signature(self.repeat)==self.plan,"Controller changed")
        require(not (lab.c.ROOT/"film-atlas-review/restore-pending.json").exists(),
                "Restore Glimmer before this study")
        require(self.binding==protocol(lab),"Study protocol changed")
        verify_files(p["model"])
        lab.preflight(folder,False)
        machine = Machine(lab,folder)
        device = machine.device
        identity = (device.host,device.session)
        if self.identity is None:
            self.identity=identity
        require(identity==self.identity,"Mac or oMLX session changed")
        return lab,machine

    def check_room(self,machine):
        # A keeps the standard full-prompt warning. B and C require the full forecast.
        device = machine.device
        cfg = read(Path.home()/".omlx/settings.json")
        tier = machine.settings.guard_tier(cfg)
        machine.settings.verify_guard(tier)
        machine.c.pf.lease_free()
        device.engine.idle([])
        s = device.read(4)
        require(s["pressure"]=="normal" and s["ac"] and s["local"] and not s["foreign"]
                and s["host"]==device.host and s["session"]==device.session,"Host guard")
        return min(s["available"],machine.settings.prefill_budget(s["ceiling"],tier))

    def window(self,machine,budget):
        require(self.deadline is not None and self.deadline-time.monotonic()>budget+480,
                "Window ending. Resume with a fresh start for remaining work")
        machine.window_end=self.deadline
        machine.remaining_budget=budget

    def preflight(self):
        for model in MODELS:
            p=lite(model,self.a_repeat,profile=self.profile)
            folder=scratch(self.root/"checks"/model)
            lab,machine=self.ready(p,folder)
            if self.profile in HEADER_OFF:
                lab.control(folder)
            machine.check()
            clean(campaign(p))
            remaining(campaign(p),p)
            for n in LEVELS:
                folder=self.root/"B"/model/str(n)
                clean(folder)
                if (folder/"level.json").exists():
                    require(read(folder/"level.json")["status"]!="inflight",
                            "Unresolved probe. Preserve it and use a new repeat")
                tuned=lite(model,self.repeat,n,"C",self.profile)
                clean(campaign(tuned))
                remaining(campaign(tuned),tuned)
            print("PASS",model,"native controls, checkpoint, idle host and 32K admission")
        write(self.root/"preflight.json",dict(at=now(),plan=digest(self.plan),protocol=self.binding))

    def coding(self,stage,model,n):
        p=lite(model,self.repeat,n,stage,self.profile)
        root=campaign(p)
        with locked(root):
            clean(root)
            if (root/"plan.json").exists():
                require(read(root/"plan.json")==p,"Coding plan mismatch")
            else:
                write(root/"plan.json",p)
            for t in p["tasks"]:
                item=row(root,t)
                require(item["status"]=="planned" or item.get("protocol_hash")==self.binding,
                        "Existing task protocol mismatch")
            tasks=remaining(root,p)
            while tasks:
                self.progress("running",f"{stage} {model} · {n} · starting {tasks[0]['slot']}")
                folder=scratch(root)
                lab,machine=self.ready(p,folder)
                if stage=="C":
                    machine.device.floor=cold_budget(model,n)["cold_peak_bytes"]
                    require(self.check_room(machine)>=machine.device.floor,
                            "C no longer fits. Restore memory headroom before resuming")
                for t in tasks:
                    slot=root/t["slot"]
                    if slot.exists():
                        require(not (slot/"state.json").exists(),"Unexpected task state")
                        slot.rename(folder/("unstarted-"+t["slot"]))
                self.window(machine,sum(t["limit_s"] for t in tasks))
                with machine.session(root):
                    sequence(root,lab,machine,tasks)
                clean(root)
                require(not machine.device.failure and not machine.device.inflight,"Ambiguous cleanup")
                pending=remaining(root,p)
                require(len(pending)<len(tasks),"No coding progress")
                tasks=pending
            if any(row(root,t)["status"]=="awaiting_grade" for t in p["tasks"]):
                lab=connect_lab(p)
                require(protocol(lab)==self.binding,"Grading protocol changed")
                grade(root,lab,True)
            if stage=="A":
                save_report(root,p)
            return row(root,p["tasks"][0])["status"]=="accepted"

    def level(self,model,n,folder):
        clean(folder)
        file=folder/"level.json"
        data=read(file) if file.exists() else dict(context=n,rows=[],status="planned")
        if data["status"]!="planned":
            require(data["status"] in ("passed","failed","budget","unsupported","time_budget"),
                    "Unresolved probe. Preserve it and use a new repeat")
            return data
        def finish(status):
            data["status"]=status
            write(file,data)
            return data
        if self.capacity_end-time.monotonic() < 2*self.limit+480:
            return finish("time_budget")
        if estimate(model,n)["status"]!="unmeasured":
            return finish("unsupported")
        self.progress("running",f"B {model} · {n} · checking full prompt")
        p=lite(model,self.repeat,n)
        lab,machine=self.ready(p,scratch(folder))
        room=self.check_room(machine)
        risk=cold_budget(model,n,room)
        data.update(available_bytes=room,forecast_bytes=risk["cold_peak_bytes"])
        if risk["cold_shortfall_bytes"]:
            return finish("budget")
        # A seed pair is indivisible. Never restart a previously issued request.
        require(len(data["rows"]) in (0,2,4),"Unresolved capacity pair")
        if self.capacity_end-time.monotonic() < 2*self.limit+480:
            return finish("time_budget")
        machine.device.floor=risk["cold_peak_bytes"]
        self.window(machine,2*self.limit)
        machine.window_end=min(self.deadline,self.capacity_end)
        with machine.session(folder):
            for seed in SEEDS[len(data["rows"])//2:]:
                until=min(machine.device.authorized_until,self.capacity_end-180)
                if until-time.monotonic()<=2*self.limit+120:
                    finish("time_budget")
                    break
                nonce=secrets.token_hex(16)
                def content(lines,warm):
                    return problem(seed,nonce,lines,warm)
                def count(k,w):
                    if until-time.monotonic()<=2*self.limit+90:
                        raise PairBudgetExceeded
                    return tokenize(lab,content(k,w)[0])
                try:
                    lines,sizes=fit(n-4096,count)
                except PairBudgetExceeded:
                    finish("time_budget")
                    break
                if until-time.monotonic()<=2*self.limit+60:
                    finish("time_budget")
                    break
                for warm in (False,True):
                    condition="warm" if warm else "cold"
                    self.progress("running",f"B {model} · {n} · seed {seed} {condition}")
                    prompt,expected=content(lines,warm)
                    finish("inflight")
                    r=probe(lab,machine,prompt,expected,sizes[int(warm)],warm,limit=self.limit)
                    r.update(seed=seed,prompt_hash=digest(prompt),lines=lines,nonce=nonce)
                    data["rows"].append(r)
                    print("Probe",condition,r["status"],r["elapsed_s"],"seconds",flush=True)
                    if r["status"] not in ("passed","incorrect"):
                        finish("failed")
                        break
                    finish("inflight")
                if any(r["status"]!="passed" for r in data["rows"]):
                    finish("failed")
                    break
                finish("planned" if seed!=SEEDS[-1] else "passed")
        clean(folder)
        require(not machine.device.failure and not machine.device.inflight,"Unsettled probe")
        return data

    @contextmanager
    def capacity_clock(self,model):
        """Charge setup, probing and cleanup. Resume never replenishes elapsed B time."""
        path=self.root/"B"/"timing.json"
        clock=read(path) if path.exists() else {}
        require(all(k in MODELS and type(v) in (float,int) and v>=0 for k,v in clock.items()),
                "Unresolved B timer. Check prior cleanup before using a new repeat")
        spent=clock.get(model,0)
        total=self.plan["b_minutes"]*60
        left=max(0,min(self.plan["capacity_s"]-spent,total-sum(clock.values())))
        start=time.monotonic()
        self.capacity_end=min(start+left,self.deadline-3*(1980+600))
        # Interrupted writes or a killed process may never grant a second allocation.
        clock[model]=None
        write(path,clock)
        try:
            yield
        finally:
            clock[model]=spent+max(0,time.monotonic()-start)
            write(path,clock)

    def phases(self):
        if self.a_repeat==self.repeat:
            for model in MODELS:
                self.coding("A",model,32768)
        else:
            require(baseline(self.a_repeat,self.profile)==self.plan["a_evidence"],"A evidence changed")
            self.progress("running",f"Reusing verified A from repeat {self.a_repeat}")
        # B exercises the engine directly. C runs its own client qualification.
        choices={}
        for model in MODELS:
            levels={}
            with self.capacity_clock(model):
                for n in LEVELS:
                    data=self.level(model,n,self.root/"B"/model/str(n))
                    levels[str(n)]=data
                    if data["status"]!="passed":
                        self.progress("boundary",f"B {model} · {n} · {data['status']}")
                        break
            choices[model]=selected(levels,self.limit)
        write(self.root/"choices.json",choices)
        for model,n in choices.items():
            if n is None:
                self.progress("blocked",model+" C · no qualified capacity")
            else:
                self.coding("C",model,n)

    def start(self,check_only=False):
        require(VERSION=="1.4.1","Requires the reviewed MacBench 1.4.1 checkout")
        lab=connect_lab(lite("glm",self.repeat))
        self.binding=protocol(lab)
        if self.a_repeat!=self.repeat:
            require(read(base(self.a_repeat)/"plan.json")["protocol"]==self.binding,
                    "Different baseline protocol")
        spec=dict(plan=self.plan,protocol=self.binding)
        with locked(self.root),lab.c.resources.acquire(lab.c.STATE/"worker.lock"):
            path=self.root/"plan.json"
            if path.exists():
                require(read(path)==spec,"Bench code changed. Start a new repeat")
            else:
                write(path,spec)
            if not check_only and (self.root/"status.json").exists():
                require(read(self.root/"status.json")["status"]!="finished",
                        "Already finished. Use review or export, or --repeat for another experiment")
            self.preflight()
            if check_only:
                print("READY · no model operations")
                return
            require(sys.stdin.isatty() and sys.stdout.isatty(),"Start from Mac Terminal")
            print("Exclusive 12h maximum · GLM, Cascade, Glimmer in order · no Docker")
            print("Run",self.repeat,"· preflight plan",digest(spec)[:12])
            for alias in MODELS:
                print(alias,CATALOG[alias]["id"],CATALOG[alias]["revision"][:12])
            if self.a_repeat!=self.repeat:
                print("Reusing A from repeat",self.a_repeat,"· no A tasks will run")
            else:
                print("A 32K timed Lite")
            print("Claude profile for A and C ·",self.profile,"· sandbox only")
            print("B synthetic cold/warm ladder",LEVELS)
            print("B",self.plan["b_minutes"],"min total ·",self.plan["capacity_s"]//60,
                  "min per model ·",self.limit,"seconds per request · text only")
            print("C timed Lite at largest verified B level · up to 33 min per Lite run")
            print("Temporary settings, load, inference, sandboxed work, grade, unload and restore.")
            print("Includes automatic same-model recovery and model changes after verified cleanup.")
            print("No retries of started tasks. Ctrl-C stops. Human scoring deferred.")
            code="RUN ABC "+secrets.token_hex(3)
            issued=time.monotonic()
            if input("Type "+code+" or press Return to defer: ")!=code or time.monotonic()-issued>120:
                print("Deferred. No model operations.")
                return
            self.deadline=time.monotonic()+WINDOW
            write(self.root/("start-"+secrets.token_hex(6)+".json"),
                  dict(at=now(),approved=digest(spec),window=WINDOW))
            try:
                with stop_signals():
                    self.phases()
            except BaseException as exc:
                self.progress("hold",type(exc).__name__+" · inspect receipts before resuming")
                raise
            self.progress("finished","Automated phases ended · inspect skipped levels and pending reviews")
