# Context field notes · MacBook Lite

[Run A, B and C from one Terminal session](../../docs/abc.md)

**Question.** Which model completes the same coding work on the same Mac, and how much context can it use reliably before memory, latency or answer quality gets in the way?

[Memory explained](../../docs/context.md) · [Offline calculator](../../docs/context-planner.html) · [Operator checklist](../../docs/studies.md#timed-lite-comparison) · [Scoring](README.md#score-the-review)

## Keep three questions separate

| Question | What stays fixed | What varies | Result to publish |
|---|---|---|---|
| Which model works at our standard setting? | Timed Lite, 32,768 positions, 4,096 output, Claude Code, Mac, prompts, graders | Reviewed model profile | Qualification, review score, repair checks, elapsed time and reasons for each stop |
| How much context can each model actually use? | One sequence, same task structure, placement, scoring and machine conditions | Actual input length, cache condition and model | Highest repeatably correct input, lowest observed rejection and their conditions |
| What should I run on my Mac? | Same user task, verification and time budget | Each model's best previously qualified settings | Correctness, waiting time, remaining memory and settings required |

Only the first row belongs to the primary comparison. The other two are separate follow-up experiments. Keep different MacBench releases, modes, context settings, text versus vision and assisted workflows in distinct tables. A task with a 32K ceiling may use only 3K. It supplies no evidence of successful reasoning at 32K.

## Standard run card

1. **Freeze the comparison.** Record MacBench version, protocol and fixture digests, model revision, conversion, architecture, attention layout, weight and KV precision, oMLX and client versions, tool list, sampling and reasoning settings. Record defaults and unknowns explicitly. Keep the 3, 10 and 20 minute task budgets. Keep the order GLM, Cascade, Glimmer for the first timed pass. Rotate order across subsequent repeats.
2. **Prepare the host.** Record chip, installed unified memory, OS build, power, background workload, memory pressure, swap baseline, guard tier and engine ceiling. Use AC power, one client, one resident model, one sequence and idle oMLX before each campaign. Keep other workloads consistent. A separate everyday-workload comparison can leave named applications open. Avoid clearing caches or changing guards between selected trials.
3. **Record the forecast.** Before load, record usable GiB, start threshold, full uncached forecast, estimated headroom and calibration status. Keep warnings. If admission refuses a run, record a preflight hold separately from task attempts. Never silently lower a single model's context or remove its row. MacBench requires all slots resolved before exporting a complete cohort.
4. **Observe execution.** Verify effective context and output settings. Record rendered input, cache reuse, tool output, compaction or truncation when visible, elapsed time, sampled host and resident peaks, swap growth, guard rejections, restarts and cleanup. Capture the previous success and next rejection separately. Record any operator intervention. A fresh client does not establish an empty disk cache.
5. **Grade and compare.** Retain the first attempt, including timeouts. Report missing grades as missing. Count a correct repair only after the protected checks. Keep the five-part analysis rubric separate. Compare time among successful runs alongside all failure counts. Report one pass descriptively. For three repeats publish the individual outcomes, median and range, and disclose any changed conditions.

### Where the evidence lives

The private campaign directory sits under `$MACBENCH_HOME/studies` or `~/.macbench/studies`. In 1.4.1, use the run session's `memory.json` for the forecast, `samples.jsonl` for sampled memory, `receipt.json` for cleanup, and campaign `requests.csv` for usage. The latest report is a snapshot. Recompute with `macbench study report`. Keep a separate run card for settings and conditions the software does not capture. Never publish private paths, transcripts, tool arguments or partial answers.

## Capacity test design

Use this as a separate protocol before calling any model a long-context winner. The study CLI forecasts memory. The separate A/B/C controller generates and scores the synthetic probes below.

- **Choose the ladder before testing.** Start with 16,384, 24,576 and 32,768 configured positions. Proceed to 65,536, 128,000, 262,144, 524,288 and 1,048,576 only within native, tokeniser, client, server and memory limits. Stop at the last safe level. A 20,480-position diagnostic can narrow a gap between 16K and 24K. Preserve the original results.
- **Fill the input deliberately.** Reserve 4,096 positions. Use each runtime's tokeniser on the complete rendered request including instructions and tools. Pad deterministic synthetic repository material to within 1% below the input target. Keep the same facts and distractor structure, vary only neutral padding and record exact token counts. A client that truncates, summarises or delegates has changed the experiment.
- **Measure accuracy.** Place three distinct, randomly assigned values near 5%, 50% and 95% of the input. Ask for all three and one deterministic cross-reference between distant entries. Keep answers outside the prompt. Use three different seeds per level. Record each exact match, latency to first visible text, total elapsed time and memory. An initial stream event can precede visible text.
- **Separate cache conditions.** For the first request use a unique early prefix. Label it cold only if counters confirm zero reuse. Repeat with the same prefix and a changed final question. Label it warm only with confirmed reuse. Otherwise record unknown. Never pool these conditions.
- **Define success up front.** Require all four checks in both cache conditions on all three seeds, without truncation, guard failure or unsafe swap growth. Record the [B budget](../../docs/abc.md#choosing-a-time-budget) before starting. The default allows 600 seconds per request and 120 minutes per model. The revised 99-minute screening option allows 180 seconds per request and 33 minutes per model. The first screen allowed 90 seconds per request. Use the recorded probe deadline when identifying the run. A slow correct response may miss the shorter deadline. Report request timeouts and incomplete levels separately from memory failures. Compare models within the same budget. Record the largest passing actual input range per condition and the first observed failure. If only one attempt was made, label it exploratory. A retrieval pass still needs a separate coding check.
- **Test the smaller-model hypothesis.** Compare the candidate and incumbents at the same 32K Lite settings first. Then give the candidate the same fixed repository task at higher qualified limits. Compare correctness and elapsed time with its own 32K result. Treat a million-token claim as untested until both the real input length and useful output are demonstrated.

## GLM observation 001

**26 December 2026 · MacBench 1.4.0 · timed Lite · repeat 1.** GLM-4.7-Flash 4-bit, Claude Code 2.1.358, oMLX 0.8.8, 32,768 context and 4,096 response cap. The preflight showed 22.05 GiB usable. The tool check passed in 19.85 seconds. Two sessions ended with verified cleanup and no sampled swap growth. The second was a manual resume for the repair.

| Task | Last completed input | Reused tokens on that request | Next input refused | Guard estimate / limit | Deficit |
|---|---:|---:|---:|---:|---:|
| Project review | 16,218 | 15,616 | 19,755 | 23.33 / 22.39 GiB | 0.94 GiB |
| Playback repair | 16,315 | 11,776 | 17,665 | 22.58 / 22.09 GiB | 0.49 GiB |

**Observed.** The project review degenerated into repetition and exhausted one response. Its continuation was rejected. The repair hit the memory guard after a shorter response and produced no edit. Neither received a grade. The two failures occurred before their deadlines.

**Interpretation.** Both rejections show zero cache credit in preflight. The installed batched chat path supplies the prompt length to the scheduler before prefix restoration, and the scheduler defaults to zero cached tokens at that check. This explains how reuse on successful requests can coexist with zero credit on rejection. We cannot infer a cache eviction or an exact 16K capacity ceiling. The 1.4.1 forecast uses these observations for calibration. Reproducing them is not independent validation.

**Next check.** Compare fresh 1.4.1 timed Lite attempts at the same settings. Determine whether a stopped review is followed by a separately verified repair attempt. Record any new rejection against the forecast. Treat earlier loop detection as an operational improvement only if it saves time or enables the next task. It does not make the answer correct.

## Add the next observation

Append a dated entry to this file when the finding changes a decision. Keep previous observations intact. For each run copy the following fields into a private note, then publish only reviewed aggregates.

```text
Date / release / protocol / repeat / task / mode
Host / OS / power / competing apps / guard / baseline swap
Model revision / total and active parameters / attention / weights / KV / vision
Runtime / harness / tools / template / reasoning / sampling / concurrency
Configured and effective window / reserved output / input target / actual input
Usable GiB / start threshold / full estimate / calibration / warning
Last completed input / measured cache reuse / next rejected input / reason
Request estimate and guard limit / sampled peaks / swap growth / timing
Quality or missing grade / compaction / recovery / verified cleanup
Evidence reference / observation / alternative explanations / next test
```
