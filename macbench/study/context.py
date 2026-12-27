"""Single-sequence cache planning with FP16 K/V. Never load a model here."""
import hashlib
import json
from pathlib import Path
from . import require

CATALOG = json.loads(Path(__file__).with_name("checkpoints.json").read_text())
GIB = 2**30
MILLION = 1048576
# Model positions, tokenizer limit, full layers, sliding layers, window, FP16 bytes/layer/token.
LAYOUT = {
    "glimmer": (MILLION, MILLION, 13, 39, 2048, 2*2*128*2),
    "cascade": (MILLION, MILLION, 6, 0, 0, 2*2*128*2),
    "glm": (202752, 128000, 47, 0, 0, (512+64)*2),
}


def estimate(model, tokens, available=None):
    require(1 <= tokens <= MILLION, "Context outside 1..1048576")
    positions, tokenizer, full, sliding, window, width = LAYOUT[model]
    cache = (tokens*full + min(tokens, window)*sliding)*width
    files = CATALOG[model]["files"]
    weights = sum(size for name, (size, _) in files.items() if name.endswith(".safetensors"))
    # Conservative all-shard file footprint, even for text-only Glimmer.
    floor = weights + cache + 2*GIB
    # Text profile accounts for the verified vision tensors omitted by oMLX.
    text_floor = floor
    if model == "glimmer":
        vision = 3843691520
        text_floor = max(weights-vision+4*GIB, floor-vision)
    status = "unmeasured"
    if tokens > min(positions, tokenizer):
        status = "outside_declared_limits"
    elif available is not None and text_floor > available:
        status = "insufficient_budget"
    return dict(model=model, context=tokens, positions=positions, tokenizer=tokenizer,
                full_layers=full, sliding_layers=sliding, cache_bytes=cache,
                shard_bytes=weights, planning_bytes=floor, text_floor_bytes=text_floor, status=status)


def cold_budget(model, context, available=None, output=4096):
    """Single-sequence estimate with no prefix credit. No inference."""
    spec = estimate(model, context)
    weights = spec["shard_bytes"] - (3843691520 if model=="glimmer" else 0)
    prompt = max(0, context-output)
    def cost(n):
        # GLM route preflight priced KV + scratch at ~0.374 MiB per
        # uncached token near 18-20K. Round up, never count KV twice.
        if model=="glm":
            return weights + n*384*1024
        # No route calibration yet. Include KV and an explicit workspace
        # allowance. This is a planning scenario, not observed capacity.
        return weights + estimate(model,max(1,n))["cache_bytes"] + 2*GIB
    floor = max(spec["text_floor_bytes"],cost(min(prompt,8192)))
    peak = max(floor,cost(prompt))
    likely = None
    if available is not None:
        lo, hi = 0, prompt
        while lo < hi:
            mid = (hi+lo+1)//2
            if max(floor,cost(mid))<=available:
                lo = mid
            else:
                hi = mid-1
        likely = lo
    return dict(input_budget=prompt,cold_peak_bytes=peak,admission_bytes=floor,
                cold_estimate_tokens=likely,calibration="glm-local" if model=="glm" else "uncalibrated",
                cold_shortfall_bytes=None if available is None else max(0,peak-available))


def verify_files(model):
    spec = CATALOG[model]
    folder = Path.home()/".omlx/models/mlx-community"/spec["id"]
    require(folder.resolve() == folder and folder.is_dir(), "Missing or linked model folder")
    require({p.name for p in folder.iterdir()} - {".cache"} == set(spec["files"]),
            "Unreviewed model inventory")
    for name, (size, expected) in spec["files"].items():
        path = folder/name
        require(path.is_file() and not path.is_symlink() and path.stat().st_size == size
                and not path.stat().st_mode & 0o111, "Unexpected model file " + name)
        h = hashlib.sha256() if len(expected) == 64 else hashlib.sha1(f"blob {size}\0".encode())
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(4*1024*1024), b""):
                h.update(block)
        require(h.hexdigest() == expected, "Checkpoint digest mismatch " + name)
    return folder
