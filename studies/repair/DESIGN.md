> Historical pilot appendix. The active publication covers Lite only. Earlier proposals for additional defects are retired.

# What would change the conclusion?

## Primary hypothesis for the next study

Under the same local Claude Code configuration and a 20-minute limit, Glimmer will complete more protected repairs than each of GLM and Cascade on previously unseen defects. The null for each comparison is an equal or lower completion rate. This hypothesis was formed after the playback observations. Exclude playback and all pilot tasks from confirmation.

**Primary outcome.** An independently graded patch passes all protected checks within the agent deadline without human assistance, forbidden edits or a safety violation. Grading can finish after the deadline. Once a trial starts, keep the first attempt including timeouts, repetitions, client errors and cancellations. Report the reason for every noncompletion. Record failed preflight separately, including the count and cause, and stop on unresolved cleanup. Publish a second view with verified infrastructure interruptions labelled separately. Never substitute a retry for the original.

**Unit and analysis.** Freeze 12 unseen defects across at least three small, redistributable repositories, four per repository. Give all three models each defect three times in fresh workspaces. This is 108 repair starts and at most 36 hours of agent time before setup or grading. Use all six model orders equally across the 36 blocks, rotating start positions within defect. Record a random seed and freeze assignment before any answers. Verify each original and broken control with independent tests. Keep solution and grader outside the client workspace. Blind the reviewer to model and order.

For each defect compute each model's fraction of three accepted runs. Average paired differences across defects with equal weight and report the twelve differences, ties, only-reference and only-challenger successes. Show by-repository sensitivity and uncertainty by resampling whole defects, retaining all repeats and models together. Correlation within repositories limits generalisation. Report paired completion times only on joint successes, plus costs across all starts. This is a feasibility sample without a power calculation. If GLM or Cascade ties or beats Glimmer, the directional prediction against that model fails. Do not infer a universal ranking from a small lead. A new challenger gets the same locked defect set and a contemporaneous reference run.

## Work queue

| Priority | Experiment | Existing evidence | Completion criterion |
|---|---|---|---|
| 1 | Close the current campaign | Automated phases finished with verified cleanup | Glimmer repeat 1 scored 10/10. Assisted review recorded |
| 2 | Audit diagnostic labels | GLM visible loops, Cascade empty compaction and capped warm replies, Glimmer analysis timeouts | Retain parse validity, finish reason, last successful tool and time spent waiting, without publishing conversation contents. Reconcile guard and client errors |
| 3 | Confirm repair generalisation | One repeated playback defect | Freeze the 12-defect design above. The portable expression screen is a smoke test only |
| 4 | Test Glimmer window size | 32K qualified. No 64K request. No 128K observation | Run 32,768, 65,536 and 128,000 separately with 4,096 output. Use a new common 600 s deadline and a sufficient per-level budget for six probes, setup and cleanup. Stop on memory or safety boundaries. Only run Claude at qualified windows |
| 5 | Isolate causal mechanisms | Two client settings and probe deadline changed | Compare matched header on/off at fixed limits, then vary only the client window. For Cascade, cross each question suffix with both cold and warmed prefixes, verify cache counters and record truncation. For GLM vary one sampling setting at a time |
| 6 | Compare harnesses | Claude Lite and older unmatched clients | Compare Claude Code, Qwen Code and OpenCode using identical model pins, prompts, tools, deadlines and graders. Separate default and tuned results and document protocol adapters |

For the window experiment, repeat the same short coding task at all admitted settings to measure configuration overhead. Add a separate long repository task with required evidence placed beyond 32K to measure useful additional context. Log actual rendered input and effective client window. A larger configured maximum alone cannot demonstrate longer-context use. Treat 256K and above as future work.

## Snapshot run card

| Field | Value |
|---|---|
| Machine | One 32 GiB Mac on AC power, one local checkpoint at a time. Exact chip, OS build, thermal state and full competing workload were not verified for every run |
| Runtime | oMLX 0.8.8, Claude Code 2.1.358, MacBench 1.4.1 |
| Final controller checkout | 765fc2baee4f7184286632ac96ce90af215899d3 plus separate launch scripts. Earlier controller schema abc-1, revised abc-3 |
| Shared coding protocol digest | 07c0794c84e59a08857db8f6a9b8712f1aca6d9828d879c4a4e877dae4ad49f9 |
| GLM-4.7-Flash-4bit | 1454cffb1a21737e162f508e5bc70be9def89276 |
| Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit | 4c140920741482913ea9cc9071387fba1395e226 |
| Muse-Glimmer-1.5-30B-MLX-4bit | 1ede117ae1ba2dc0b9fa8bc840bf5bd809d6b607 |

For new collections record host and OS, power, temperature or pressure, runtime and client versions, model identity and revision, quantisation, template, reasoning, sampling, context and output, tools and sandbox policy, request limit, cache state, order, prompt and fixture digests, grader version, interventions, start and stop receipts, usage and cleanup. Pin a fresh protocol version when these change. Never infer absent fields from the current machine.
