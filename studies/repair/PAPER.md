> Historical pilot appendix. The active publication covers Lite only. Earlier proposals for additional defects are retired.

# Which local coding agents finish the repair?

### Repeated playback fixes, incomplete reviews and context limits on a 32 GiB Mac

MacBench Lite · Exploratory technical report · Draft 0.1 · 27 December 2026

## Abstract

A coding agent can pass a tool check and still fail to deliver an edit. We studied three local 4-bit checkpoints using Claude Code on one Mac. All six fixed-window qualification attempts succeeded. Two of six corresponding repair attempts passed the protected checks, both from Muse Glimmer. Glimmer also passed 18 consecutive synthetic recall requests in the revised screen, yet missed the project analysis deadline twice that day. These observations justify using Glimmer as a reference for this repair. The evidence covers one defect, two configurations and a selected follow-up. It cannot establish a general model ranking.

## Question and unit of measurement

Can a model and coding client deliver a correct repair in 20 minutes under a fixed memory and context budget? We measure the complete system, including client decisions, tool output, server limits and grading. A trial starts when a timed task begins. An infrastructure stop counts against end-to-end completion. We distinguish it from a submitted patch that fails tests. Preflight holds without a started task stay in the operational record.

The question arose after inspecting the results. The [next study](DESIGN.md) specifies a prospective hypothesis and a way to disprove it. Readers can [recompute the tables](README.md) before interpreting the findings.

## Method

One 32 GiB Mac ran oMLX 0.8.8 and Claude Code 2.1.358, one checkpoint at a time. The text-only Glimmer profile omitted its vision encoder. The checkpoint IDs and revision pins are in the [run card](DESIGN.md). Each Lite session had three separately timed tasks. Qualification tested basic tool use in three minutes. Analysis required a read-only Film Atlas project review in ten minutes. Repair allowed twenty minutes to correct playback so a fresh play starts at release while resume preserves an intermediate year. Two collections contributed 935 and 79 protected checks. An accepted repair is one observation, even though the grader tests 1,014 cases.

**A, fixed window.** All three models ran in the order GLM, Cascade, Glimmer. The prompt and fixture digests for each slot match across sessions. The server window was 32,768 positions with a 4,096 output cap. Repeat 1 used default client settings. Qualification logs reported a million positions and a 32,000 output maximum. In repeat 3 the isolated client reported 32,768 and requested 4,096. The client attribution block was disabled. Repeat 1 did not measure that block. Several settings changed together. The controller also changed between campaigns, and repeat 3 was split after a hold. Timing differences are descriptive.

**B, direct recall.** The server received a synthetic repository inventory with three identifiers and a fourth answer derived from two of them. Claude Code was absent. Within each seed, the second prompt reused the prefix and reversed the derivation. Each level required all four checks on three pairs, exact rendered input accounting and verified cache counters. The first request required zero cached tokens, the second at least 80% reuse. Input targeted 99–100% of the window less 4,096 positions. An incorrect response stopped ascent. Per-request deadlines were 90 seconds in repeat 1 and 180 seconds in repeat 3, with 33 minutes per model. The tests reuse facts across repeats.

**C, selected window.** Only a model with a completed qualifying level could proceed. Only Glimmer ran C. Its selected window equalled A, so the result measures a second run at 32K. It cannot estimate a benefit from increasing context.

## Results

| Phase A | Qualifications | Analyses delivered for review | Repairs accepted | Repair outcomes in order |
|---|---:|---:|---:|---|
| GLM | 2/2 | 0/2 | 0/2 | Repetition twice |
| Cascade | 2/2 | 0/2 | 0/2 | Context overflow, then compaction failure |
| Glimmer | 2/2 | 1/2 | 2/2 | 358.05 s and 316.07 s |

Glimmer’s repeat 1 analysis earned 10/10, with 2/2 each for architecture, scope, evidence, open tasks and usefulness. The operator entered the scores after seeing an AI recommendation. This was an assisted assessment with no independent second rater. A fast stop earns no speed advantage. All successful repairs passed all checks. The [complete table](RESULTS.md) retains elapsed times for failures.

