# A, B and C in one local session

Use the **checkout** on the provisioned Mac. The controller reuses the MacBench 1.4.1 operator and its private lab. It is separate from the two published-format wheels. The run stays in the foreground with sleep prevention, no browser, no Docker and no background service. After one typed decision it progresses without prompts. Human scoring happens after execution.

## After the other project finishes

Close Docker Desktop and other competing applications. For the comparison, restart the Mac, connect AC power and start oMLX with the three reviewed checkpoints available and unloaded. Keep the lid open and the terminal open. Use the existing memory guard and keep all other clients off this endpoint.

From the repository root, use these offline commands to see the plan and check a run.

```sh
./tools/bench.command plan
./tools/bench.command status
```

The one-command start includes native preflight. To check the Mac without model loading, use `./tools/bench.command preflight` separately. A successful standalone check never authorises inference.

```sh
./tools/bench.command run
```

Review the model IDs, phases and limits, then type the displayed phrase in the same Terminal. Press Return to defer. No approval is stored for another process or future start. A new repeat is an independent experiment. Use the same `--repeat 2` (or another number through 20) on every command for that repeat. Repeat 1 is the default.

## What it runs

| Phase | Fixed conditions | Decision |
|---|---|---|
| A · standard | GLM, Cascade, Glimmer in sequence. Claude Code, 32,768 positions, 4,096 response cap, 3/10/20 minute Lite tasks. | Keep all results, including refusals and timeouts. These are the existing 1.4.1 Lite campaign IDs. Already recorded attempts are never replayed. |
| B · capacity | Same three models. Direct local chat requests with synthetic inventory data, no agent or shell access. A level has three seeds, each with an initial and a prefix-reuse request. | Ascend while every request qualifies, the full forecast fits, and the safety window allows it. |
| C · practical | Repeat timed Lite with a fresh workspace and client qualification, using the largest verified B context for that model. | Hold every other condition fixed. A second 32K run is an independent observation. If no level qualifies, record a skip. |

A client qualification failure blocks the other coding tasks in that campaign. B remains independent, and C has its own qualification. The configured C limit is the highest tested passing setting within this schedule. Its usefulness, speed and correctness are what C measures. Avoid describing it as a globally optimal configuration.

## Choosing a time budget

Use the 99-minute B option for a first comparison. These commands preview the schedule, optionally check the idle Mac, then start the batch with a single owner decision. The start includes its own preflight.

```sh
./tools/bench.command plan --b-minutes 99
./tools/bench.command preflight --b-minutes 99
./tools/bench.command run --b-minutes 99
```

| B option | Per model | Per request | Total B | A + B + C allocation |
|---|---:|---:|---:|---:|
| `--b-minutes 99` | 33 min | 180 s | 99 min | 4 h 57 min |
| `--b-minutes 360` (default for a new repeat) | 120 min | 600 s | 6 h | 9 h 18 min |

A and C each allow 99 agent minutes. B charges checks, loading, sizing, requests and cleanup to each model. Unused time stays with that model. A six-request level can use up to 18 minutes of generation under the shorter schedule. There is no guaranteed number of completed levels. The controller stops scheduling work early to leave room for cleanup. A and C setup, grading, recovery and any required cleanup can extend elapsed time beyond the table. The overall safety window remains 12 hours.

The first preflight or start saves the budget for this repeat. Resume with the same repeat to retain the budget and elapsed B time. Pick a fresh `--repeat` to change the budget. If the process was killed with an open timer, check cleanup and preserve the evidence before starting a new repeat.

A request `timeout` means the response exceeded its deadline. A level marked `time_budget` had insufficient time left to proceed safely. Neither establishes a memory limit. Report the highest fully verified level within the chosen budget, and keep results for different budgets separate. C uses only complete passing levels.

## How B measures context

