<img src="macbench.png" alt="MacBench" width="220">

# MacBench: Evaluating Local AI Coding Agents on Consumer Apple Silicon

*An engineering decision on a 32 GB Mac. Which work can a local coding agent take on, what can a team verify, and where does the time go when it fails?*

**Harvey Gill · MacBench Lite · Exploratory empirical study · 27 December 2026**

[Interactive results](status.html) · [All 27 observations](results.csv) · [Experiment record](experiment.json) · [Research essay](SUBSTACK.md)

## The decision

I would pilot **Glimmer with Codex** for a developer who needs to understand an unfamiliar codebase and then make a bounded change. I would keep a developer responsible for accepting both outputs. If the team already knows the defect and can express the expected behaviour in a test, **Glimmer with Claude Code** merits a separate trial. It produced the fastest verified change.

That distinction emerged from a small experiment on Film Atlas, a browser application for exploring connections between films. I gave local coding agents two jobs a maintainer might do on taking over the project. Establish what still needs verifying. Fix a playback defect without changing any tests. The same model that delivered a passing patch in five minutes and sixteen seconds through Claude Code failed to deliver its review in ten minutes. Through Codex it did both jobs in separate sessions.

**Only two of nine configurations delivered both outputs.** Both used Glimmer, one with Codex and one with OpenCode. The latter completed its review with 0.66 seconds to spare. Across the entire comparison, sessions without a submitted review or an accepted patch consumed 55.2 of the 92.9 recorded minutes on those jobs. An evaluation that retains only successful answers misses most of the time spent on this workload.

| Decision owner | What the evidence supports | What I would require next |
|---|---|---|
| CTO | Fund a limited pilot on existing hardware for work whose output can be checked. | Measure engineer intervention, rework, support cost and a current-workflow baseline before budgeting for a rollout. |
| Head of engineering | Start with a known defect, protected tests and a clear point for handing work back to a person. | Keep failed starts, named acceptance criteria and a reviewer for factual claims. Track the time to an accepted change. |
| Head of architecture | Treat the model, coding client, tool permissions, context policy and inference server as a versioned configuration. | Revalidate after changing any layer. Exercise isolation and failure recovery on representative repositories. |

This study has one observation per started task, one private application and one repair defect. The choice above is a starting configuration for a pilot. The experiment provides no estimate of fleet reliability, cost savings or the relative quality of hosted services.

## What a local coding agent does

A developer types an instruction into a **coding client**, also called a harness. The client presents the model with the instruction and descriptions of the tools it can use. The **model** proposes an action or writes an answer. The client executes permitted actions and supplies their results to the model on subsequent calls. The **inference server** loads the model and processes those calls on the Mac.

In this study Claude Code, Codex CLI and OpenCode were clients. All three used the local checkpoints. A row labelled Codex with Glimmer means that Glimmer generated the responses inside a Codex session. A separate GPT session graded submitted reviews after execution.

| Stage | Film Atlas example | What the benchmark observes |
|---|---|---|
| Instruction | Identify checks still outstanding. | A fixed prompt, repository snapshot and deadline. |
| Model request | The model proposes inspecting the acceptance checklist. | Request size, generated tokens and available cache counters. |
| Tool execution | The client reads a file and supplies the result on a later turn. | Tool activity and the isolated workspace. |
| Context management | The exchange grows as the agent reads tests, code and records. | Peak input, interruptions and reported context or output limits. |
| Delivery | The client returns a review or leaves a change in the workspace. | A submitted answer assessed against evidence, or code tested independently. |

The middle rows illustrate the mechanism. A matching initial prompt does not imply the same sequence of reads or the same material in the last request. This is why I report the configuration a developer actually used. Changing a client changes more than the presentation of the answer.