### What happened before the edit?

In repeat 3, Glimmer reached its first edit at 247.5 seconds. Its nine tools returned 6,977 characters. Cascade called 33 tools, recorded 14 tool errors and received 85,172 characters. Its 35,477 output tokens accumulated over 27 requests. Both Cascade tasks stopped when conversation summarisation returned an empty response, including the repair started in a fresh session. In repeat 1 the server had rejected inputs of 33,137 and 32,800 tokens. These are distinct failure paths. Early stopping, task progress and tool use influence one another, so the tool counts alone cannot explain the result.

GLM used only 7,247 tool-result characters in the repeat 3 repair. Its peak completed input was 5,261 tokens. The visible response degenerated into repeated punctuation, as it had in repeat 1. A short prompt and few calls did not ensure completion. Separating decoding, template and harness effects requires controlled changes.

The selected Glimmer follow-up passed the repair in 287.31 seconds with nine tool calls and one tool error. The analysis stopped at 602.02 seconds, just as in repeat 3 A. The same system can perform a narrow fix reliably here and struggle with an open-ended review. The third repair is useful corroboration, but including it only for Glimmer in the main table would bias the comparison.

### What did a larger window buy?

Glimmer passed 16K in repeat 1 and timed out on the first 24K request. In repeat 3 it passed all six requests at each of 16K, 24K and 32K. All three 24K cold requests took 113–122 seconds, exceeding the old allowance. At 32K actual inputs were 28,416–28,489 tokens. Median cold and warm times were 155.97 and 39.08 seconds. The scheduler did not have enough budget left to start 64K. No upper memory limit was observed.

Cascade twice passed the first cold request and failed the warm request at 16K. Each warm response used all 4,096 output tokens and scored zero. Malformed arrays also score zero. The question and cache state changed together. These records cannot establish a cache defect or distinguish loss of facts from incomplete output. GLM passed its first cold request then timed out warm in repeat 1. In repeat 3, GLM passed the 16K cold request in 62.32 seconds. The warm request reused 12,032 of 12,252 input tokens and finished in 24.19 seconds. It returned all three identifiers correctly and missed only the fourth, derived string. This error occurred within the deadline. Neither GLM nor Cascade qualified for C.

### Operational failures matter

Repeat 1 stopped after a queued unload. A separate receipt confirms restored settings and cleanup. Repeat 2 stopped in preflight with 17.73 GiB available against 19.35 required. It added no observations. Repeat 3 initially stopped after loading GLM, before qualification. The failing host check was not recorded. It later resumed after verified cleanup. All 21 coding rows and 33 direct requests in this snapshot recorded zero swap growth. Those samples cannot rule out transient pressure or establish that a longer prompt fits.

## Interpretation

The useful distinction on this machine was between starting a tool session and delivering verified work. All three configurations passed qualification. Only Glimmer repeatedly repaired this defect. Its clean recall record also failed to guarantee a timely review. For a user choosing a checkpoint for this specific workflow, Glimmer is the provisional reference. For a researcher, the important missing comparison is how often that advantage survives a different defect, a different task order or a different client.

These data support no inference about dense versus mixture-of-experts architectures, relative hardware efficiency, or the causal benefit of disabling attribution. There was one Mac, fixed order, no random assignment, different request budgets, correlated seeds and repeated exposure to one fixture. Neither the six requests per level nor the individual grader assertions constitute independent model trials. We report counts and times without significance tests.

## Evidence and availability

The [coding records](coding.csv), [request records](probes.csv) and [level decisions](levels.csv) are reduced observations. [Replay](replay.py) checks pair ordering, cache thresholds, completion, shared inputs and counts. It cannot re-grade private workspaces or authenticate the original logs. The [evidence inventory](EVIDENCE.md) separates older studies and missing observations. The [portable challenger](challenge.py) is a new experiment for public use. None of its scores appear above. This draft is a local research snapshot pending release clearance.
