"""Fixed, local synthetic retrieval tasks. No files, agents or tool calls in B."""
import base64
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import re
import signal
import time

from macbench.study import require
from macbench.study.diagnostics import RepetitionStop, rejection, visible
from macbench.study.records import now

LIMIT = 600
LEVELS = (16384, 24576, 32768, 65536, 128000, 262144, 524288, 1048576)


def problem(seed, nonce, lines, warm):
    """Same facts per seed across checkpoints. Only the last question changes in a pair."""
    def code(key):
        return hashlib.sha256(f"lite-b-v1/{seed}/{key}".encode()).hexdigest()[:8].upper()
    keys = ("north", "middle", "south")
    records = [f"lib/module_{i:06d}.ts build={code(i)} view=default\n" for i in range(lines)]
    for key, pct in zip(keys,(5,50,95)):
        records[lines*pct//100] = f"CORE {key} build={code(key)}\n"
    prompt = ("Session "+nonce+"\nRead this synthetic repository inventory. Only CORE entries count.\n"
              + "".join(records))
    first,last = ("south","north") if warm else ("north","south")
    prompt += (f"Return four strings in this order: north build, middle build, south build, "
               f"then the first four characters of {first} followed immediately by the last four "
               f"of {last}. Reply with ONLY a JSON array of four strings.")
    return prompt, [code(k) for k in keys]+[code(first)[:4]+code(last)[-4:]]


def scores(answer, expected):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", answer.strip())
    try:
        values = json.loads(text)
    except ValueError:
        values = None
    if not isinstance(values,list) or len(values)!=4:
        return [False]*4
    return [a==b for a,b in zip(values,expected)]


def fit(target, count):
    """Profile both suffixes on the loaded tokenizer, keeping the prefix identical."""
    lines = max(10,target//20)
    seen = set()
    for _ in range(12):
        require(lines not in seen and 10<=lines<=target, "Unstable tokenizer sizing")
        seen.add(lines)
        sizes = [count(lines,w) for w in (False,True)]
        require(min(sizes)>0,"Missing rendered input count")
        if min(sizes)*100>=99*target and max(sizes)<=target:
            return lines,sizes
        lines = round(lines*(target*.995)/max(sizes))
    raise ValueError("Cannot size the probe within 1% of input budget")


def body(lab,prompt):
    return dict(model=lab.model,messages=[dict(role="user",content=prompt)],
                chat_template_kwargs=({"enable_thinking":True} if lab.p["model"]=="glm"
                                      else {"reasoning_effort":"medium"}))


def tokenize(lab,prompt):
    # The reviewed generic helper caps JSON at 4 MiB. Token arrays for 1M can be larger.
    conn,headers = lab.trials.connection()
    with closing(conn):
        conn.timeout = 90
        conn.request("POST","/v1/tokenize",json.dumps(body(lab,prompt)).encode(),
                     dict(headers,**{"Content-Type":"application/json"}))
        reply = conn.getresponse()
        require(reply.status==200,"Local tokenizer unavailable")
        data = json.loads(reply.read(16*1024**2))
    require(data["max_model_len"]==lab.p["context"] and
            data["count"]==len(data["tokens"]),"Unexpected tokenizer configuration")
    return data["count"]


class Expired(TimeoutError):
    pass


@contextmanager
def deadline(seconds):
    def expire(*_):
        raise Expired("Agent time limit")
    old = signal.signal(signal.SIGALRM,expire)
    try:
        signal.alarm(seconds)
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM,old)


def probe(lab,machine,prompt,expected,count,warm,limit=LIMIT):
    """Use the existing chat-completions relay with its identity and traffic checks."""
    result = dict(start=now(),rendered=count,condition="warm" if warm else "cold")
    message = dict(path="/v1/chat/completions",body=dict(body(lab,prompt),stream=True))
    # This selects the reviewed wire format only. No OpenCode subprocess is launched.
    job = dict(agent="opencode",model=lab.model,requests=[])
    machine.poll()
    start = time.monotonic()
    job["_start"] = start
    samples = len(machine.samples)
    def receive(frame):
        if frame.get("chunk") and "first_visible_s" not in result:
            if visible(base64.b64decode(frame["chunk"])).strip():
                result["first_visible_s"] = round(time.monotonic()-start,3)
    try:
        with deadline(limit),lab.route(machine.device,job):
            lab.c.b.relay(message,receive,job)
    except (Expired,RepetitionStop,RuntimeError) as exc:
        if isinstance(exc,Expired):
            result["status"]="timeout"
        elif isinstance(exc,RepetitionStop):
            result["status"]="repetition"
        elif str(exc).startswith("oMLX HTTP 400"):
            details=rejection(job,result["start"],now(),Path.home()/".omlx/logs/server.log")
            if "memory guard" in str(exc):
                result["status"]="memory_guard"
            elif details.get("rejected_input"):
                result["status"]="context_limit"
            else:
                raise
            result.update(details)
        else:
            raise
    else:
        metric, = job["requests"]
        checks = scores(lab.capture.text,expected)
        cached = metric.get("cached")
        actual = metric.get("input")
        result.update(actual=actual,cached=cached,output=metric.get("output"),checks=checks)
        if actual!=count:
            result["status"]="length_mismatch"
        elif type(cached) is not int or not 0<=cached<=count:
            result["status"]="unknown_cache"
        elif not (cached>=count*.8 if warm else cached==0):
            result["status"]="cache_mismatch"
        else:
            result["status"]="passed" if all(checks) else "incorrect"
    result["elapsed_s"]=round(time.monotonic()-start,3)
    if result["elapsed_s"]>limit and result["status"]=="passed":
        result["status"]="timeout"
    readings=machine.samples[samples:]+[machine.poll()]
    result.update(peak_host_bytes=max(s["memory"] for s in readings),
                  peak_resident_bytes=max(s["resident"] for s in readings),
                  swap_growth_bytes=max(0,max(s["swap"] for s in readings)-machine.device.start_swap))
    return result
