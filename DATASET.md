# MacBench Lite dataset card

**Observation unit** · one scheduled task for a model and coding client, including unstarted tasks. Snapshot dated 27 December 2026. The publication key is (Harness, Repeat, Model, Task). Repeat identifies the campaign. It does not count attempts.

## Files and provenance

| File | Contents | Use |
|---|---|---|
| [results.csv](results.csv) | Nine configurations × three tasks | Primary comparison, 27 rows |
| [baseline.json](baseline.json) | Claude repeat 3 A, B and C | Use only the nine primary_a rows in the comparison |
| [extension.csv](extension.csv) | 18 Codex and OpenCode repeat 4 rows | Outcome, clock, available telemetry, rubric and digests |
| [experiment.json](experiment.json) | Client pins, plans, configuration and dataset digests | Distinguishes post-run hardware inventory from baseline metadata |
| [tasks.json](tasks.json) | Exact prompts, budgets and fixture fingerprints | Reconstruct task instructions without model answers |
| [METHOD.md](METHOD.md) | Criteria, failure codes and rubric | Interprets the journal and human review interface |

Use `python3 -IB published.py` from this directory. It verifies the stored plans and hashes, checks the matched tasks and scores and reconstructs the publication CSV and HTML. It reads historical coding, level and request records from the adjacent repair study in a checkout or the lite folder in the review bundle. It does not run inference, regrade prose, or independently verify the original logs.

## Reading the columns

- Harness is claude, codex or opencode. Model aliases map to exact checkpoint IDs and revisions in experiment.json. L1 is tool qualification, L2 is read-only analysis and L3 is repair.
- Seconds measures elapsed agent time through exit or stop, including tool calls and stop overhead. A blank time denotes an unstarted slot here. Blank metrics elsewhere mean unavailable. Never impute zero.
- An accepted L1 or L3 passed its mechanical checks. Scored L2 means an answer was graded, with no pass threshold. Only three L2 rows have scores. Each total sums five equally weighted 0–2 dimensions. The blocked L2 and L3 follow one failed qualification.
- In extension.csv, output is the per-response allowance. output_tokens is cumulative. peak_input is the largest recorded input. cached_tokens counts reusable input across requests and can exceed the context window. Memory fields ending in bytes record bytes. Timing fields ending in _s record seconds. checks and wrong count assertions on the same defect.
- Figure 2 uses the three scored L2 rows in extension.csv. Each has cache_samples equal to requests. Cache share is cached_tokens / cache_input. Uncached input is cache_input minus cached_tokens. Peak uncached is max_uncached_input. These quantities describe input tokens reported by the runtime. They do not measure physical KV-cache lookups, unique text, or time saved. Output sums generated tokens over all turns. The tools field counts tool calls recorded on those turns.
- Figure 5 sums Seconds across started L2 and L3 tasks. Delivery means scored for L2 and accepted for L3. The dashboard thresholds apply to elapsed time in those same rows. All original qualifying conditions remain in force.
- Figure 6 uses medians of the three exact Glimmer passes per condition and context in baseline.json direct_b. Run `python3 -IB measures.py` from this folder to reproduce both derived figures.
- Raw outcomes preserve infrastructure as a category. Finer diagnostic explanations in the paper come from operator logs. The exported CSV alone cannot establish those mechanisms. The review field reflects the recording interface. A GPT session supplied the three ratings.
- The direct recall diagnostic comprises 22 repeat 3 requests. Its six level rows include an unstarted 64K level. Three selected phase C tasks, repeat 1 observations and optional historical schedules are excluded from the 27 primary rows.

## Availability

The original 28-file Film Atlas Git fixture is private. The repository includes the derived measurements, task text, input fingerprints, synthetic example and protected repair checks. The example changes the data and cannot be pooled with these runs. Owners of the original commit can use the verified import in [the lab guide](README.md). We exclude private model responses, screenshots, credentials, session traces and weights. The public evidence supports checking the arithmetic and our stated scoring rationale. Independent review of answer quality requires authorised access to original submissions.

## Extension policy

Preserve the frozen files. Give new campaigns distinct identifiers, record the environment and task hashes, include failures and publicise any deviations. Report completed, attempted and scheduled denominators separately. Never average blocked tasks or missing reviews into a quality score. Label any new grader, hardware, prompt, fixture or timeout as a separate condition.

---

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
