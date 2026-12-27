"""Mac lab lifecycle. Load only after the operator has confirmed the specific plan."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import threading
import time

from . import require
from .context import cold_budget, CATALOG, GIB
from .records import now, read, write


class Machine:
    def __init__(self, lab, folder):
        self.c,self.p,self.folder = lab.c,lab.p,folder
        self.model = lab.model
        self.spec = CATALOG[self.p["model"]]
        self.settings = self.c.settings
        self.target = dict(max_context_window=self.p["context"],max_tokens=self.p["output"])
        if self.p["model"]=="glimmer":
            self.target["skip_vision_encoder"] = True
        cfg = read(Path.home()/".omlx/settings.json")
        require(cfg["server"]["host"]=="127.0.0.1" and cfg["server"]["port"]==8000 and
                cfg["model"]["model_fallback"] is False, "Check loopback endpoint and fallback")
        self.host = self.c.single.Coordinator(self.c.ENDPOINT)
        self.device = self.c.single.Glimmer(folder,self.c.pf.CLIENT_HASH)
        self.device.check_profile = self.check_profile
        self.device.floor = cold_budget(self.p["model"],self.p["context"])["admission_bytes"]
        if self.p["model"]=="glimmer":
            # The reviewed text path skips the encoder. Retain the earlier 32K reserve.
            sizes = self.settings.sizing()
            require(sizes["vision"]==3843691520 and self.device.floor>=sizes["floor"]+2*GIB, "Glimmer sizing drift")
        self.samples = []
        self.done = threading.Event()

    def profile(self):
        rows = self.settings.request("GET",self.settings.ADMIN)["models"]
        match = [r for r in rows if r["id"] == self.model]
        require(len(match)==1, "Missing model")
        item = match[0]
        require(not item["pinned"] and not item["loaded"] and not item["is_loading"],
                "Unpin and unload the selected model first")
        expected = Path.home()/".omlx/models/mlx-community"/self.model
        require(Path(item["model_path"]).resolve()==expected, "Unexpected checkpoint path")
        live = item["settings"]
        saved = read(Path.home()/".omlx/model_settings.json")["models"][self.model]
        for conf in (live,saved):
            require(conf.get("trust_remote_code") is False and not any(conf.get(k) for k in
                ("model_alias","model_type_override","dflash_enabled","specprefill_enabled",
                 "forced_ct_kwargs","force_sampling","chat_template_kwargs","vlm_mtp_enabled")),
                "Unexpected remote code, acceleration or sampling override")
        require(all(live.get(k)==saved.get(k) for k in self.target),"Inconsistent saved settings")
        return {k:live.get(k) for k in self.target}

    def check_profile(self):
        saved = read(Path.home()/".omlx/model_settings.json")["models"][self.model]
        require(all(saved.get(k)==v for k,v in self.target.items()) and
                saved.get("trust_remote_code") is False, "Profile changed")
        require(self.settings.guard_tier(read(Path.home()/".omlx/settings.json"))==self.device.tier,
                "Memory guard changed")

    def check(self):
        cfg = read(Path.home()/".omlx/settings.json")
        self.device.tier = self.settings.guard_tier(cfg)
        self.settings.verify_guard(self.device.tier)
        self.c.pf.lease_free()
        status = self.device.engine.idle([])
        require(status["model_memory_used"]==0, "Unresolved model residency")
        self.source = self.profile()
        s = self.device.read(4)
        room = min(s["available"],self.settings.prefill_budget(s["ceiling"],self.device.tier))
        print("Usable %.2f GiB · required %.2f GiB" % (room/GIB,self.device.floor/GIB))
        risk = cold_budget(self.p["model"],self.p["context"],room,self.p["output"])
        write(self.folder/"memory.json",dict(risk,available_bytes=room))
        print("Uncached prefill · %d input tokens · %.2f GiB planned · %s" %
              (risk["input_budget"],risk["cold_peak_bytes"]/GIB,risk["calibration"]))
        if risk["cold_shortfall_bytes"]:
            print("WARNING · full input may exceed room by %.2f GiB · estimated input %d tokens" %
                  (risk["cold_shortfall_bytes"]/GIB,risk["cold_estimate_tokens"]))
        self.c.single.validate_state(self.device,s,True)
        return s

    def change(self, before, after):
        self.device.engine.idle([])
        require(self.profile()==before,"Changed model settings. Inspect before retrying")
        if before != after:
            result = self.settings.request("PUT",self.settings.ADMIN+"/"+self.model+"/settings",after)
            require(result.get("success") and result.get("model_id")==self.model and
                    not result.get("auto_reloaded"),"Ambiguous profile change")
        require(self.profile()==after,"Profile read-back failed")

    def poll(self):
        io = self.device
        require(io.watcher_ready(),io.failure or "Lost heartbeat")
        self.check_profile()
        sample = io.read(4)
        require(sample["session"]==io.session and sample["host"]==io.host and
                sample["runtime"]=="omlx", "Host or server changed")
        require(all(sample[k] is True for k in ("fresh","ac","permission","exclusive","local"))
                and not sample["foreign"] and sample["pressure"]=="normal"
                and sample["disk"]>=10*GIB, "Host guard")
        require(sample["models"]==[self.model] and sample["resident"]>0
                and sample["owner"]==io.owner, "Unexpected model residency")
        require(sample["swap"]<=io.start_swap+512*1024**2,"Swap growth exceeds 512 MiB")
        require(not io.failure and time.monotonic()<io.authorized_until,"Session safety stop")
        return {k:sample[k] for k in ("memory","swap","resident","available","active","queued")}

    def watch(self):
        while not self.done.wait(4):
            try:
                item = self.poll()
                self.samples.append(item)
                with (self.folder/"samples.jsonl").open("a") as f:
                    f.write(json.dumps(dict(at=now(),**item))+"\n")
                self.device.monitor_at = time.monotonic()
            except Exception as exc:
                if not self.done.is_set():
                    self.device.note_failure(str(exc),"monitor")
                    os.kill(os.getpid(),signal.SIGINT)
                return

    def cleanup(self, token, owned):
        io = self.device
        def sample(timeout):
            s = io.read(min(timeout,4))
            require(not s["foreign"] and (owned or not s["models"]), "Ambiguous ownership")
            return s

        def release(model, timeout):
            s = sample(timeout)
            require(owned and model==self.model and s["session"]==io.session and
                    s["owner"]==token and s["models"]==[model] and self.c.single.idle(s)
                    and not io.inflight, "Unload ownership mismatch")
            reply = io.engine.request("POST","/v1/models/"+model+"/unload",min(15,timeout))
            require(reply.get("status")=="ok" and reply.get("model_id")==model,"Unload unconfirmed")

        def confirm(timeout):
            final = io.confirm(timeout)
            require(io.confirmed and final["owner"]==token,"Engine not idle")
            actual = self.profile()
            if actual != self.source:
                self.change(self.target,self.source)
            return final
        return self.host.cleanup(token,sample,release,io.stop_owned,final_check=confirm)

    @contextmanager
    def session(self, root):
        io = self.device
        s = self.check()
        io.start_swap = s["swap"]
        start = time.monotonic()
        deadline = getattr(self,"window_end",start+self.p["safety_window_s"])
        io.authorized_until = deadline-self.p["cleanup_reserve_s"]
        require(io.authorized_until > start+210,"Too little session time for safe recovery")
        remaining = int(deadline-start)
        timed = getattr(self,"remaining_budget",self.p["budget_s"] or self.p["reference_s"])
        token = self.host.acquire(dict(s,timed=timed,
            window=remaining,warmup=300,grading=0,headroom=io.floor),self.model,"omlx")
        io.owner = token
        owned = False
        watcher = threading.Thread(target=self.watch,daemon=True)
        report = dict(start=now(),cleanup="pending",session=self.folder.name)
        try:
            write(self.folder/"lease.json",dict(token=token,source=self.source,target=self.target))
            write(root/"session.json",report)
            self.change(self.source,self.target)
            self.c.single.validate_state(io,io.read(4),True)
            begin = time.monotonic()
            reply = io.engine.request("POST","/v1/models/"+self.model+"/load",180)
            owned = reply.get("status")=="ok" and reply.get("model_id")==self.model
            require(owned,"Unconfirmed load")
            self.load_s = round(time.monotonic()-begin,3)
            io.monitor_at = time.monotonic()
            watcher.start()
            check = self.settings.request("POST","/v1/tokenize",
                dict(model=self.model,messages=[dict(role="user",content="Context check")]),60)
            require(check.get("max_model_len")==self.p["context"] and check["count"]>0,
                    "Effective tokenizer limit differs from requested context")
            self.poll()
            yield self
        finally:
            self.done.set()
            if watcher.is_alive():
                watcher.join(10)
            report["cleanup"]="uncertain"
            try:
                require(not watcher.is_alive() and self.cleanup(token,owned),"Check retained lease and settings")
                report["cleanup"]="verified"
            finally:
                report.update(end=now(),session_s=round(time.monotonic()-start,2))
                write(self.folder/"receipt.json",report)
                write(root/"session.json",report)
