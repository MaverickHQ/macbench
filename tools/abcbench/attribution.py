"""Scope Claude client settings and measure them without saving system prompt text."""
from contextlib import contextmanager
import base64
import json

from macbench.study import require
from macbench.study.bridge import Lab, DryRoute
from macbench.study.records import read, write

PROFILES=("default","header-off","matched","matched-no-header")
HEADER_OFF=("header-off","matched-no-header")
MATCHED=("matched","matched-no-header")
CONTEXT="CLAUDE_CODE_MAX_CONTEXT_TOKENS"
OUTPUT="CLAUDE_CODE_MAX_OUTPUT_TOKENS"
KEY="CLAUDE_CODE_ATTRIBUTION_HEADER"
PREFIX="x-anthropic-billing-header:"


def observe(msg,stats):
    if msg["path"].split("?")[0]!="/v1/messages":
        return
    system=msg["body"].get("system")
    if isinstance(system,str):
        texts=[system]
    elif isinstance(system,list):
        texts=[item.get("text") for item in system if isinstance(item,dict)]
    else:
        texts=[]
    require(any(isinstance(t,str) and t.strip() for t in texts),
            "Missing Claude system prompt. Cannot verify attribution.")
    present=any(PREFIX in t.lower() for t in texts if isinstance(t,str))
    stats["messages"]+=1
    stats["with_block"]+=int(present)
    require(stats["setting"]!="0" or not present,"Claude attribution still present. Stopping before forwarding")


def fixture_reply(msg,send,job):
    """Answer a validated dry-route request locally to collect Claude's modelUsage."""
    require(not job["requests"],"Unexpected second request in Claude settings probe")
    usage=dict(input_tokens=10,output_tokens=1)
    message=dict(type="message",id="msg_macbench_check",role="assistant",model=job["model"],
                 content=[],stop_reason=None,stop_sequence=None,usage=usage)
    block=dict(type="text",text="MACBENCH_OK")
    if msg["body"].get("stream"):
        events=[dict(type="message_start",message=message),
                dict(type="content_block_start",index=0,content_block=dict(type="text",text="")),
                dict(type="content_block_delta",index=0,delta=dict(type="text_delta",text=block["text"])),
                dict(type="content_block_stop",index=0),
                dict(type="message_delta",delta=dict(stop_reason="end_turn",stop_sequence=None),
                     usage=dict(output_tokens=1)),dict(type="message_stop")]
        data="".join("event: "+e["type"]+"\ndata: "+json.dumps(e)+"\n\n" for e in events)
        kind="text/event-stream"
    else:
        data=json.dumps(dict(message,content=[block],stop_reason="end_turn"))
        kind="application/json"
    job["requests"].append(dict(errors=0,offline=True))
    send(dict(status=200,type=kind,chunk=base64.b64encode(data.encode()).decode()))
    send(dict(done=True))


def reported(folder,model):
    path=folder/"agent.log"
    if not path.is_file():
        return None
    with path.open(errors="replace") as f:
        for line in f:
            try:
                item=json.loads(line)
            except ValueError:
                continue
            if not isinstance(item,dict) or item.get("type")!="result":
                continue
            usage=(item.get("modelUsage") or {}).get(model)
            if usage:
                return {k:usage.get(k) for k in ("contextWindow","maxOutputTokens")}
    return None


class ObservedLab(Lab):
    """Apply settings only in the disposable Claude child environment."""
    def prepare(self,folder,t):
        job,setup=super().prepare(folder,t)
        if job["agent"]=="claude":
            env=setup[1]
            profile=self.p.get("claude_profile","default")
            require(profile in PROFILES,"Unknown Claude profile")
            setting="0" if profile in HEADER_OFF else "default"
            if profile in MATCHED:
                env[CONTEXT]=str(self.p["context"])
                env[OUTPUT]=str(self.p["output"])
                job["claude_limits"]=dict(context=self.p["context"],output=self.p["output"])
            else:
                env.pop(CONTEXT,None)
                env.pop(OUTPUT,None)
            if setting=="0":
                env[KEY]="0"
            else:
                env.pop(KEY,None)
            job["attribution"]=dict(setting=setting,messages=0,with_block=0)
        return job,setup

    @contextmanager
    def route(self,device,job):
        with super().route(device,job):
            if job["agent"]!="claude":
                yield
                return
            forward=self.c.b.relay
            def observed(msg,send,j):
                observe(msg,j["attribution"])
                if "claude_limits" in j and msg["path"].split("?")[0]=="/v1/messages":
                    j["claude_limits"]["requested_output"]=msg["body"].get("max_tokens")
                try:
                    return forward(msg,send,j)
                except DryRoute:
                    # Only the existing no-device branch can reach this fixture.
                    if device is not None or "claude_limits" not in j:
                        raise
                    fixture_reply(msg,send,j)
            self.c.b.relay=observed
            try:
                yield
            finally:
                self.c.b.relay=forward

    def run(self,folder,job,setup,device):
        try:
            super().run(folder,job,setup,device)
            if "claude_limits" in job:
                usage=reported(folder,self.model)
                job["claude_limits"]["reported"]=usage
                if device is None:
                    require(job["requests"]==[dict(errors=0,offline=True)],"Missing offline fixture")
                    write(folder/"claude-limits.json",job["claude_limits"])
                    require(usage,"Claude did not report its context window")
                if usage is not None:
                    require(usage["contextWindow"]==self.p["context"],
                            f"Claude reported {usage['contextWindow']} tokens, expected {self.p['context']}")
                if device is None:
                    print("PASS sandbox Claude context",usage["contextWindow"],
                          "· output requested",job["claude_limits"]["requested_output"],
                          "· relay cap",self.p["output"],"· no inference")
                    raise DryRoute()
        except DryRoute:
            stats=job["attribution"]
            require(stats["messages"]>0,"No Claude messages observed")
            write(folder/"attribution.json",stats)
            print("Claude attribution",stats["setting"],"· block",
                  "present" if stats["with_block"] else "absent","· offline")
            raise

    def control(self,folder):
        """Observe the unmodified pinned client on the same sandboxed dry route."""
        p=dict(self.p)
        p.pop("claude_profile",None)
        control=ObservedLab(p,self.c,self.profile,self.trials,self.graders)
        d=folder/"default-control"
        d.mkdir()
        job,setup=control.prepare(d,dict(client="claude",group="qualification",limit_s=60))
        try:
            control.run(d,job,setup,None)
        except DryRoute:
            require(job.get("mount_verified") and self.c.VERSIONS["claude"] in job["version"],
                    "Default Claude control did not verify")
        else:
            raise ValueError("Expected an offline Claude control")
        off=read(folder/"claude"/"attribution.json")
        require(off["setting"]=="0" and off["messages"] and not off["with_block"],
                "Attribution-off dry check failed")
        if not job["attribution"]["with_block"]:
            print("NOTE · both dry checks omitted attribution. No observed header contrast.")


def instrument(lab):
    return ObservedLab(lab.p,lab.c,lab.profile,lab.trials,lab.graders)
