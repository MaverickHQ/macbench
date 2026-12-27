# Running a MacBench study

[Run A, B and C from one Terminal session](abc.md)

MacBench 1.4 adds a separate `study` command group. All plans, context estimates and paper tracking work offline. The operator component uses the existing private Mac lab for live execution. No command in this guide downloads weights.

| Profile | Contents | Trials | Default timed budget | Docker |
|---|---|---:|---:|---|
| Lite | Claude Code tool check, Atlas analysis and playback repair | 3 | 33 min | No |
| Quick | Duration and playback across three clients | 6 | 105 min | Yes |
| Native | Watchlist G and playback across three clients | 6 | 150 min | No |
| Standard | Duration, Astropy, Watchlist G and playback across three clients | 12 | 240 min | Yes |
| Full | Three Duration rotations, Astropy, Watchlist E/F/G and playback | 24 | 510 min | Yes |

Claude Code, Codex and OpenCode are the three clients. Trial limits are 3 minutes for qualification, 10 for analysis, 15 for Duration or Astropy, 30 for Watchlist, and 20 for playback. The timed budget excludes setup, host checks, grading, review and cleanup. Timers cover client startup through exit, including inference and tool calls.

## Plan a comparison

```sh
macbench study profiles
macbench study plan --model glm --mode timed
macbench study plan --model glm --minutes 30 --json
macbench study plan --model cascade --profile native --mode untimed
macbench study context --tokens 32768 65536 1048576 --available-gib 21
macbench study paper
```

Lite, timed, 32,768 context, 4,096 output per response and repeat 1 are the defaults. Use `glm`, `cascade` or `glimmer`. A custom `--minutes` redistributes the whole timed budget proportionally with whole-second rounding. For 30 minutes the allocations are 163, 546 and 1,091 seconds. Unused time stays unused. Alternative budgets create separate campaigns.

**Untimed** removes each agent deadline, keeps the same task wording, and records elapsed time against the original reference limits. There is a 12-hour exclusive session safety limit with three minutes reserved for cleanup. Transport, host, memory, tool and grader safeguards still apply. A slow response, context rejection, safety stop and failed code are different observations. A task can end without a correct answer in either mode.

## Timed Lite comparison

