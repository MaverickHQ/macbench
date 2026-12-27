# Using MacBench

Use the installed `macbench` command or `./bin/macbench` from a checkout. Both offer interactive sessions and benchmark commands. [Installation instructions](../README.md#quick-start).

## Compare coding models

Use `macbench study profiles` for the five live study designs and `macbench study paper` for paired Lite progress. The [study guide](studies.md) explains deadlines, preflight, execution, review and export. The existing `macbench profiles list` and `run --offline` commands operate on the earlier recorded controls.

## Start a local session

```sh
macbench claude glimmer . --offline
macbench claude glimmer . --check
macbench claude glimmer .
```

The first line previews your selection. The second checks the local client and model listing. The third gives control to your coding client. See [local sessions](sessions.md) for model aliases, client differences and security considerations.

The original `python3 -m macbench` entry point **in the source tree** runs the frozen 1.2.0 benchmark core. Use `./bin/macbench` or `python3 -m macbench.interactive` there for the full CLI. Both installed wheels expose the full interface via `macbench` and `python3 -m macbench` outside the checkout. The release scope in benchmark reports still refers to the historical 1.2.0 lab.

## Run two recorded controls

```sh
export MACBENCH_HOME="$PWD/.local/demo"
macbench profiles list
macbench plan --matrix examples/controls.json
macbench run --offline --matrix examples/controls.json --request-id demo-001
macbench status --request-id demo-001 --json
macbench report --campaign latest --format csv
```

The plan lists the slots and a digest of their inputs. Save the campaign ID printed after `FINISHED`. The alias `latest` is convenient in a private demo home. Use the exact ID when other runs may be present.

By default the journal lives in `~/.macbench`. A command's `--home PATH` overrides `MACBENCH_HOME`. Repeating the same request and inputs is safe. Changing the inputs under an existing request ID causes a conflict.

## Compare the controls

```sh
macbench compare --factor model \
  --base latest --base-key good \
  --candidate latest --candidate-key broken --json
```

The control matrix changes the recorded response and leaves the ordering task fixed. Inspect the matched pairs and reasons in the JSON. The microsecond timings of a recorded answer say nothing about inference speed. For a single control, use `--profile sample-good --task order` instead of `--matrix examples/controls.json`.

## Inspect readiness

```sh
macbench doctor --target reader --json
macbench readiness --json
```

The first command checks the reader. The second is a planning check for future live comparisons. **Exit 5 is expected** without a verified live setup. It lists Qwen, Dory and Meta Glimmer 1.5 with OpenCode, followed by the same Qwen checkpoint with Qwen Code. These are proposals. The command makes zero model calls. It cannot discover current residency or issue permission.

The optional `--evidence FILE` takes a JSON object with `profiles` in the four-row order above and one `host` object. See [readiness.py](../macbench/readiness.py) for the exact labels and validation.

- Each profile includes model, harness, checkpoint, revision, licence, conversion, version, context, required, supported, overhead, weights and controls. Context and required are token counts. Overhead and weights are bytes. Controls is the digest of the shared settings.
- The host record supplies available memory and free disk in bytes, AC power, endpoint idleness, isolation and cleanup as boolean observations, and the pressure level. The exact keys are `available`, `disk`, `ac`, `idle`, `isolated`, `cleanup` and `pressure`.

A complete proposal can be eligible for review while the live state stays on hold. The private owner verifier and lab history are absent here. A reader can be ready for offline work while `release status` correctly reports a hold.

## Automation

For benchmark commands, use `--json` for one response object. Interactive sessions use the selected client’s terminal interface and exit status. Read `state`, `code`, `campaign_id`, `data` and `next_action`. Use `watch --campaign ID --ndjson` for event streams. Store the last sequence number and pass it with `--after` on reconnect. Detaching a watcher leaves the campaign unchanged.

| Exit | Meaning |
| ---: | --- |
| 0 | Command completed. Read the verdict separately. |
| 2 | Invalid arguments or input |
| 3 | Missing resource or capability |
| 4 | Request or state conflict |
| 5 | Live work on hold |
| 6 | Evidence could not be verified |
| 7 | Timeout |
| 8 | Internal error |
| 130 | Interrupted or detached |

Use `report --campaign latest --out NEW_FILE` for a fresh report. An existing output is protected. An unverified diagnostic requires `--diagnostic --out NEW_FILE`. Never count a diagnostic as a grade.

## Study diagnostics

Use `macbench study paper --mode timed` for the three-model schedule and `macbench study report` for an offline Markdown comparison. The report matches the profile, budget, context, mode and repeat. It lists the three models together. Run `macbench study context --tokens 32768 --available-gib 22` for a memory estimate. See [operator instructions](studies.md) for the release-specific campaign IDs and local evidence.

[Back to overview](../README.md)
