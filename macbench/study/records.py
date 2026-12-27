"""Private journal and a typed, allowlisted projection for publication."""
import csv
from datetime import datetime, timezone
import io
import json
import math
import os
from pathlib import Path
import secrets
from . import digest, require, RUBRIC
from .context import CATALOG
from ..interactive import VERSION

TERMINAL = ("accepted", "rejected", "scored", "timeout", "context_limit", "memory_guard",
            "infrastructure", "repetition", "cancelled", "safety_stop", "qualification_failed", "blocked")
METRICS = ("elapsed_s", "load_s", "first_response_s", "first_edit_s", "requests", "tools",
           "tool_errors", "tool_result_chars", "duplicate_reads", "peak_input", "rejected_input",
           "output_tokens", "peak_host_bytes", "peak_resident_bytes", "swap_growth_bytes",
           "checks", "wrong", "grade_s", "cache_samples", "cache_input", "cached_tokens",
           "cache_misses", "max_uncached_input", "prefill_cached", "estimated_peak_gib",
           "prefill_limit_gib", "shortfall_gib", "loop_chars", "partial_bytes")


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name("." + path.name + secrets.token_hex(6))
    with tmp.open("x") as out:
        os.fchmod(out.fileno(), 0o600)
        json.dump(data, out, indent=2, sort_keys=True, allow_nan=False)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, path)


def read(path):
    return json.loads(path.read_text())


def campaign(p):
    home = Path(os.environ.get("MACBENCH_HOME", str(Path.home()/".macbench"))).expanduser()
    return home.resolve()/"studies"/digest(p)[:24]


def row(root, task):
    path = root/task["slot"]/"state.json"
    if not path.exists():
        return dict(status="planned")
    item = read(path)
    require(item["task"] == digest(task), "Slot metadata mismatch")
    return item


def update(root, task, status, **fields):
    old = row(root, task)
    require(old["status"] not in TERMINAL, "Recorded trial is immutable")
    old.update(fields, task=digest(task), status=status, updated=now())
    write(root/task["slot"]/"state.json", old)


def summary(root, p):
    entries = [dict(t, **row(root, t)) for t in p["tasks"]]
    session = read(root/"session.json") if (root/"session.json").exists() else {}
    return dict(campaign=digest(p)[:24], session=session, rows=entries,
                finished=sum(r["status"] in TERMINAL for r in entries),
                accepted=sum(r["status"] == "accepted" for r in entries))


def review(root, task, scores):
    current = row(root, task)
    require(current["status"] == "review", "No review pending")
    if task["group"] == "analysis":
        require(len(scores) == len(RUBRIC) and all(type(n) is int and 0 <= n <= 2 for n in scores),
                "Supply five scores from 0 to 2")
        update(root, task, "scored", rubric=dict(zip(RUBRIC, scores)), score=sum(scores))
    else:
        require(scores in (["accept"], ["reject"]), "Use accept or reject")
        update(root, task, "accepted" if scores == ["accept"] else "rejected")


def export(root, p, target):
    info = summary(root, p)
    require(read(root/"plan.json") == p and info["finished"] == len(p["tasks"]),
            "Finish every slot, grade and review first")
    require(info["session"].get("cleanup") == "verified", "Resolve cleanup before export")
    buf = io.StringIO()
    spec = CATALOG[p["model"]]
    for i, t in enumerate(p["tasks"]):
        r = row(root, t)
        values = {k:r.get(k) for k in METRICS}
        scores = {k:r.get("rubric", {}).get(k) for k in RUBRIC}
        require(all(n is None or (type(n) in (float, int) and math.isfinite(n) and n >= 0)
                    for n in values.values()), "Invalid numeric metric")
        require(all(type(n) is int and 0 <= n <= 2 for n in scores.values())
                if r["status"] == "scored" else all(n is None for n in scores.values()), "Invalid rubric")
        fields = {k:p[k] for k in ("schema", "profile", "mode", "model", "repeat", "context", "output")}
        elapsed = values["elapsed_s"]
        hashes = {}
        for key in ("prompt_hash", "fixture_hash", "submission_hash", "protocol_hash"):
            val = r.get(key)
            require(val is None or (isinstance(val, str) and len(val)==64
                    and all(c in "0123456789abcdef" for c in val)), "Invalid public digest")
            hashes[key] = val
        result = dict(fields, version=VERSION, revision=spec["revision"], plan_hash=digest(p),
                      campaign_budget_s=p["budget_s"], **t,
                      outcome=r["status"], **values, **scores, **hashes,
                      review_total=sum(scores.values()) if r["status"]=="scored" else None,
                      within_reference=None if elapsed is None or r["status"] not in
                      ("accepted","scored","rejected") else elapsed <= t["reference_s"])
        if i == 0:
            writer = csv.DictWriter(buf, fieldnames=list(result))
            writer.writeheader()
        writer.writerow(result)
    with target.open("x", encoding="utf-8", newline="") as out:
        out.write(buf.getvalue())
    return len(p["tasks"])