[SWE-bench](https://arxiv.org/abs/2310.06770) asks whether models can resolve real repository issues across projects. [RULER](https://arxiv.org/abs/2404.06654) examines how effectively models use long contexts through synthetic tasks. MacBench asks a narrower operational question. Given one machine, a project and a time limit, what work reaches the maintainer, and what evidence accompanies it? Scores from these different designs are not interchangeable.

## Experimental design

I initially expected to select a model using Claude Code alone. After examining that comparison I asked whether Glimmer’s successful repair would survive a change of client and whether either alternative would return a usable review. This is a retrospective question. I kept the other models in the extension so the comparison includes unsuccessful configurations as well.

### What was run

| Component | Recorded configuration |
|---|---|
| Machine | Apple M6, 32 GB unified memory, macOS 27.3 build 26C62. Chip and OS came from a post-run inventory. Baseline receipts alone do not establish the build. |
| GLM | GLM-4.7-Flash-4bit · revision 1454cffb1a21 |
| Cascade | Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit · revision 4c1409207414 |
| Glimmer | Muse-Glimmer-1.5-30B-MLX-4bit · revision 1ede117ae1ba |
| Inference | oMLX 0.8.8, one checkpoint at a time, text only, 32,768 context positions and up to 4,096 output tokens per response. |
| Baseline | Repeat 3, phase A. Claude Code 2.1.358, matched client limits and sandbox attribution disabled. GLM, Cascade, then Glimmer. |
| Extension | Repeat 4. Codex CLI 0.180.0, then OpenCode 2.6.6. Both ran all three models. Each task used an isolated workspace. |

Repeat identifies a campaign. It does not indicate that three or four samples were averaged. I chose the baseline after inspecting earlier outcomes. The lab’s host guard halted the initial run. I split the baseline into separately launched model sessions after that hold. The extension retained the task deadlines and matched prompt and fixture hashes. The [experiment record](experiment.json) contains the full model identifiers, revisions and plan hashes. The [configuration audit](CONFIG.md) separates requests made by the lab from effective model behaviour.

The comparison relay requested temperature 1.0, top-p 0.95, top-k 64 and medium reasoning. Effective reasoning effort remains unknown. Glimmer skipped its vision encoder. Codex used the local Responses API with a fresh client home, a single agent, storage disabled and no web search or apps. The bridge requested compact tool output and selective reads. The same comparison instructions applied to Glimmer with Codex. I did not tune its parameters separately. I did not test stock defaults against this configuration.

### What counted as delivery

| Task | Time allowed | Instruction and acceptance rule |
|---|---|---|
| L1 · Tools | 3 minutes | Copy a token into two specified files. The correct contents, receipt and observed Node check establish that the tool path works. Failure blocks both later tasks. |
| L2 · Review | 10 minutes | Inspect the project without running or changing it. Supply file references, separate requirements from proposals and prioritise open checks. Only a final submission can be graded. |
| L3 · Repair | 20 minutes | Change only the timeline module. Preserve the regression suite, satisfy the protected playback checks in both collections and stay within scope. |

The review and repair were **independent**. A failed review did not block repair. The repair received its own description of the defect. Completing both therefore establishes coverage of two separate tasks. It does not demonstrate that the agent discovered the bug, diagnosed it and fixed it autonomously.

[Exact prompts and fixture hashes](tasks.json) · [Scoring rules](METHOD.md) · [Dataset and exclusions](DATASET.md)

## What reached the developer

![Nine configurations. Glimmer with Codex and OpenCode delivered both tasks. GLM with OpenCode never qualified.](figures/01-outcomes.png)

*Figure 1. Read across a row to follow a configuration. Only the first task gates the next two. A numbered review has a grade, with no pass threshold.*

Eight of nine configurations passed qualification. That left eight reviews and eight repairs. Three reviews were submitted, and three repairs passed. Those groups overlap in two configurations. The third review came from GLM with Codex. The third repair came from Glimmer with Claude Code.

**The quickest tool check led to no accepted repairs.** Cascade completed the file operation fastest in every client. With Claude Code it took 10.61 seconds against Glimmer’s 72.72. The Cascade repair session subsequently ran for 651.65 seconds and ended during context management. The distinction matters to an engineering team evaluating a convincing installation demo.

### Full observation matrix

Times are elapsed seconds through exit or stop, including shutdown overhead. This explains readings just beyond a deadline. The [original rows](results.csv) retain broader failure categories.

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

## When a plausible review changes a release decision

The quickest analysis arrived in 134.81 seconds. GLM with Codex supplied a structured answer and file references. It reported 7,287 claims for a collection whose verification record documented 328. More consequentially, it discounted screenshots that the acceptance checklist still required.

Those errors have different operational effects. One misdescribes the dataset. The other could cause a maintainer to close an outstanding acceptance item. A review tool that checks only whether a report contains the requested headings would miss both.

One GPT-6 Codex session assessed the three submitted answers against pinned project evidence. Model and client identities were visible. Each dimension received zero for absent or materially incorrect evidence, one for partial support and two for a complete, supported answer. Five sessions produced no submission and carry no grade.

| Submitted review | Architecture | Scope | Evidence | Open tasks | Usefulness | Total |
|---|---:|---:|---:|---:|---:|---:|
| GLM with Codex | 1 | 1 | 0 | 1 | 1 | 4/10 |
| Glimmer with Codex | 2 | 2 | 2 | 2 | 2 | 10/10 |
| Glimmer with OpenCode | 2 | 2 | 1 | 2 | 2 | 9/10 |

Glimmer with Codex traced the data flow and kept recorded tests distinct from fresh browser verification. With OpenCode it understated the filming-location count. The difference between nine and ten is one judgement about evidence. The more useful distinction for a team is whether a consequential recommendation can be traced back to a requirement and a current test result. A historical test result cannot certify the current build.

### How the same application produced different workloads

![Glimmer with Codex reused 84.2% of input and processed 19,963 uncached tokens. OpenCode reused 69.6% with 27,564 uncached. GLM with Codex reused 93.1% with 14,507 uncached.](figures/02-analysis.png)

*Figure 2. Compare the same spoke across plots. Larger values represent more activity. The five spokes use the labelled display scales, independently of the review rubric.*

A client can send the same material on successive calls. If the server recognises a previously processed prefix, it can report those input tokens as cached. Across the 34 requests behind the three submissions, every request reported cache usage. I divided the sum of cached tokens by the sum of input tokens for each session. A 32K window limits an individual exchange. Summing repeated material across calls can therefore produce a six-figure token count.

| Configuration | Calls to model | Tool calls | Cumulative input | Cached input | Uncached input | Output |
|---|---:|---:|---:|---:|---:|---:|
| GLM with Codex | 17 | 16 | 209,579 | 195,072 | 14,507 | 2,702 |
| Glimmer with Codex | 9 | 8 | 126,099 | 106,136 | 19,963 | 2,810 |
| Glimmer with OpenCode | 8 | 23 | 90,706 | 63,142 | 27,564 | 4,119 |

With Glimmer, OpenCode sent 35,393 fewer total input tokens but required 7,601 more uncached tokens, **38.1% more** relative to Codex. It also generated more output and made more tool calls. The experiment cannot assign the additional elapsed time to any one of those differences. GLM had the largest reuse share and the least accurate submitted review.

For an architect, the implication is to record both the model request and the tool exchange. A single total-token counter conceals repeated input. A cache percentage conceals the size of the remaining work. These are runtime-reported token counts, with no measurement of hardware cache lookups, energy or monetary savings.

## Why the repair result is stronger and narrower

Consider two users looking at the same film and the same year. One has dragged the timeline forward and presses Play. Playback should start at the film’s release. The other has watched to that year, paused and pressed Resume. Playback should continue from the paused year. The displayed year alone cannot tell the application which transition to make.

A patch that always resets the timeline could satisfy the first example and break the second. The evaluator exercises both histories across the two collections and release boundaries. The agent cannot alter those checks. The collections contribute 935 and 79 assertions respectively.

![Glimmer delivered the repair in 316.07 seconds with Claude Code, 351.09 with OpenCode and 454.18 with Codex.](figures/03-repair.png)

*Figure 3. Each accepted patch cleared all 1,014 checks. Claude Code finished 35.02 seconds ahead of OpenCode and 138.11 seconds ahead of Codex.*

The protected test gives a stronger basis for accepting this particular change than a prose judgement could. It still tests **one defect**. A thousand assertions cannot be treated as a thousand independent bugs. These runs establish neither visual correctness in a browser nor the ability to maintain unfamiliar systems.

## Choosing a configuration

![25 starts from 27 slots. Glimmer with Codex received the highest review grade. Claude Code delivered the quickest accepted repair.](figures/04-summary.png)

*Figure 4. Qualification uses nine starts. Each later task uses eight. No aggregate score combines quality, availability and elapsed time.*

| If the team needs… | Candidate from these runs | Constraint on the decision |
|---|---|---|
| A project review and a separately specified change | Glimmer with Codex | Its review finished 195.63 seconds inside the deadline. Confirm evidence and rerun tests before acceptance. |
| The shortest observed wait for this verified fix | Glimmer with Claude Code | Its review timed out. Keep diagnosis and the acceptance contract with the engineer. |
| An alternative that returned both outputs | Glimmer with OpenCode | Its review consumed 599.34 of 600 seconds. One completion gives little evidence about meeting a recurring deadline. |

The timing difference between the two Glimmer reviews matters more to me than the one-point gap in their grades. Of the two Glimmer answers, only the Codex review had arrived by the eight-minute mark. That is a retrospective reading of the timestamps. Changing the requested deadline could change agent behaviour. The [dashboard](status.html) lets readers apply their own cut-offs to the recorded observations.

## The cost of an incomplete session

![Of the recorded task time, 25.7 minutes on reviews and 29.5 minutes on repairs ended without a submitted review or accepted patch.](figures/05-delivery.png)

*Figure 5. The unit is elapsed task time. The 4/10 submission counts as delivered. No quality threshold was introduced after seeing the grades.*

| Clock | All starts | Submitted or accepted | Remaining time |
|---|---:|---:|---:|
| Eight reviews | 2,679.37 s | 1,138.52 s | 1,540.85 s |
| Eight repairs | 2,893.05 s | 1,121.34 s | 1,771.71 s |
| Combined | 5,572.42 s | 2,259.86 s | 3,312.56 s |

Dividing 3,312.56 by 5,572.42 gives **59.4%**. The denominator pools all sixteen substantive attempts across deliberately different configurations. Qualification, unstarted work, direct recall and selected follow-ups contribute no time to it. This is a description of the experiment. Applying that percentage to a deployed Glimmer fleet or an engineer’s salary would be unjustified.

### A failure warrants a different response depending on where it occurred

| Recorded end state | Starts | Observed evidence | Investigation before another run |
|---|---:|---|---|
| Infrastructure | 6 | Two empty compaction summaries, three output-limit stops, one truncated repair after two continuations | Retain the request that stopped, its termination reason and any incomplete tool response. |
| Repetition | 2 | GLM with Claude Code repeated work in both substantive sessions. | Compare consecutive tool calls and record whether the workspace changed. |
| Context limit | 1 | Cascade with OpenCode stopped during analysis. | Examine the assembled input, retained history, output reservation and rejection record. |
| Timeout | 1 | Glimmer with Claude Code supplied no final review in time. | Separate generation, tool execution and waiting before considering a larger budget. |

The two compaction failures occurred with Cascade and Claude Code. Codex reached the output ceiling on GLM repair and on both substantive Cascade tasks. OpenCode’s Cascade repair remained truncated. Those details come from operator records. The public CSV preserves the infrastructure category and cannot independently recover every message. A stopped session leaves the developer without a deliverable. It supplies limited evidence about the correctness of a patch the model might have completed.

## What fits on a 32 GB Mac

Three different limits matter. The **context window** bounds the material visible within a request. The **output allowance** caps a single response. The **deadline** applies across the entire series of calls and tools. Increasing one can leave the others binding.

| Glimmer with Codex | Requests | Largest input | Largest response | Cumulative output |
|---|---:|---:|---:|---:|
| Qualification | 4 | 7,566 | 166 | 506 |
| Review | 9 | 21,995 | 1,464 | 2,810 |
| Repair | 12 | 15,892 | 1,079 | 3,538 |

The review needed the largest single input. Its peak exceeded the earlier 16,384-position Codex template by 5,611 tokens before allowing for a response. The repair involved more calls but a smaller peak input. Reducing the review to 16K would have required different file selection, splitting or compaction. The observed requests cannot predict the quality of such a run.

The runner checked memory before admitting a checkpoint. Starting a 32K session establishes less than sustaining a full uncached prompt. In the three Glimmer review sessions, sampled host peaks were approximately 24.20 GiB with Claude Code, 24.40 GiB with Codex and 25.24 GiB with OpenCode. The largest peak across the eight started reviews was 27.61 GiB for GLM with Claude Code. These samples count active, wired and compressed host memory. They cannot establish per-model GPU allocation or a safe number of concurrent users. One configuration never started its review.

### Did direct recall predict task completion?

Phase B removed the coding client. A synthetic inventory contained three identifiers. The model had to return all three and derive a fourth answer. For each seed, the cold request needed zero cached tokens. The second request reused the prefix, required at least 80% cache reuse and reversed the derivation. A level required three successful pairs. Each request had 180 seconds and each model had a 33-minute budget.

![Glimmer cold median seconds increased from 81.9 at 16K to 121.6 at 24K and 156.0 at 32K. Warm medians were 37.1, 40.4 and 39.1.](figures/06-recall.png)

*Figure 6. Direct requests only. Three observations per condition at each completed Glimmer level. The warm question changed as well as the cache state.*

GLM and Cascade each passed their first cold 16K request. GLM recovered the three identifiers on the warm request and missed the derived field. Cascade reached the 4,096-token cap and returned zero correct fields. The stop rule ended both ladders. Glimmer passed all 18 requests across 16K, 24K and 32K. Its three cold 32K inputs contained 28,416 to 28,489 tokens, leaving room for output. The remaining budget prevented a 64K start. There is no result at 64K, 128K or beyond.

Phase C returned Glimmer to Claude Code at the largest verified level, 32K. It qualified in 52.49 seconds, timed out on review at 602.02 and passed repair in 287.31. Its selected window was the same size as phase A. This follow-up tests neither a larger window nor a new defect. The 16K pass belongs to direct recall. Structured fields may be easier to generate and check than prose. Format, task, tool use and timing changed together, so the study cannot isolate that effect.

## How earlier results fit

| Record | What happened | Why it is separate |
|---|---|---|
| Repeat 1 | Glimmer with Claude Code scored 10/10 in 497.40 seconds and passed repair in 358.05. Its 24K recall attempt timed out under a 90-second cap. | Default client settings, controller and recall deadline differed. The successful review cautions against treating the later timeout as a permanent limitation. |
| Repeat 2 | A plan was reused. | There are no fresh observations. |
| Earlier Cascade Full schedule | Nine accepts in 23 starts across 24 scheduled slots. All nine accepts were duration tasks. | A single headline count obscures task mix. The [historical schedules](COVERAGE.md) also include overlapping subsets. |
| Earlier Glimmer Standard schedule | Eight of twelve accepted, including three duration tasks, three Astropy tasks and two playback tasks. | Workloads, client versions and operating conditions differ. No pooled model ranking is warranted. |

MacBench ships Lite, Quick, Standard and Full profiles. The primary comparison in this paper is **Lite only**. Pilot calibrations, changed prompts, manual reviews and earlier schedules informed the design. They contribute no additional successes to the matrix.

## Limitations and conclusion

The configuration I would pilot depends on who owns the next decision. Where an engineer has already specified the fault, a protected test can decide whether the required transition works. Where the team is asking what remains unfinished, the review can itself change the acceptance decision. That requires traceable evidence and human review. In this experiment the best observed candidate for doing both jobs was Glimmer with Codex.

There was one machine, one application, one defect, a retrospectively selected baseline, fixed campaign order and one unblinded GPT judge. The design cannot distinguish a harness effect from variation between runs. It cannot establish statistical superiority, autonomous issue resolution, a human productivity gain, privacy compliance or total cost of ownership. Local inference describes where the model ran. Tool permissions, client telemetry, logs and external grading require their own review.

### A pilot an engineering team could defend

**Define the decision first.** Pick recent issues with acceptance tests, include code reviews that require identifying missing evidence, and agree on deadlines before running any candidate. Include the team’s existing workflow as a comparator. Set a maximum acceptable intervention rate and a policy for incorrectly declaring work complete.

**Run each configuration more than once.** Rotate client order, preserve interruptions, keep credentials outside disposable workspaces and record changes to prompts, dependencies and model revisions. Measure time to a human-approved change, developer minutes spent checking and correcting it, and the proportion returned by the deadline. Retain the unsuccessful attempts.

**Make the next decision on independent evidence.** Have two reviewers score anonymised answers, investigate disagreements and rerun protected checks. A team should expand use only for the classes of work that meet its pre-agreed requirements. For architecture testing, vary context and output allowance separately and repeat the same recall question under counterbalanced cache conditions.

## Reproducing the analysis

From a checkout, run `python3 -IB studies/suite/published.py` to reconcile the rows and stored grades, then `python3 -IB studies/suite/measures.py` to recompute elapsed-time shares and recall medians. Run `python3 -B studies/suite/test_lite.py` to check the frozen assets and sample. No model or credentials are needed for these checks.

The [dataset card](DATASET.md) links the [baseline](baseline.json), [extension telemetry](extension.csv) and [full matrix](results.csv). The [lab guide](README.md) describes the synthetic example and original operator requirements. The release contains identifiers and digests for Film Atlas. The private application, raw submissions, grading cards and operator environment remain outside it. An independent reader can check the published arithmetic and procedure. Regrading the prose or reproducing the exact live tasks requires additional access.

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
