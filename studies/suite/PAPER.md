<img src="macbench.png" alt="MacBench" width="220">

# MacBench: Evaluating Local AI Coding Agents on Consumer Apple Silicon

*An empirical study of model performance, coding harnesses, context capacity and autonomous task completion on a 32 GB Mac.*

**Exploratory empirical study · MacBench Lite · 27 December 2026**

## Abstract

Which local coding setup would we choose for a short project review followed by a repair? We evaluated three quantized models with three coding clients on a 32 GB Mac. Of 27 scheduled tasks, 25 started. Three of eight attempted analyses produced gradeable answers. Glimmer repaired the same defect with every client. Codex with Glimmer produced the highest-rated analysis (10/10), while Claude Code with Glimmer delivered the fastest accepted repair (316 seconds). The fastest submitted analysis, GLM with Codex, scored 4/10. These observations favour evaluating the quality of a handoff alongside completion and latency.

## Three reports behind the comparison

[Why the client mattered](reports/01-client.md) follows an early timeout. [Checking the fastest answer](reports/02-analysis.md) examines accuracy. [Play and Resume](reports/03-repair.md) tests whether the same recommendation holds for a patch. A [reader edition](SUBSTACK.md) combines the reports.

## Motivation and related work

A developer pays for the entire session, including file reads, tool errors, context management and waiting for an answer. We measure that experience. [SWE-bench](https://arxiv.org/abs/2310.06770) studies repository issue resolution across diverse tasks. [RULER](https://arxiv.org/abs/2404.06654) examines effective long-context performance across synthetic tasks. We use one repository and a separate recall diagnostic to ask a narrower deployment question. Scores are specific to this setup.

## Questions and design

1. Which configurations complete qualification, read-only analysis and repair under the same deadlines?
2. Which operational failures occur before a useful answer reaches the user?
3. How far does direct recall work on this machine, and does a successful level guarantee agent completion?

After seeing the Claude results we asked whether Glimmer would also deliver an accepted repair with Codex and OpenCode. We compared L3 completion within each harness and reported L1 and L2 separately. One observation per cell permits description only.

We selected repeat 3 phase A retrospectively as the common baseline. Repeat identifies a campaign, not an average of three attempts. Each model used a fresh task workspace, local oMLX 0.8.8 and Claude Code 2.1.358 with attribution disabled in the sandbox. A post-run inventory reported Apple M6, 32 GB and macOS 27.3 build 26C62. The baseline receipts did not independently establish the OS build. The 32,768-position configuration reserves 4,096 output tokens. Admission does not establish room for a full uncached prompt. See [experiment settings](experiment.json) and [the frozen rows](baseline.json).

Repeat 4 added Codex CLI 0.180.0 and OpenCode 2.6.6 in that order, each with GLM, Cascade and Glimmer. We matched prompt and fixture hashes and deadlines for started tasks. Each campaign ended with verified cleanup. A failed qualification blocked later tasks for that configuration. Quick, Standard and Full are outside the study.

The [configuration audit](CONFIG.md) documents explicit settings. The relay requested medium reasoning, temperature 1.0, top-p 0.95 and top-k 64. Glimmer skipped the vision encoder for text tasks. Codex used the local Responses API and a 4,096-token limit per response. These were controlled runs. No comparison with untouched client defaults was made.

## Primary results

![Three model and client groups, nine configurations and 27 outcomes. Two OpenCode tasks were blocked.](figures/01-outcomes.png)

*Figure 1. The matrix preserves the original failure categories. The table below adds diagnostic detail from logs.*

Times are elapsed seconds, including stop overhead. Analysis scores are out of ten. Blocked tasks never started.

| Model | Client | L1 tools · 180 s | L2 analysis · 600 s | L3 repair · 1,200 s |
|---|---|---|---|---|
| GLM | Claude Code | Pass 12.83 | Repetition 585.57 | Repetition 177.61 |
| GLM | Codex | Pass 24.66 | 4/10 · 134.81 | Output limit 172.04 |
| GLM | OpenCode | Timeout 182.02 | Blocked | Blocked |
| Cascade | Claude Code | Pass 10.61 | Compaction 61.48 | Compaction 651.65 |
| Cascade | Codex | Pass 19.95 | Output limit 193.14 | Output limit 271.83 |
| Cascade | OpenCode | Pass 31.30 | Context limit 98.64 | Truncation 498.58 |
| Glimmer | Claude Code | Pass 72.72 | Timeout 602.02 | Pass 316.07 |
| Glimmer | Codex | Pass 86.81 | 10/10 · 404.37 | Pass 454.18 |
| Glimmer | OpenCode | Pass 138.27 | 9/10 · 599.34 | Pass 351.09 |

Eight of nine configurations passed the file-edit and Node receipt gate. Three of eight attempted repairs passed. Each accepted patch cleared 1,014 checks across two collections for the same playback defect. The exploratory repair pattern held across both additional clients. Multiple assertions on one defect cannot establish a general repair rate.

## Analysis quality

![Three submitted analyses took 135, 404 and 599 seconds and scored 4, 10 and 9 respectively.](figures/02-analysis.png)

*Figure 2. Five additional attempts ended without an answer. No correlation estimate is warranted from three scores.*

One GPT-6 Codex session assessed the three final answers against the pinned Film Atlas files using [the five-part rubric](METHOD.md). Model and client labels were visible. Missing answers received no grade.

| Submission | Architecture | Scope | Evidence | Open tasks | Usefulness |
|---|---:|---:|---:|---:|---:|
| GLM + Codex | 1 | 1 | 0 | 1 | 1 |
| Glimmer + Codex | 2 | 2 | 2 | 2 | 2 |
| Glimmer + OpenCode | 2 | 2 | 1 | 2 | 2 |

GLM reported 7,287 claims for a collection with 328 documented claims and dismissed required screenshots. Glimmer with Codex distinguished recorded tests from fresh verification, mapped the data flow and prioritised browser acceptance. Glimmer with OpenCode covered the same workflow but understated the location records. The one-point gap is a single reviewer's judgement. OpenCode returned its answer just 0.66 seconds before the deadline.

## What a passing repair establishes

![Glimmer repair times for Claude Code, OpenCode and Codex were 316, 351 and 454 seconds.](figures/03-repair.png)

*Figure 3. Accepted repairs only. The axis shows elapsed time, with a separate 1,200-second task deadline.*

The test distinguishes starting a film from resuming it. Play should return to release year even if the user scrubbed ahead. Resume should preserve the paused year. The protected checks cover both collections and release boundaries. They do not establish browser rendering quality, general maintenance ability or success on unseen bugs.

## Context and memory

Phase B used direct requests with a 180-second cap, three cold/warm pairs per completed level and early stopping. Glimmer passed all 18 requests across 16K, 24K and 32K. The remaining budget prevented a 64K start. GLM and Cascade each passed the first cold 16K request. Their warm responses scored 3/4 and 0/4 fields respectively. Cascade reached the output cap. Question order and cache state changed together. We cannot isolate the cause.

Phase C selected Glimmer at 32K. It qualified in 52.49 seconds, timed out on analysis at 602.02 and passed repair in 287.31. Thus the 16K pass concerns recall. Both Claude 32K coding runs passed repair and neither completed analysis. The earlier 10/10 analysis belongs to repeat 1. Phase C reused the defect and adds no independent model comparison.

## Failure analysis and implications

The six infrastructure outcomes have distinct mechanisms. Claude Code reported empty compaction summaries twice with Cascade. Codex stopped at the output limit on GLM repair and both Cascade substantive tasks. OpenCode exhausted two continuation attempts on Cascade repair. These remain infrastructure outcomes in the [data](results.csv). The table gives the observed reasons. The results cannot separate client, model and runtime causes.

Glimmer with Codex used nine analysis requests and peaked at 21,995 input tokens. Its largest single output was 1,464 tokens. This illustrates the distinction between context capacity and a per-response limit. The earlier Claude analysis timeout alone would have missed Glimmer's ability to deliver a grounded review with other clients.

Structured answers may be easier for a model to produce and for an author to check and publish. The recall and analysis tasks also differ in content, tools, time and scoring. The present data cannot identify a format effect. Keep exact fields, executable checks and prose ratings separate.

## Results at a glance

![25 of 27 tasks started, eight qualifications passed, three reviews graded and three repairs accepted. Glimmer with Codex delivered both a full-credit review and a passing repair.](figures/04-summary.png)

*Figure 4. Task denominators count starts. The recommendation reflects the two jobs together. It carries no composite score.*

## Limitations and conclusion

For a review followed by a repair on this project, we would start with Glimmer and Codex. For the repair alone, Claude Code with Glimmer was fastest. OpenCode with Glimmer also completed both substantive tasks. This recommendation weighs analysis quality and completion together. It is a practical choice without a predeclared composite score.

One machine, fixed order, a retrospectively selected baseline, one defect and a single unblinded judge limit generalisation. Client runs occurred in different campaigns. We cannot attribute the differences to any one setting, infer statistical superiority or predict reliability on unfamiliar repositories.

## Future work

1. **Reliability.** Repeat the same cells in a counterbalanced order and retain first attempts, interruptions and cache state. Report within-cell variation before ranking clients on latency.
2. **Transfer.** Use independently licensed projects and previously unseen defects. Keep the project or defect as the unit of analysis when multiple checks exercise one patch.
3. **Judging.** Remove client identifiers, recruit a second reviewer and publish disagreements by rubric dimension. Compare the same question in prose and structured form before claiming a format advantage.
4. **Mechanism.** Cross 16K and 32K under matched prompts while holding output allowance constant. Then vary the output allowance separately. Record compaction, cache reuse and termination details. Rotate recall question order independently of cache state.

These are proposals. None contributes observations to the present comparison.

## Reproducibility

See the [dataset card](DATASET.md), [lab guide](README.md), [results dashboard](status.html) and [extension records](extension.csv). Offline verification covers the nine baseline and 18 extension rows. Exact live reproduction requires the original project and provisioned operator lab. The synthetic example exercises the procedure separately.

---

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
