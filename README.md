<div align="center">

<img src="docs/images/macbench-banner.png" width="100%" alt="MacBench">

# Local LLM MacBench

**Which local coding setup would you trust with a project review and a bug fix?**

[Read the article](studies/suite/SUBSTACK.md) · [Technical paper](studies/suite/PAPER.md) · [Dataset](studies/suite/DATASET.md) · [Documentation](docs/README.md) · [Run options](#compare-local-coding-models) · [Interactive CLI](#quick-start)

</div>

## MacBench Lite research

We tested GLM, Cascade and Glimmer with Claude Code, Codex and OpenCode on one 32 GB Apple M6. Glimmer repaired the same playback defect in all three clients. Claude Code delivered its fastest accepted patch. Codex delivered its highest-rated project analysis.

![Nine configurations on three tasks. Only Glimmer returned accepted repairs. Two GLM tasks were blocked after qualification.](studies/suite/figures/01-outcomes.png)

**27 scheduled · 25 started · 3 gradeable reviews · 3 accepted repairs.** One attempt per task on one project supports a practical recommendation for this setup. The measurements cannot establish a general model ranking. [Limitations and future work](studies/suite/PAPER.md#limitations-and-conclusion)

### Verify the published results

From a checkout with Python 3.9+, no model downloads or API credentials required.

```sh
python3 -IB studies/suite/published.py
python3 -B studies/suite/test_lite.py
```

[Results CSV](studies/suite/results.csv) · [Client metrics](studies/suite/extension.csv) · [Claude baseline](studies/suite/baseline.json) · [Task prompts](studies/suite/tasks.json) · [Settings](studies/suite/experiment.json) · [Rubric](studies/suite/METHOD.md)

The repository includes the measured dataset and a synthetic practice project. The original Film Atlas input and live operator environment are private. [Prepare a packet or verify an authorised fixture](studies/suite/README.md#start-here). Replaying recorded outcomes cannot independently check the private submissions.

## About

| Goal | Entry point | Requirements |
|---|---|---|
| Inspect the paper and figures | [Study index](studies/README.md) | Browser or Markdown reader |
| Inspect a schedule | `python3 -IB studies/suite/suite.py plan --profile lite` | Python, offline |
| Open a local coding client | [Quick start](#quick-start) | Mac, oMLX and chosen client |
| Run a timed experiment | [Operator procedure](studies/suite/README.md#collect-results-on-the-provisioned-mac) | Pinned lab, clients, models, sandbox and fixtures |
| Replay an earlier benchmark | [Cascade archive](#reproduce-the-cascade-study) | Python, offline |

## Compare local coding models

The paper uses **Lite**. The other schedules are optional. The original budgets below are per model, before setup, cleanup and grading. A named harness selects the relevant slots. In Lite it runs all three tasks with that client.

| Profile | Original tasks | Original slots | Named client | Timed budget | Docker for grading |
|---|---|---:|---:|---:|---|
| lite | Tool qualification, analysis, repair | 3 | 3 | 33 min | No |
| quick | Duration, repair | 6 | 2 | 105 min | Yes |
| standard | Duration, Astropy, Watchlist G, repair | 12 | 4 | 240 min | Yes |
| full | Duration rotations, Astropy, Watchlist E/F/G, repair | 24 | 8 | 510 min | Yes |
| native (diagnostic) | Watchlist G, repair | 6 | 2 | 150 min | No |

### Publication settings

| Setting | Value |
|---|---|
| Models | `glm` GLM-4.7-Flash, `cascade` Nemotron-Labs-Cascade-3-30B-A3B, `glimmer` Muse-Glimmer-1.5-30B, each 4-bit |
| Clients | Claude Code 2.1.358, Codex 0.180.0, OpenCode 2.6.6 |
| Runtime | oMLX 0.8.8 on loopback, no fallback, text only, one agent |
| Context and generation | 32,768 positions, 4,096 output tokens per response, requested temperature 1.0, top-p 0.95, top-k 64, medium reasoning where supported |
| Client details | Claude matched-no-header, Codex Responses API, OpenCode chat completions. Glimmer skipped its vision encoder |
| Deadlines | L1 180 s, L2 600 s, L3 1,200 s |
| Campaigns | Claude repeat 3 phase A, Codex and OpenCode repeat 4. Repeat identifies a campaign |

See the [configuration audit](studies/suite/CONFIG.md) for overrides and actual request sizes. Interactive sessions do not apply the benchmark protocol.

### Plan without inference

```sh
python3 -IB studies/suite/runner.py plan --profile lite --harness codex --model glimmer --repeat 5
python3 -IB studies/suite/suite.py commands --profile standard --harness opencode --first 5 --rounds 1
python3 -IB studies/suite/runner.py plan --profile quick --harness claude --model glm --mode untimed
python3 -IB studies/suite/lite.py status
```

The last command reads **local** campaigns. A fresh checkout will show planned extension slots. Use published.py for the frozen comparison.

### Operator commands

Use `python3 -IB studies/suite/runner.py ACTION` with consistent selectors. Start with `plan`. Live execution requires the private operator setup and Terminal confirmation.

| Action or selector | Options |
|---|---|
| Select checkpoint | `--model glm\|cascade\|glimmer` or `--model-file PATH`. [Pin a new compatible checkpoint](studies/suite/README.md#add-a-local-model-without-editing-source) with `pin`, `--revision`, `--max-context`, `--kv-bytes-per-token` and `--out` |
| Select tasks | `--profile lite\|quick\|standard\|full\|native`, `--harness original\|claude\|codex\|opencode`. Original uses Claude for Lite and the historical assignments elsewhere |
| Run controls | `--mode timed\|untimed`, `--context` (default 32768), `--repeat` (default 4, use a fresh ID for new research). Untimed retains host safety limits |
| Lifecycle | `preflight`, `run`, `status`, `grade`, `review`, `export --out FILE`, `compare` (matched Claude Lite only). [GPT rubric](studies/suite/METHOD.md) applies to the published reviews |
| Multi-model planner | `suite.py plan\|commands\|status\|replay\|freeze`. Use `--first`, `--rounds`, repeatable model selectors. Without a profile it plans four schedules. Freeze requires a new output folder and all four profiles |
| Original extension | `lite.py run\|status\|board`. Board requires `--out NEW_DIRECTORY`. [Freeze the completed comparison](studies/suite/README.md#original-extension-procedure-on-the-provisioned-mac) |

### Earlier controllers and capacity diagnostics

The [ABC guide](docs/abc.md) covers the original Claude comparison, direct recall ladder and selected follow-up. Preview with `./tools/bench.command plan --b-minutes 99`. The [study CLI](docs/studies.md) also supports custom budgets. Explore [memory estimates](docs/context.md) with the [offline calculator](docs/context-planner.html) or `./bin/macbench study context --tokens 32768 65536 1048576`. Estimated capacity does not guarantee agent completion.

## Quick start

From the repository root with Python 3.9 or newer, try an offline preview.

```sh
./bin/macbench claude glimmer . --offline
```

To use `macbench` from other folders, install it in a virtual environment and activate it in your shell. The build uses local files only.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps --no-build-isolation .
macbench --version
```

For a real session, install your chosen client, start oMLX with a local API key and model fallback disabled, and register the model you want. Change to a trusted project. The first command checks the model listing. The second opens the client and can start inference.

```sh
macbench claude glimmer . --check
macbench claude glimmer .
```

The pattern is **`macbench <client> <model> [project]`**. Omit the project to use the current directory.

| Example | What opens |
| --- | --- |
| `macbench claude glimmer .` | Claude Code with Glimmer 1.5 |
| `macbench codex cascade .` | Codex with Cascade |
| `macbench opencode glimmer "$HOME/my project"` | OpenCode with Glimmer in a named project |

See the [local session guide](docs/sessions.md) for exact model IDs, installation options, permissions and troubleshooting. MacBench does not download models. Client tools can edit files and run commands.

## Offline demo

Use the installed command from the repository root. These examples keep the demo journal separate from your other work.

```sh
export MACBENCH_HOME="$PWD/.local/demo"
macbench doctor --target reader
macbench run --offline --matrix examples/controls.json --request-id demo-001
macbench report --campaign latest
```

The two controls answer the same sorting question. One deliberately returns the wrong order. A healthy run produces this result.

| Control | Answer | Expected verdict |
| --- | --- | --- |
| good | 2, 1, 3 | accepted |
| broken | 1, 2, 3 | rejected |

Two attempts and one acceptance show that the grader distinguishes the controls. Repeating the same request ID retrieves the same campaign. Use a new ID for a fresh run. A live `HOLD` is expected in this checkout. The [CLI guide](docs/cli.md) explains what the status fields mean.

## Reproduce the Cascade study

On a 32 GB MacBook, Claude Code, Codex and OpenCode used the same local Cascade checkpoint. All nine on-time passes came from the small Python utility. The harder assignments exposed timeouts, client failures and gaps in grading.

| Assignment | Planned | Started | Passed on time |
| --- | ---: | ---: | ---: |
| Duration utility | 9 | 9 | 9 |
| Astropy repair | 3 | 3 | 0 |
| Film Atlas Watchlist | 9 | 8 | 0 |
| Playback repair | 3 | 3 | 0 |
| **Total** | **24** | **23** | **9** |

A later pilot stopped before the timed task and received no grade. It is reported separately.

```sh
python3 -IB studies/cascade/replay.py
```

The replay validates the aggregate inputs, reconstructs the totals, and compares Markdown and CSV output with the supplied reports. It cannot recover private submissions or recompute the timing medians from individual runs.

[Read the article](studies/cascade/article.md) · [Inspect all six groups](studies/cascade/report.md) · [Downloadable CSV](studies/cascade/report.csv) · [Replay code](studies/cascade/replay.py)

## Repository guide

| Path | Contents |
| --- | --- |
| [bin/macbench](bin/macbench) | Run the CLI directly from a checkout |
| [macbench/](macbench/) | Python CLI, planner, journal, grading, reports and operator components |
| [examples/](examples/) | Ready-to-run experiment matrix |
| [profiles/](profiles/) | [Study schedules](profiles/studies.json) and recorded control configurations |
| [fixtures/](fixtures/) | Playback task brief and grader used in the operator package |
| [studies/suite/](studies/suite/) | Current paper, reports, workload planner, measured data and figures |
| [studies/repair/](studies/repair/) | Pilot evidence and direct recall archive |
| [studies/lite/](studies/lite/) | Prospective study design, scoring and publication checklist |
| [studies/cascade/](studies/cascade/) | Article, aggregate inputs, standalone replay, reports and checksums |
| [tests/](tests/) | Portable unit, integration, failure and recovery tests |
| [tools/](tools/) | Dependency-free wheel builder and release verifier |
| [docs/](docs/) | [Architecture](docs/architecture.md), [method](docs/method.md), [commands](docs/cli.md) and [releases](docs/releasing.md) |

## Build and verify

```sh
python3 -B -m unittest discover -s tests -v
python3 -B tools/build_release.py --check
python3 -IB tools/build_suite.py
```

Omit `--check` to write the two wheels and study ZIP to `dist/`. The [release guide](docs/releasing.md) covers installation and reproducibility.

The operator source is included for inspection and simulation. Live benchmark campaigns require a separately provisioned Mac lab, private fixtures, verified client and device settings, and owner permission. No launch credentials, model weights, personal workspaces or raw trial logs are included.

See [Contributing](.github/CONTRIBUTING.md), [security and privacy](.github/SECURITY.md), the [changelog](docs/CHANGELOG.md) and [how to cite MacBench](CITATION.cff).

## Licences

Copyright © 2026 MaverickHQ. [MIT](LICENSE) covers the software. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) covers original research, measurements and charts. MacBench branding is reserved and Film Atlas remains private. See [scope and attribution](docs/RIGHTS.md).