1. Use 16,384, 24,576, 32,768, 65,536, 128,000, 262,144, 524,288 and 1,048,576 positions in order. Skip unsupported levels. Require the full [uncached memory estimate](context.md) before B and C. A keeps the standard 1.4.1 warning policy. Never relax the oMLX guard. The first boundary ends ascent for that model.
2. Subtract 4,096 response positions. Generate deterministic distractors and three seeded build IDs near 5%, 50% and 95% of the inventory by line. Size both question variants using the loaded model's chat tokeniser to at least 99% of the input target without exceeding it. Store actual rendered length. The controller requires usage to confirm the same input length.
3. Begin each pair with a fresh random prefix. Reuse the prefix and inventory for the second question, changing the final cross-reference. Only the direct chat transport of the reviewed relay is used. No OpenCode agent runs in B. Require zero observed reused tokens for cold and at least 80% for warm. Missing or different counters make that condition inconclusive. They cannot earn a pass.
4. Score three exact values and one combination of two distant values. Both answers must be correct on all three seeds within the deadline. After an incorrect answer finish its pair if safe, then stop ascent. Stop immediately on a refusal, loop, timeout or unverified condition. Record visible response latency, elapsed time, cache use, observed memory, swap and checks. A failed probe never changes A.
5. Keep the smallest failing or skipped level and the largest fully verified level. Report these observations with their cache and time conditions. The controller never infers million-token capability from a model declaration.

## Match the Claude client to the benchmark window

Select the client profile with `--claude-profile` on a **fresh repeat**. The first preflight or run fixes the profile for that repeat. The runner builds an isolated child environment. It never edits shell startup files, user Claude settings or subscription sessions. Leave the variables unset in your own shell.

| Profile | Claude attribution | Client context and output |
|---|---|---|
| `default` | Client default | Client default |
| `header-off` | `CLAUDE_CODE_ATTRIBUTION_HEADER=0` | Client default |
| `matched` | Client default | Match the trial |
| `matched-no-header` | `CLAUDE_CODE_ATTRIBUTION_HEADER=0` | Match the trial |

For both matched profiles, `CLAUDE_CODE_MAX_CONTEXT_TOKENS` equals the total trial window. A uses 32,768 and C uses the largest fully qualified B window for that model. `CLAUDE_CODE_MAX_OUTPUT_TOKENS` equals the trial output cap of 4,096. The relay already bounds output at 4,096. B measures the engine directly and keeps the same synthetic prompt protocol.

