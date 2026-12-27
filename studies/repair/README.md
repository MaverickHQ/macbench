> Historical pilot appendix. The active publication covers Lite only. Earlier proposals for additional defects are retired.

# MacBench repair study · draft 0.1

[Read the paper](PAPER.md) · [Results](RESULTS.md) · [Evidence inventory](EVIDENCE.md) · [Next experiments](DESIGN.md)

This directory contains a frozen pilot and two portable experiments. Python 3.9+ and the standard library suffice. Run from this folder. In the archive it is the top-level study folder.

## Check the pilot offline

```sh
python3 -IB replay.py
python3 -B test_lab.py
# From the extracted ZIP, also check the original controller offline
(cd source && python3 -B -m unittest discover -s tests)
```

The tests check that regenerated Markdown matches RESULTS.md byte for byte. They also exercise incorrect repairs, missing records, wrong cache counters, deadline failures and a simulated local endpoint. No model is loaded. The CSV files are author-supplied observations. Replaying the analysis cannot independently verify their provenance.

## Compare a new checkpoint with Glimmer

The portable screen asks each model to repair one Python return expression for playback, pagination and interval overlap. It makes one local chat request per invocation. It evaluates a small arithmetic and conditional grammar against independent cases without running generated Python. It tests repair logic and response format. It omits tools, filesystem exploration and the full proprietary client. **Run both models afresh.** Do not compare these scores to the Film Atlas grades.

For macOS or Linux, provision an OpenAI-compatible loopback server with two models available. Verify weights and revisions yourself, disable fallback, fix the same context and sampling policy, and leave memory safeguards enabled. Use a local-only API key in MACBENCH_LOCAL_KEY if required. Never use a hosted credential. The runner checks the returned model ID but cannot verify server weights, cache state or memory. It does not manage model residency. Load only the requested model and verify idle state before switching.

Replace the candidate ID, revision and non-identifying machine and runtime labels below. The first command is offline and writes a new plan. Use a private folder outside the study. Glimmer is the default reference. To use another checkpoint pass `--reference MODEL REVISION` to init.

```sh
python3 -IB challenge.py ../trial init --candidate MY_MODEL --revision MY_REVISION --host Mac32 --runtime oMLX-0.8.8 --rounds 3
python3 -IB challenge.py ../trial status
python3 -IB challenge.py ../trial run-one --model Muse-Glimmer-1.5-30B-MLX-4bit
python3 -IB challenge.py ../trial run-one --model MY_MODEL
```

Use the model printed as next on each subsequent call. The port defaults to 8000. Each round has six requests, alternating who starts each pair. Three rounds make 18 requests. Every attempt has a 180-second deadline, temperature zero and 4,096 maximum output tokens. Start receipts prevent accidental retries. A timeout can leave a server busy. Verify it is idle before continuing. If a process dies between start and result, preserve that folder and investigate before creating a new campaign. Keep all recorded failures. The final status shows paired outcomes and no composite leaderboard.

## Reproduce synthetic recall with another runtime

`recall.py` uses the original question generator, exact scorer and optional tokenizer fitting function. It runs offline. Supply your own local inference adapter and verified counters. For example, generate a pair set in a fresh folder.

```sh
python3 -IB recall.py ../recall16 generate --context 16384 --lines 630 --deadline 180
python3 -IB recall.py ../recall16 score
```

630 lines is illustrative. Size prompts with the actual model chat template before inference. The Python helper `fit(context-4096, count)` expects a callback accepting line count and a warm boolean and returning rendered tokens. Validate each fresh nonce. For each of three seeds, send the cold text then the warm text with a fresh chat and the server prefix cache retained. Do not send the scorer or expected outputs. Record a sibling file such as `1-cold.json` using this shape with measured values.

```json
{"status":"completed","answer":"<raw visible response>","elapsed_s":52.1,"rendered":12200,"actual":12200,"cached":0,"finish_reason":"stop"}
```

On timeout record status timeout and elapsed_s. Keep failed pairs in the dataset. The scorer reports the first missing or failed request and requires all six passes. Its checks depend on the supplied metrics. Record model ID, runtime, settings and memory separately. Prompts and reply files stay private. Reuse of public seeds limits claims about generalisation.

## Full Mac operator study

The draft bundle includes the original controller source under source for inspection. The original live system also requires the separately provisioned lab, private Film Atlas workspace, native sandbox, pinned clients and local model weights. These are excluded. The portable code works without those assets. No public clone can currently run the complete historical agent workflow unchanged. Clear fixture rights, validate a clean public installation and decide the distribution licence before a public release.
