"""Versioned study plans. This module never imports a model or contacts a server."""
import hashlib
import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
BASE = PACKAGE if (PACKAGE/"distribution.json").is_file() else PACKAGE.parent
REGISTRY = json.loads((BASE/"profiles/studies.json").read_text())
SCHEMA = REGISTRY["schema"]
CLIENTS = ("claude", "codex", "opencode")
MODES = ("timed", "untimed")
SLOTS = REGISTRY["profiles"]
PROFILES = tuple(SLOTS)
MINUTES = REGISTRY["reference_minutes"]
DOCKER = {"duration", "Astropy"}
# Identical instructions across modes. Wall-clock policy lives in the supervisor.
ANALYSIS = """Analyse this Film Atlas project, its backlog and open engineering tasks.
Give a concise summary with file references. Cover architecture, project scope,
evidence for current behaviour, outstanding checks and prioritised next steps.
Distinguish documented requirements from proposals. Do not invent test results.
Inspect files selectively. Avoid duplicate full reads. Do not change files, run
the project, install software, delegate or contact external services."""
RUBRIC = ("architecture", "scope", "evidence", "open_tasks", "usefulness")


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def schedule(profile):
    if profile == "lite":
        slots = [tuple(t) for t in SLOTS[profile]]
        require(slots == [("L1", "qualification", "claude"), ("L2", "analysis", "claude"),
                          ("L3", "Test C", "claude")], "Unexpected Lite contract")
        return slots
    # Preserve the original Latin-square rotation and historical slot identifiers.
    groups = ["duration"]*3 + ["Astropy", "P08E", "P08F", "P08G", "Test C"]
    rotations = [("codex", "opencode", "claude"), ("opencode", "claude", "codex")]
    return [(str(n), groups[(n-1)//3], (rotations + [CLIENTS]*6)[(n-1)//3][(n-1)%3])
            for n in SLOTS[profile]]


def plan(profile, mode, model, context=32768, budget=None, repeat=1):
    require(model in ("glm","glimmer","cascade"), "Unknown model")
    require(profile in PROFILES and mode in MODES, "Unknown profile or mode")
    require(8192 <= context <= 1048576, "Context must be 8192..1048576 tokens")
    require(1 <= repeat <= 1000, "Repeat number must be 1..1000")
    rows = schedule(profile)
    nominal = sum(MINUTES[g]*60 for _, g, _ in rows)
    if budget is not None:
        require(mode == "timed", "Untimed runs have no task budget")
        require(len(rows) <= budget <= 600, "Budget in minutes must be >= slot count and <= 600")
    total = budget*60 if budget else nominal
    tasks = []
    cursor = 0
    for slot, group, client in rows:
        standard = MINUTES[group]*60
        # Cumulative rounding preserves the exact requested campaign budget.
        seconds = ((cursor+standard)*total)//nominal - (cursor*total)//nominal
        cursor += standard
        tasks.append(dict(slot=slot, group=group, client=client, reference_s=standard,
                          limit_s=seconds if mode == "timed" else None,
                          grader="docker" if group in DOCKER else "human" if group == "analysis"
                          else "browser+human" if group.startswith("P08") else "native"))
    return dict(schema=SCHEMA, model=model, profile=profile, mode=mode, repeat=repeat,
                context=context, output=4096, tasks=tasks, reference_s=nominal,
                budget_s=total if mode == "timed" else None,
                docker=any(t["group"] in DOCKER for t in tasks),
                safety_window_s=43200, cleanup_reserve_s=180)
