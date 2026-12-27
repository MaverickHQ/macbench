"""Operator-only bridge to the pinned, separately provisioned Mac lab.

One foreground CLI process owns the existing sandbox relay for the session.
Neither the local API key nor the real project folder enters the client.
"""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json
import os
import secrets
import sys
import time

from . import ANALYSIS, digest, require, DOCKER
from .context import CATALOG
from .diagnostics import Capture, cache_metrics
from .records import now

LAB_SHA = "e3da442b4787300eb5da88afc3fe082bf7b6641c8de71b20a26ed75428e74443"
HINT = ("Keep tool output compact. Inspect relevant sections, avoid duplicate reads, "
        "and reserve room for the answer. ")


def instructions(text):
    for old, new in (
        ("Use the first five minutes for orientation and the final five for tests and reporting.\n", ""),
        ("Use date -u for time if needed. ", ""), (" You have 30 minutes.", ""),
        (" You have 20 minutes.", ""),
        ("Run sequentially with a separate 30-minute generation budget per client.", "Run sequentially."),
        ("outside the timed session", "after handoff"), ("during timed sessions", "during sessions")):
        text = text.replace(old, new)
    return text


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def connect_lab(p):
    default = Path(__file__).resolve().parents[3]
    root = Path(os.environ.get("MACBENCH_LAB_ROOT",default)).resolve()
    folder = root/"macbench-comparison"
    pin = folder/"option-a.lock.json"
    require(pin.is_file() and sha(pin)==LAB_SHA, "Provision the pinned local Mac lab (MACBENCH_LAB_ROOT)")
    # Check private code before importing it. Never import a file from a trial.
    for name, expected in json.loads(pin.read_text())["sources"].items():
        if name.endswith(".py") and "SWE-bench/" not in name:
            path = root/name
            require(path.resolve()==path and sha(path)==expected, "Mac lab changed: "+name)
    sys.path.insert(0,str(folder/"option_a"))
    import core as c
    import profiles, trials, graders
    profile = profiles.Profile("standard" if p["profile"]=="standard" else
                               "full" if p["profile"]=="full" else "quick")
    profile.name = p["profile"]
    profile.watchlist = any(t["group"].startswith("P08") for t in p["tasks"])
    if p["profile"]=="native":
        profile.groups = ("P08G","Test C")
    elif p["profile"]=="lite":
        profile.groups = ("Test C",)
    c.static(profile)
    for t in p["tasks"]:
        if t["slot"].isdigit():
            ref = c.ROWS[int(t["slot"])-1]
            require((ref["group"],ref["harness"],int(ref["seconds"])) ==
                    (t["group"],t["client"],t["reference_s"]), "Historical task drift")
    return Lab(p,c,profile,trials,graders)


class DryRoute(Exception):
    pass


def signals(folder, job):
    requests = job.get("requests",[])
    data = dict(requests=len(requests), tools=sum(m.get("tools",0) for m in requests),
                peak_input=max((m["input"] for m in requests if m.get("input") and m.get("terminal") and m.get("http")==200),default=None),
                first_response_s=job.get("first_response_s"))
    if requests and all(type(m.get("output")) is int for m in requests):
        data["output_tokens"] = sum(m["output"] for m in requests)
    data.update(cache_metrics(requests))
    data["loop_chars"] = max((m.get("loop_chars",0) for m in requests),default=0)
    if (folder/"partial.txt").is_file():
        data["partial_bytes"] = (folder/"partial.txt").stat().st_size
    events = folder/"events.jsonl"
    seen = set()
    if events.exists():
        if job["agent"] == "claude":
            data.update(tool_errors=0,tool_result_chars=0,duplicate_reads=0)
        for line in events.read_text().splitlines():
            e = json.loads(line)
            if e["kind"]=="file" and e["path"].startswith("/work/"):
                data.setdefault("first_edit_s", e["seconds"])
            if e["kind"]=="claude_tool":
                r = e["record"]
                if r["type"]=="tool_result":
                    data["tool_errors"] += int(bool(r.get("is_error")))
                    data["tool_result_chars"] += len(str(r.get("content","")))
                elif r.get("name")=="Read":
                    key = digest(r.get("input",{}))
                    data["duplicate_reads"] += int(key in seen)
                    seen.add(key)
    return data