Use the [run card](../studies/lite/context-notes.md#standard-run-card) to record the starting conditions. Keep the 32K comparison separate from capacity probes and per-model tuning. The [calculator](context-planner.html) works offline in a local browser.

Version 1.4.1 uses fresh campaign IDs. Existing 1.4.0 trials remain available in the comparative report. Use one checkpoint at a time, in the order printed by the first command. With the Mac connected to power and oMLX running idle, start the first campaign as follows.

```sh
macbench study paper --mode timed
macbench study preflight --model glm
caffeinate -i macbench study run --model glm --profile lite --mode timed
macbench study status --model glm
macbench study review --model glm
macbench study report
```

Run the review command only for a pending review. Repeat the preflight, run, status and any review with `cascade`, then `glimmer`. Each preflight is independent. Keep the 32,768 context, 4,096 response cap and 3/10/20 minute task limits. The three runs allow 99 minutes of agent time, plus setup, cleanup, any recovery and review. No Docker service is required. After the three campaigns are complete, freeze the nine timed rows in a new local directory.

```sh
macbench study paper --mode timed --out .local/lite-timed-1.4.1
```

### Recovery and evidence

- An HTTP memory guard refusal, a confirmed context rejection or an exact visible output loop ends that attempt. Failed qualification still blocks all dependent work. For subsequent independent slots the controller can unload the owned model, verify an idle endpoint and restored settings, recheck the files, sandbox, host identity, guards and remaining time, then load the same model again. Only one owner window is used. It never retries the failed slot. An interruption, lost transport, uncertain cleanup, changed server or failed recheck stops continuation.
- The loop detector checks visible output within one response for a repeated pattern of 1–96 characters, at least 12 consecutive copies and at least 256 repeated characters. Legitimate repeated output can trigger it. Visible text from unsuccessful attempts is kept locally as `SLOT/partial.txt` (last 65,536 characters, when present). A partial answer cannot receive an analysis grade. Never publish this file or private logs.
- The private campaign folder receives a Markdown snapshot, `report.md`, and numeric `requests.csv` after a session or grading. Review refreshes them. Use `study report` to recompute the comparison across models. A dash means missing. Unreported cache counters remain blank. A cache miss means zero reused tokens on a completed request with valid counters. Reuse is the ratio of total reported cached tokens to total corresponding input tokens. Prefill estimates are separate.
- Results compare observed peak successful input, rejected input, time, cache reuse, task quality and failure type. Missing quality remains unscored. Earlier versions have fewer fields. Different releases, prompts, settings, cache states and interventions can change outcomes.

## Operator prerequisites

Use the checkout's `./bin/macbench` or the matching operator wheel in its own environment. The reader wheel supports planning and reporting. Live execution additionally needs the original local lab provisioned alongside the checkout. For a different location set `MACBENCH_LAB_ROOT` to the parent of `macbench-comparison`, `glimmer15`, `macbench-lab` and `local-llm-macbench`. The lab supplies the frozen schedule, private Atlas commit, native sandbox, bridge, client binaries, Node runtime, browser checks and optional container fixtures. The controller checks the pinned lab manifest and original inputs. A public checkout alone cannot reproduce private live trials.

Use the reviewed MLX Community checkpoints in the [catalogue](../macbench/study/checkpoints.json), oMLX 0.8.8 on loopback port 8000, fallback and remote code disabled, AC power and an idle engine. Close competing sessions and resolve previous leases or pending temporary settings before launch. The original lab pins Claude Code 2.1.358, Codex 0.180.0 and OpenCode 2.6.6. The relay requests medium effort and common sampling where supported. GLM uses a thinking-enabled template. An effort label does not establish identical reasoning budgets.

## Start one model

```sh
macbench study preflight --model glm
macbench study run --model glm
macbench study status --model glm --json
macbench study review --model glm
macbench study export --model glm --out glm-timed.csv
```

Use the same model, mode, profile, context, repeat and budget on every command. Add `--mode untimed` throughout for the paired trial. Repeat with the other checkpoints as shown by `study paper`. Each session requires its own local confirmation. An approval covers only the displayed plan. The tasks run sequentially without further approvals. Keep the computer awake. No automatic model rotation or retry occurs.

1. Preflight validates file digests, sandbox routes, protected controls, idle host and memory. Client route probes stop before upstream generation. Lite and Native never invoke Docker. For the other profiles run preflight with an idle Docker engine and the pinned local images. Close Docker for inference. The receipt is host-specific and expires after 24 hours.
2. Run rechecks the local conditions. It temporarily configures only the selected checkpoint, loads it, checks the tokenizer's effective limit, runs isolated clients and attempts owned unload and restoration. It does not change the global context or weaken the guard. Use Ctrl-C to stop. A failed or uncertain cleanup requires inspection of the private session receipt and lease before proceeding.
3. Playback grading runs locally after cleanup. Watchlist uses the native browser checks. For Docker profiles, reopen the idle Docker engine and run `macbench study grade` with the same selectors to complete the deferred grades. Grade can resume an unresolved grader without re-running the agent.
4. Review prints the local answer or screenshot directory. Inspect the evidence and enter the [five rubric scores](../studies/lite/README.md) or accept/reject all eight Watchlist views. Return defers. A normal client exit alone earns no credit.
5. Status reads the most recent state on disk. An unclean shutdown can leave a stale running record. Preserve the evidence and inspect the lease and endpoint before any restart. A repeat invocation skips started slots. An unresolved start blocks reuse. Use a new repeat number for an intentional independent repetition.

The campaign ID is derived from the plan. The private journal is under `$MACBENCH_HOME/studies` or `~/.macbench/studies`. It can contain transcripts, tool arguments, patches, permissions and model responses. Only export the reviewed numeric dataset. Keep the entire journal private. The release includes no live results from this protocol.

[Context sizing](context.md) · [Study protocol](../studies/lite/README.md) · [CLI](cli.md)
