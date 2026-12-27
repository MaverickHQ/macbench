# Evidence inventory and exclusions

Execution cutoff 27 December 2026, 12:51:57 GMT. Grade recorded at 12:56:06 GMT. Repeat 3 finished with verified cleanup. Missing and unstarted observations do not earn a zero score.

| Evidence | Coverage | Role |
|---|---|---|
| Interactive Cascade Duration pilot | Baseline and P01–P05 including the blocked P05. Five pass, one fail, one blocked | Tool and prompt tuning history only |
| Archived Cascade study | 24 planned slots, 23 starts, nine on-time accepts, one skipped and three additional excluded records | Historical reference. All nine accepts were Duration |
| Standard comparison | Glimmer 8/12 versus archived Cascade 3/12. Duration 3 vs 3, Astropy 3 vs 0, Watchlist 0 vs 0, Playback 2 vs 0 | The Cascade rows are a subset of the archive. Client versions and run conditions varied |
| Standalone Glimmer playback | OpenCode passed 935 + 79 checks in 433.92 s with modified instructions | Exclude from Standard and Lite |
| Completion plan | Twelve planned, zero ended | No results. Context, prompt and deadlines would all change |
| Interactive Glimmer review | Three recorded HTTP 400 outcomes including a recovery abort | Different prompts and manual conditions. No quality grade |
| GLM Lite 1.4.0 calibration | Qualification passed. Analysis and repair hit guard rejections at 19,755 and 17,665 input tokens | Used in sizing. Exclude from independent validation |
| ABC 1.4.1 A | Two executed repeats × three models × three tasks | Main six sessions. Repeat 2 reused a plan only |
| ABC B | 11 requests in repeat 1 and 22 in repeat 3. Ten level records including an unstarted 64K level | Separate by deadline and cache condition |
| ABC C | One selected 32K session, three tasks | Secondary repeat only |

Earlier studies are contextual summaries from local project records, outside the replay data. They are not additional independent trials. Local copies of those records, user prompts, agent messages, workspaces and API credentials are excluded from the bundle.

## Reading the data

- Coding keys are repeat, phase, model and slot. L1 is tool qualification, L2 analysis, L3 repair. The two digest columns identify the task prompt and fixture. They do not attest to identical tool conversations. Blank checks mean no recorded grade. Only an accepted L3 with 1,014 checks and zero wrong counts as a repair success.
- Request keys are repeat, model, context, seed and condition. Correct is the count of exact fields out of four. The fields column records Y or N for north, middle, south and the derived string in that order. Rendered is the tokenizer count, actual the server count. Empty counters on a timeout are unknown. A reported timeout may include cancellation overhead. Cached tokens are per request in probes and summed in coding.
- Level records show the scheduler decision and cleanup. A recovered level keeps the original interrupted receipt in private storage. A time budget stop with zero attempts is untested. A missing selection while B is pending is not a failed C attempt.
- Times are seconds. Memory units are bytes. Peak host memory uses sampled active, wired and compressed pages. Swap growth is measured against session start. Neither is a complete GPU allocation trace.
- The original operator logs supply failure details such as the compaction message. These interpretations are not independently reconstructible from status labels alone. No private traces are needed for table replay.

## Outstanding decisions

1. GLM and Cascade were ineligible for C after warm errors at 16K. Glimmer C ran at 32K. Repeat 1 ended before C.
2. The operator entered 2/2 on all five dimensions after seeing the AI recommendation. Only Glimmer repeat 1 received a grade. Missing answers remain unscored.
3. Additional levels for Glimmer need a separate budget. The working 128K plan means 128,000 positions. Neither 64K nor 128K is verified. The 512K and 1M estimates are outside the results.