class Lab:
    def __init__(self, p, core, profile, trials, graders):
        self.p,self.c,self.profile,self.trials,self.graders = p,core,profile,trials,graders
        self.model = CATALOG[p["model"]]["id"]

    def prepare(self, folder, t):
        c = self.c
        work = folder/"work"
        group = t["group"]
        git = None
        files = None
        if group in DOCKER:
            work,git = c.workspace(folder,group)
            fixture = c.PLAN["fixtures"][group]
            prompt = HINT+instructions(c.prompt(group))
        elif group=="qualification":
            token = secrets.token_hex(10)
            files = {"token.txt":token.encode(),"input.txt":b"replace me","check.mjs":c.p08f.CHECK}
            prompt = c.p08f.PROBE
            fixture = digest([prompt,sha_bytes(c.p08f.CHECK)])
            c.repair.stage(files,work)
        else:
            if group=="analysis":
                # Pinned clean export, no personal paths, duplicate documents or live repo access.
                files = c.atlas.reference()
                require(c.repair.fingerprint(files)==c.repair.CLEAN,"Review fixture changed")
                prompt = HINT+ANALYSIS
                # The archive contains setup and implementation instructions.
                # Keep its technical documentation, override conflicting actions.
                files = {**files, "AGENTS.md":prompt.encode()}
            else:
                files = c.files_for(group)
                prompt = HINT+instructions(c.prompt(group))
                files["AGENTS.md"] = instructions(files["AGENTS.md"].decode()).encode()
            c.repair.stage(files,work)
            fixture = c.repair.fingerprint(files)
        client = t["client"]
        env = c.environment(folder,work,client,group not in DOCKER,group=="qualification")
        if client=="codex":
            config = Path(env["CODEX_HOME"])/"config.toml"
            text = config.read_text()
            require(text.startswith("model_context_window = 16384\n"),"Codex configuration drift")
            config.write_text(text.replace("model_context_window = 16384",
                                            "model_context_window = "+str(self.p["context"]),1))
        job = dict(id=folder.name, agent=client, model=self.model, group=group, execution="native",
                   image=c.PLAN["duration_image"], requests=[],single_agent=True,
                   revision=CATALOG[self.p["model"]]["revision"], timeout=t["limit_s"] or 0,
                   prompt_hash=sha_bytes(prompt.encode()),fixture_hash=fixture)
        return job, (work,env,git,files,prompt)

    @contextmanager
    def route(self, device, job):
        c,t = self.c,self.trials
        previous = c.b.relay,c.b.observe,c.b.connect,t.ID
        t.ID = self.model
        capture = Capture()

        def observe(line, metrics):
            t.observe(line, metrics)
            capture.observe(line,metrics)
            if "first_response_s" not in job and line.startswith(b"data:"):
                job["first_response_s"] = round(time.monotonic()-job["_start"],3)

        def relay(msg, send, j):
            path = t.normalize(msg,j)
            if device is None:
                if path == t.COUNT:
                    send(dict(status=200,type="application/json",chunk="eyJpbnB1dF90b2tlbnMiOjEwfQ=="))
                    send(dict(done=True))
                    return
                raise DryRoute()
            require(device.allowed(),"Lost worker heartbeat")
            device.check_profile()
            body = msg["body"]
            if path == t.COUNT:
                return t.RELAY(msg,send,j)
            # Medium requested where supported. Do not claim a common effective effort.
            if self.p["model"]=="glm":
                body["chat_template_kwargs"] = {"enable_thinking":True}
            with c.single.TRAFFIC:
                require(not device.inflight,"Concurrent traffic")
                device.requests += 1
                device.inflight = True
            capture.new_response()
            count = len(j["requests"])
            issued_at = now()
            try:
                t.RELAY(msg,send,j)
                last = j["requests"][-1]
                require(last.get("http")==200 and last.get("identity") and last.get("terminal")
                        and not last.get("errors"),"Invalid local response")
            except BaseException:
                t.settle(device)
                raise
            else:
                with c.single.TRAFFIC:
                    device.inflight = False
            finally:
                if len(j["requests"])==count+1:
                    j["requests"][-1]["issued_at"] = issued_at

        try:
            c.b.relay,c.b.observe,c.b.connect = relay,observe,t.connection if device else None
            yield
        finally:
            c.b.relay,c.b.observe,c.b.connect,t.ID = previous
            if device is not None:
                self.capture = capture

    def run(self, folder, job, setup, device):
        work,env,_,_,prompt = setup
        self.capture = None
        with self.route(device,job):
            self.c.b.agent_run(folder,work,job,prompt,job["timeout"],env)
        require(job.get("mount_verified") and job.get("agent_exit")==0 and job["requests"]
                and self.c.VERSIONS[job["agent"]] in job["version"],"Client did not hand off cleanly")

    def preflight(self, folder, docker):
        if docker:
            controls = folder/"docker"
            controls.mkdir()
            self.graders.docker_checks(controls,self.profile)
        for client in sorted({t["client"] for t in self.p["tasks"]}):
            if self.p["docker"]:
                plain = folder/("plain-"+client)
                w,_ = self.c.workspace(plain,"duration")
                self.c.environment(plain,w,client,False)
            d = folder/client
            d.mkdir()
            job,setup = self.prepare(d,dict(client=client,group="qualification",limit_s=60))
            try:
                self.run(d,job,setup,None)
            except DryRoute:
                require(job.get("mount_verified") and self.c.VERSIONS[client] in job["version"],
                        "Unverified sandbox route")
            else:
                raise ValueError("Client failed route probe")
        self.graders.node_checks(folder,self.profile)

    def seal(self, folder, job, setup):
        c = self.c
        work,_,git,files,_ = setup
        group = job["group"]
        if group=="qualification":
            c.p08f.verify_probe(work,files["token.txt"].decode(),job,(folder/"events.jsonl").read_text())
            return job["fixture_hash"]
        if group=="analysis":
            require(c.atlas.snapshot(work,files,False)==files,"Review changed the project")
            lines = (folder/"agent.log").read_text().splitlines()
            answer = None
            for line in lines:
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if isinstance(msg,dict) and msg.get("type")=="result" and not msg.get("is_error"):
                    answer = msg.get("result")
            require(isinstance(answer,str) and answer.strip(), "No analysis returned")
            (folder/"answer.txt").write_text(answer)
            return sha(folder/"answer.txt")
        if group in DOCKER:
            return self.trials.freeze(folder,dict(group=group),job,git)
        if group=="Test C":
            candidate = c.repair.verify_scope(files,work)
            canonical = {**c.repair.regressed(c.atlas.reference()),c.repair.MODULE:candidate}
        else:
            canonical = c.atlas.snapshot(work,files,True)
            canonical["AGENTS.md"] = c.files_for(group)["AGENTS.md"]
        c.repair.stage(canonical,folder/"sealed")
        return c.repair.fingerprint(canonical)

    def grade(self, folder, job, target):
        if job["group"]=="Astropy":
            path = folder/"predictions.jsonl"
            require(not path.is_symlink() and sha(path)==job["submission"] and
                    self.c.read(path)["model_name_or_path"]==self.model and
                    self.c.read(path)["instance_id"]==self.c.b.PILOT,"Patch mismatch")
            return self.graders.swe(target,self.graders.images(),path),{}
        return self.graders.score(folder,job,target)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()
