"""Refresh the offline planner's data from the checkout, without model access."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from macbench.study.context import CATALOG, GIB, MILLION, cold_budget, estimate

PAGE = ROOT / "docs/context-planner.html"
LEVELS = (16384, 20480, 24576, 32768, 65536, 128000, 262144, 524288, MILLION)


def forecasts():
    data = {}
    for size in LEVELS:
        models = data[str(size)] = {}
        for model in CATALOG:
            spec = estimate(model, size)
            if spec["status"] == "outside_declared_limits":
                models[model] = None
                continue
            cold = cold_budget(model, size)
            # Recover the text weight proxy from the same two reserve rules
            # used for the pinned estimates, including skipped vision weights.
            reserve = 4*GIB if model == "glimmer" else 0
            weight = spec["text_floor_bytes"] - max(reserve, spec["cache_bytes"] + 2*GIB)
            models[model] = [n / GIB for n in (
                weight, spec["cache_bytes"], cold["admission_bytes"], cold["cold_peak_bytes"])]
    return data


def render(page):
    start = '<script type="application/json" id="estimates">\n'
    prefix, rest = page.split(start)
    _, suffix = rest.split("</script>", 1)
    body = json.dumps(forecasts(), separators=(",", ":"))
    return prefix + start + body + "\n</script>" + suffix


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    page = PAGE.read_text(encoding="utf-8")
    refreshed = render(page)
    if args.check:
        if refreshed != page:
            raise SystemExit("Run python3 -B tools/context_guide.py to refresh planner data")
        print("PASS offline planner matches study context estimates")
    else:
        PAGE.write_text(refreshed, encoding="utf-8")
