<img src="macbench.png" width="220" alt="MacBench">

# MacBench Lite · publication lab

[Paper](PAPER.md) · [Protocol and grading](METHOD.md) · [Configuration](experiment.json) · [Interactive results](https://maverickhq.github.io/macbench/) · [Claude baseline](baseline.json)

The study covers GLM, Cascade and Glimmer on three timed tasks with Claude Code, Codex and OpenCode. Repeat 3 phase A supplies the nine Claude observations. Repeat 4 identifies the six extension campaigns. The four workload profiles remain available to users.

[Substack article](SUBSTACK.md) · [Dataset card](DATASET.md) · [Task prompts](tasks.json) · [Figures](figures/)

## Findings for engineering teams

Film Atlas is a browser application for exploring connections between films. A reviewer had to identify the evidence behind the current implementation and the outstanding acceptance checks. A separate agent received a known playback defect. The second session never saw the first session’s analysis.

![Glimmer scored 10 with Codex and 9 with OpenCode. Claude Code timed out on review and supplied the fastest accepted repair.](figures/04-summary.png)

**Choosing a pilot.** Glimmer with Codex delivered the strongest review and a passing repair. Glimmer with OpenCode delivered both and took 103.09 seconds less on repair, but its review came within 0.66 seconds of the limit. A team that has already isolated the problem should also consider Glimmer with Claude Code for the fastest observed patch. All three fixes passed the same 1,014 checks of one playback rule.

**Checking a recommendation.** GLM with Codex returned the quickest review. It discounted screenshots still required by the project. A review can be well structured, prompt and wrong in a way that changes the release decision. The [paper](PAPER.md) explains the five grading dimensions, the tool paths and the material errors.

**Understanding the failures.** Six infrastructure stops, two repetitions, a context limit and a timeout left ten substantive sessions without a graded review or passing repair. Those sessions consumed 3,312.56 of 5,572.42 elapsed seconds. This includes time to stop the agent. We did not measure developer intervention or productivity. Two further tasks were blocked before starting.

**Reading the limits.** One GPT session judged the three submissions with client identities visible. Each started task ran once. We selected the Claude Code baseline retrospectively. The [other profiles and historical runs](COVERAGE.md) answer different questions and are excluded from the primary comparison.

Open [status.html](status.html) locally to filter configurations, change retrospective time limits and inspect the 27 records. Use the [figure guide](figures/README.md) for slide and article reuse.

[Configuration](CONFIG.md) · [Raw results](results.csv) · [Extension metrics](extension.csv) · [Elapsed-time and recall calculations](measures.py)

## Start here

Run from studies/suite or the root of the extracted review bundle with Python 3.9+. The following commands need no server or credentials.

```sh
python3 -IB baseline.py
python3 -IB published.py
python3 -B test_lite.py
python3 -IB packet.py ../demo-lite
```

The published.py command verifies the frozen study without local journals. The separate `lite.py status` command reads your own campaigns and may show planned slots on a fresh machine.

The demo creates separate L1, L2 and L3 folders, prompt files and a manifest. For the original tasks use `python3 -IB packet.py ../exact-lite --atlas /path/to/atlas-v1` with a trusted local Git repository containing commit 7e46a2824d0c633f4c255d06f708e8f17f43c2b3. The importer verifies all three prompts and workspaces against the baseline. The original Film Atlas input is private. The synthetic example exercises the workflow with different data and cannot enter the study.

For a manual replication create a fresh packet per model and client. Give the agent only the current task directory and corresponding text prompt in a clean sandbox. Disable network except for the approved local model route. Set 32,768 positions and 4,096 output tokens. Stop at the manifest deadline. Save the final answer and event trace outside the workspace. Stop after failed qualification. Follow [the protocol](METHOD.md). For repair, verify scope against the original staged bytes, then in a disposable grader run `node scripts/test.mjs` and stage fixtures/check-repair.mjs as check.mjs after agent exit. Run `ATLAS_DATASET=gangster node check.mjs` and repeat with mcu. Require zero wrong on both. The bundle places fixtures under source/. Manual replications must retain their own provenance.

## Original extension procedure on the provisioned Mac

The publication run has finished. The following commands describe the original schedule. For a separate comparison use a fresh repeat number as shown in [the configuration guide](CONFIG.md).

```sh
/usr/bin/caffeinate -i /usr/bin/python3 -IBu lite.py run
python3 -IB lite.py status
python3 -IB lite.py board --out ../board
```

Each of six independent runs requests confirmation. Allow up to 33 minutes of task time each, plus setup and grading. A hold stops the sequence. Inspect cleanup and status before invoking again. Completed slots are preserved. L2 review may remain pending. Use judge.py as described in METHOD.md. The board is a local snapshot. Use a fresh output folder for each refresh.

After all six runs and L2 reviews, use `python3 -IB freeze_lite.py ../reviewed-lite`. This checks cleanup, protocol consistency, original task hashes, GPT assessments and all 18 terminal states. It writes six campaign CSVs, a combined table, snapshot and checksums. Review exclusions and update the paper before distribution. Keep the original baseline immutable and verify the combined publication using published.py.

## Optional workload extensions

| Profile | Original assignments per model | With one named harness |
|---|---|---|
| Lite | 3 Claude tasks | 3 tasks, including analysis |
| Quick | 6 slots across three clients | 2 slots |
| Standard | 12 slots across three clients | 4 slots |
| Full | 24 slots across three clients | 8 slots |

Use `--harness claude`, `--harness codex` or `--harness opencode`. The optional suite.py planner defaults to the original 135-slot schedule. To run all three clients on Lite, plan them separately. Each has a distinct campaign ID. Adding Codex and OpenCode Lite to the original matrix would produce 153 total slots across the three models. Do not also count the single-client slices of the longer profiles as fresh results.

```sh
python3 -IB suite.py plan
python3 -IB suite.py plan --profile lite --harness codex
python3 -IB suite.py commands --profile full --harness opencode
python3 -IB runner.py plan --model glimmer --profile lite --harness claude
python3 -IB suite.py status
```

Plan, status, replay and commands are offline. Commands only prints individual steps. The suite defaults to repeat 4, 32,768 positions and 4,096 output tokens. Use --first and --rounds for a new matrix. Individual runner commands use --repeat. Both support --mode untimed. The user-selected harness has a separate plan even when the original Lite assignment was Claude.

## Add a local model without editing source

Use a text-capable oMLX checkpoint already installed in the lab's standard folder under ~/.omlx/models/mlx-community. The folder name must equal the exact model ID, with no slash. The pin command hashes regular top-level files including config.json and safetensors, excluding .cache. Remote code, linked files and executable files are unsupported. Verify the revision and architecture independently before creating a pin. A local digest documents the bytes present and cannot establish their origin.

The following example assumes the shell variables MODEL_ID, REVISION, MAX_CONTEXT and KV_BYTES are set to reviewed values for your model. KV_BYTES means conservative total cache bytes per position over all layers. For an ordinary FP16 key/value cache use twice the layer count times the KV head count times the head width times two bytes. Check special architectures individually. Underestimating memory can invalidate admission estimates. Keep the server guard on.

```sh
python3 -IB runner.py pin --model "$MODEL_ID" --revision "$REVISION" --max-context "$MAX_CONTEXT" --kv-bytes-per-token "$KV_BYTES" --out ../candidate.json
python3 -IB suite.py plan --model glimmer --model-file ../candidate.json
python3 -IB suite.py commands --model glimmer --model-file ../candidate.json --profile lite --harness claude
python3 -IB runner.py plan --model-file ../candidate.json --profile standard --harness codex
```

Use repeatable --model-file to add candidates and --model for built-in references. With no explicit references, all three built-ins are included. Use the same files, mode, repeat and harness for status, review and export. New IDs require support for the relevant API, tool calls, tokenizer and sampling settings. Pinning alone does not establish compatibility. Unsupported models must stop at verification or preflight. Never alias an unknown model to a measured checkpoint.

## Collect results on the provisioned Mac

Use the runner alongside the original lab. The extracted ZIP needs MACBENCH_LAB_ROOT pointing to the provisioned parent directory. Keep one campaign active. Verify AC power, an idle local endpoint and unloaded models. Quick, Standard and Full need the pinned Docker grading images for preflight. Quit Docker during inference and reopen it for deferred grades. Preflight and run must share selectors, pins and machine. The owner confirms each run in Terminal. Use status to inspect cleanup before switching. Run grade for deferred grades and review for pending human decisions only.

```sh
python3 -IB runner.py preflight --model glm --profile lite
python3 -IB runner.py run --model glm --profile lite
python3 -IB runner.py status --model glm --profile lite
```

For a completed, graded timed Claude Lite campaign use the same selectors with compare. The command checks the task prompts, fixture digests and budgets, refuses other clients or windows and prints the three outcomes beside repeat 3 Glimmer A. This historical comparison cannot control host or runtime differences. Label any additional Glimmer reference separately.

```sh
python3 -IB runner.py compare --model-file ../candidate.json --profile lite --harness claude
```

## Distribution boundary

Offline replay and planning are self-contained. Full live trials require the separately provisioned private Mac lab, Film Atlas, model weights, oMLX, installed clients, native sandbox and protected grader dependencies. The ZIP alone cannot recreate that environment. The portable expression-level challenge in the historical repair appendix is a different task. Its grades never enter the primary benchmark.

---

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
