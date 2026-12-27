"""Operator diagnostics. Never export raw text or model reasoning."""
from datetime import datetime
import json
import os
import re


class RepetitionStop(RuntimeError):
    """A long, exactly periodic user-visible response was interrupted."""


def repeated_span(text):
    # Compare a bounded suffix. Require at least 12 copies and 256 chars.
    tail = text[-1152:]
    for width in range(1, min(96, len(tail)//12)+1):
        count = max(12, (256+width-1)//width)
        length = width*count
        if len(tail)>=length and tail[-width:].strip() and tail.endswith(tail[-width:]*count):
            return length
    return 0


def visible(line):
    try:
        item = json.loads(line[5:].strip() if line.startswith(b"data:") else line)
    except (UnicodeError, ValueError):
        return ""
    if not isinstance(item,dict):
        return ""
    kind = item.get("type")
    delta = item.get("delta")
    if kind=="content_block_delta" and isinstance(delta,dict) and delta.get("type")=="text_delta":
        return delta.get("text") or ""
    if kind=="response.output_text.delta" and isinstance(delta,str):
        return delta
    if kind=="message":
        return "".join(b.get("text","") for b in item.get("content",[]) if b.get("type")=="text")
    choices = item.get("choices")
    if choices:
        part = choices[0].get("delta") or choices[0].get("message") or {}
        text = part.get("content")
        return text if isinstance(text,str) else ""
    return ""


class Capture:
    """Only visible assistant text, bounded in memory and private on disk."""
    def __init__(self):
        self.text = ""
        self.tail = ""
        self.seen = 0

    def new_response(self):
        self.tail = ""
        self.seen = 0
        if self.text:
            self.text = self.text.rstrip("\n")+"\n\n"

    def observe(self,line,metrics):
        part = visible(line)
        if not part:
            return
        self.text = (self.text+part)[-65536:]
        for pos in range(0,len(part),32):
            chunk = part[pos:pos+32]
            self.tail = (self.tail+chunk)[-1152:]
            self.seen += len(chunk)
            if self.seen>=256 and self.seen//16 != (self.seen-len(chunk))//16:
                span = repeated_span(self.tail)
                if span:
                    metrics["loop_chars"] = span
                    raise RepetitionStop("Repetitive visible output")

    def save(self,folder):
        if self.text.strip():
            path = folder/"partial.txt"
            with path.open("x",encoding="utf-8") as stream:
                os.fchmod(stream.fileno(),0o600)
                stream.write(self.text)


_GUARD = re.compile(r"Preflight rejected \((\d+) tokens, cached=(\d+), [^)]*\): "
                    r"Prefill would require ~([\d.]+) GB peak .*?prefill limit is ([\d.]+) GB")
_CONTEXT = re.compile(r"400: Prompt is too long: (\d+) tokens > (\d+) maximum context")


def rejection(job,start,end,logfile):
    """Correlate only an unambiguous local rejection in this request window."""
    calls = job.get("requests",[])
    if not calls or calls[-1].get("http")!=400:
        return {}
    call = calls[-1]
    route = call.get("endpoint")
    if not route:
        return {}
    lo,hi = [datetime.fromisoformat(stamp).astimezone().strftime("%Y-%m-%d %H:%M:%S")
             for stamp in (call.get("issued_at",start),end)]
    errors,guards = [],[]
    try:
        with logfile.open(errors="replace") as stream:
            for line in stream:
                if not lo<=line[:19]<=hi:
                    continue
                if "POST "+route+" " in line and "400:" in line:
                    errors.append(line)
                match = _GUARD.search(line)
                if match:
                    guards.append(match)
    except OSError:
        return {}
    if len(errors)!=1:
        return {}
    ctx = _CONTEXT.search(errors[0])
    if ctx:
        return dict(rejected_input=int(ctx[1]))
    if len(guards)!=1 or "memory guard" not in errors[0]:
        return {}
    tokens,cached,peak,limit = guards[0].groups()
    if f"~{peak} GB peak" not in errors[0] or f"limit is {limit} GB" not in errors[0]:
        return {}
    return dict(rejected_input=int(tokens),prefill_cached=int(cached),
                estimated_peak_gib=float(peak),prefill_limit_gib=float(limit),
                shortfall_gib=max(0,round(float(peak)-float(limit),2)))


def cache_metrics(requests):
    rows = [m for m in requests if m.get("http")==200 and m.get("terminal")
            and type(m.get("input")) is int and m["input"]>0
            and type(m.get("cached")) is int and 0<=m["cached"]<=m["input"]]
    result = dict(cache_samples=len(rows))
    if rows:
        result.update(cache_input=sum(m["input"] for m in rows),
                      cached_tokens=sum(m["cached"] for m in rows),
                      cache_misses=sum(m["cached"]==0 for m in rows),
                      max_uncached_input=max(m["input"]-m["cached"] for m in rows))
    return result