Claude Code [resolves custom model windows](https://code.claude.com/docs/en/model-config#which-ids-claude_code_max_context_tokens-applies-to) according to the model ID. Before a matched coding session the sandbox receives a synthetic reply and the runner checks the client's reported context. It also records the requested output limit and the value reported in the client result separately. An unexpected context stops the session. The [attribution block](https://code.claude.com/docs/en/llm-gateway-protocol#system-prompt-attribution-block) is part of the system prompt. For either header-off profile the runner checks its absence on outgoing Messages requests and runs an extra dry control with client defaults during initial preflight. Only counts are saved by the header check. The pinned oMLX converter already skips structured billing blocks, so a wire-level change may leave the model input unchanged.

Example for a new comparison with repeat 1. The run includes preflight.

```sh
./tools/bench.command run --repeat 3 --b-minutes 99 --claude-profile matched-no-header
./tools/bench.command status --repeat 3
./tools/bench.command compare --repeat 3 --against 1
```

Use the comparison command to pair A by model and task. It checks the protocol, checkpoint catalog, user prompt and fixture identifiers and reports outcomes, elapsed time, peak input, cached input share, header observations and reported client context. A missing result can leave the reported window unknown. Old runs did not measure header presence. The plan records the selected profile, including in the exported manifest. A fresh A trial is required when changing profiles. The 90-second and 180-second B screens are separate experiments.

Interpret `default` versus `matched-no-header` as a combined configuration change. Compare `matched` with `matched-no-header` to isolate attribution while holding token settings fixed. Use repeated trials for performance claims. A fast failure is still a failure. Keep the same machine, model versions, task order, context, power and memory conditions across repeats.

## Reusing an existing A baseline

For a fresh capacity comparison, keep all three completed A campaigns together. A new repeat can reference an earlier A and run only B and C. The following example uses repeat 1 as the baseline. If a lease is outstanding, resolve it first using the appropriate recovery procedure below.

```sh
./tools/bench.command plan --repeat 2 --reuse-a 1 --b-minutes 99
./tools/bench.command run --repeat 2 --reuse-a 1 --b-minutes 99
./tools/bench.command status --repeat 2
```

The controller verifies the original protocol, checkpoint catalog, campaign plans, outcomes, analysis submissions and cleanup. It records a digest of the baseline. Human scoring can follow execution. New probes and C runs use repeat 2. The export retains the original A repeat numbers. Count each A observation only once in a paper. B and C now have a combined allocation of up to 198 minutes, plus setup and grading outside the timed tasks.

### Queued unload after a Glimmer 24K timeout

oMLX 0.8.8 can acknowledge an unload with HTTP 202 while cancellation finishes. The ABC controller sends a single unload request and checks that the same host, server session and owner reach zero model residency. An unexpected response, activity or drain timeout keeps the lease for inspection.

For a held first repeat with this specific Glimmer timeout, leave oMLX running in the same session with all models unloaded and other clients closed. Connect AC power. In Mac Terminal, use this one-time command from the repository root.

```sh
./tools/resume-bc.command
```

It verifies the baseline, invokes `./tools/bench.command recover --repeat 1`, then runs the repeat 2 preflight and shows the owner start prompt. Recovery alone checks the matching retained lease, idle server, original receipts and settings. It restores the saved 16K/4K text profile, confirms zero residency, and reconciles the lease through the coordinator. It never loads a model or issues another unload. The original hold and uncertain receipt remain intact alongside a separate recovery receipt. If recovery stops, preserve the lease and inspect the message. Never delete the lease manually.

Repeat 1 used a 90-second probe limit. Repeat 2 uses 180 seconds with the same 33 minutes per model. Keep their measurements separate. Use `--repeat 2` for status, review and export. After successful recovery, use `./tools/bench.command run --repeat 2` to resume a safely interrupted repeat 2. A new approval is required.

## While running and after a stop

Run `./tools/bench.command status` in a second terminal. This reads the journal without contacting oMLX. A timestamp is the last recorded activity. It cannot prove a worker is still alive. Original coding logs remain in the private study directories. The batch journal and summary are under `$MACBENCH_HOME/studies/abc-v1/<repeat>`, defaulting to `~/.macbench/studies/abc-v1/<repeat>`.

Use Ctrl-C to stop. After a recoverable coding failure the controller verifies owned unload and restoration before another independent task. It rechecks host identity, files and isolation before the next load. Uncertain ownership, a changed server, failed controls, unsafe host state, cancellation or unresolved cleanup stop automatic progress. Inspect receipts before restarting. Never delete a lock, lease or pending receipt to force a run.

Reissuing `run` with the same repeat requires a fresh decision. It skips completed work and can resume between verified seed pairs. An interrupted in-flight probe or unresolved running slot is held for diagnosis. Preserve evidence and use a new repeat only after cleanup is confirmed. A completed batch refuses a duplicate start.

## Review and export

```sh
./tools/bench.command review
./tools/bench.command export --out .local/abc-repeat-1
```

Read each pending answer at its displayed path and enter the [five scores](../studies/lite/README.md#score-the-review). Press Return to defer. No partial answer receives a quality grade. A finished controller can still have missing submissions, failed tasks, skipped models or reviews outstanding.

Export requires a fresh directory, verified cleanup, consistent protocols and completed grades. It writes separate A and eligible C trial tables, B measurements and a checksum manifest with selected contexts. Missing grades or counters remain missing. Inspect the export before publication. Keep all private evidence, transcripts, session receipts, tool arguments and local paths out of Git.

[Standard run card and observation log](../studies/lite/context-notes.md) · [Individual campaign commands](studies.md)
