"""Checkout-only oMLX 0.8.8 lifecycle support for ABC sessions."""
from contextlib import closing
import http.client
import json
from pathlib import Path
import time

from macbench.host import empty, idle
from macbench.study import require
from macbench.study.machine import Machine
from macbench.study.records import read


def unload_once(model,timeout):
    """The pinned transport accepts HTTP 200 only. Inspect the 202 body here."""
    cfg=read(Path.home()/".omlx/settings.json")
    require(cfg["server"]["host"]=="127.0.0.1" and cfg["server"]["port"]==8000,
            "Loopback endpoint changed")
    key=cfg["auth"]["api_key"]
    require(key and "/" not in model,"Missing local key or invalid model")
    with closing(http.client.HTTPConnection("127.0.0.1",8000,timeout=timeout)) as conn:
        conn.request("POST","/v1/models/"+model+"/unload",headers={"Authorization":"Bearer "+key})
        response=conn.getresponse()
        require(response.status in (200,202),"Unexpected unload response")
        reply=json.loads(response.read(65536))
        require(isinstance(reply,dict) and reply.get("model_id")==model and
                (response.status,reply.get("status")) in ((200,"ok"),(202,"unloading")),
                "Unconfirmed unload response")
        return response.status


def release_owned(io,model,token,timeout):
    # Keep headroom for the coordinator's two empty samples and profile restore.
    end=time.monotonic()+min(60,timeout-35)
    def sample():
        left=end-time.monotonic()
        require(left>0,"Unload verification deadline")
        s=io.read(min(4,left))
        require(s["fresh"] and not s["foreign"] and not io.inflight and
                s["session"]==io.session and s["host"]==io.host and s["owner"]==token and
                s["models"] in ([],[model]) and idle(s),"Unload ownership or activity changed")
        return s
    require(sample()["models"]==[model],"Unexpected residency before unload")
    left=end-time.monotonic()
    require(left>0,"No time for unload")
    code=unload_once(model,min(15,left))
    if code==202:
        print("oMLX queued unload · waiting for verified idle",flush=True)
    while not empty(sample()):
        time.sleep(1)


class BatchMachine(Machine):
    def cleanup(self,token,owned):
        io=self.device
        def sample(timeout):
            s=io.read(min(timeout,4))
            require(not s["foreign"] and (owned or not s["models"]),"Ambiguous ownership")
            return s

        def release(model,timeout):
            require(owned and model==self.model,"Unload ownership mismatch")
            release_owned(io,model,token,timeout)

        def confirm(timeout):
            final=io.confirm(timeout)
            require(io.confirmed and final["owner"]==token,"Engine not idle")
            if self.profile()!=self.source:
                self.change(self.target,self.source)
            return final

        return self.host.cleanup(token,sample,release,io.stop_owned,final_check=confirm)
