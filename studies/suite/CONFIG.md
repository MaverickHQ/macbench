# Glimmer with Codex · measured configuration

The repeat 4 result applies to a configured, local, single-agent workflow. The runner reused a common comparison profile. We found no special Codex prompt, model training, adaptive parameter search or retry selected for this pairing. We did not run a stock-default control.

| Layer | Setting used | Evidence |
|---|---|---|
| Model | Muse-Glimmer-1.5-30B-MLX-4bit, revision 1ede117ae1ba2dc0b9fa8bc840bf5bd809d6b607 | Pinned checkpoint and job records |
| Runtime | oMLX 0.8.8, loopback, model fallback off | Operator checks |
| Glimmer | Text tasks, skip_vision_encoder=true | Temporary model target in macbench/study/machine.py for all Glimmer clients |
| Codex CLI | 0.180.0, ephemeral exec, Responses API at /v1/responses, store=false | Client version and request paths in receipts, pinned bridge |
| Context | 32,768 positions in Codex and oMLX | Per-task config.toml and model target |
| Generation | max_output_tokens=4096 per response, temperature=1.0, top_p=0.95, top_k=64 | Pinned comparison relay and glimmer15/settings.py |
| Reasoning | medium requested via reasoning.effort and chat_template_kwargs.reasoning_effort | Relay normalisation. Effective model effort unmeasured |
| Isolation | Native workspace, fresh client home, one agent, apps and web search disabled, no direct shell network | Generated client settings and native launcher |
| Tasks | 180 / 600 / 1,200 seconds, one attempt per started task | Frozen plans and outcome rows |

## What changed from earlier work?

The native comparison setup started with a 16,384-position Codex template. The study bridge replaces that value with the selected context before each task. This was a common 32K design choice. Glimmer's peak L2 request reached 21,995 input tokens. A 16K session would have had to reduce that request or manage context differently. We cannot infer the outcome of a 16K rerun.

The bridge also asks agents to keep tool output compact, inspect selectively and reserve room for the final answer. The analysis is read-only. The repair permits a timeline-module change only. These constraints apply across the comparison. The Claude attribution-header change belongs to Claude alone. The GLM thinking override belongs to GLM alone.

## What actually reached the relay?

| Glimmer + Codex | Requests | Largest input | Largest single output | Total output |
|---|---:|---:|---:|---:|
| Qualification | 4 | 7,566 | 166 | 506 |
| Analysis | 9 | 21,995 | 1,464 | 2,810 |
| Repair | 12 | 15,892 | 1,079 | 3,538 |

Counts include multiple tool turns. The largest observed output was below the per-response ceiling. The relay requested the same sampling values for the other Codex models. GLM repair and both Cascade substantive tasks ended with max_output_tokens. Those failures alone cannot show whether changing the ceiling improves task quality.

## Reproduce or compare

Run `python3 -IB published.py` to inspect the frozen observations. [experiment.json](experiment.json) records the requested settings and observed request summaries separately. [extension.csv](extension.csv) contains per-task metrics. The source lock covers the original comparison lab, including option_a/trials.py, glimmer15/settings.py and the native client bridge. The distribution does not include that private runtime.

For an independent run on the provisioned Mac, choose an unused repeat number and use the same selectors for preflight, run and status.

```sh
python3 -IB runner.py preflight --model glimmer --profile lite --harness codex --context 32768 --repeat 5
python3 -IB runner.py run --model glimmer --profile lite --harness codex --context 32768 --repeat 5
python3 -IB runner.py status --model glimmer --profile lite --harness codex --context 32768 --repeat 5
```

The interactive MacBench shortcut opens a working session. It does not reproduce the timed protocol. Keep ordinary permissions and approval settings in your personal environment. The benchmark's unattended execution relies on its disposable sandbox. Record any changed settings as a separate condition.
