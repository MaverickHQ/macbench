# Check the MacBench study offline

The ZIP has one article, the aggregate data, the Python replay, two expected reports and an inventory. Use Python 3.9 or later. No model, network, package installation or Mac hardware is needed.

1. Before extracting, run `shasum -a 256 MacBench-Cascade-study.zip` on macOS. Compare it with the independently supplied SHA-256 digest. Stop if they differ. The internal inventory only checks consistency.
2. Extract into a new empty folder. In that folder run `python3 -IB replay.py`. If a file has changed, use a fresh verified copy.
3. Compare `out/report.md` and `out/report.csv` with the supplied reports. The script does that byte comparison automatically. Repeating the command checks existing outputs without replacing them.

The study includes 24 planned slots. One slot never started. Three additional archived records are excluded. The pilot has its own row and contributes no grade. Blank CSV cells are unavailable or inapplicable. Duration columns are in seconds. Each client had three duration runs.

The script validates the group counts and adds them up. It checks the ordering of the supplied duration summaries. The local build computes those summaries from the original trials. This copy omits individual trial records, private application code and model weights. It cannot independently establish raw timings, reproduce live inference or verify the qualitative workspace observations.
