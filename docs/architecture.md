# Architecture

A **campaign** is a frozen plan plus its execution record. A **slot** is one planned task and repetition. An **attempt** is the timed work inside a slot. Qualification can end a slot before an attempt begins.

```mermaid
flowchart LR
    CLI["CLI or agent"] --> Plan["Profile and plan"]
    Plan --> Journal[("SQLite journal")]
    Journal --> Replay["Recorded answer"]
    Replay --> Grade["Independent grader"]
    Grade --> Journal
    Journal --> Report["Verified reports"]
    Journal --> Events["Status and watch"]
    Study["Study aggregates"] --> Tables["Standalone replay"]
```

## Interactive launch

The [checkout command](../bin/macbench) and installed console script call the [dispatcher](../macbench/interactive/__init__.py). A client name selects a project session. Other commands go to the existing benchmark CLI.

The [oMLX adapter](../macbench/interactive/omlx.py) checks the selected ID on loopback and prepares the client environment. The client takes over the terminal with `execve`. There is no campaign, timer, relay, grader or automatic unload. An offline preview exits before client lookup or server access. This path does not issue live benchmark approval.

## Trace a control run

1. [cli.py](../macbench/cli.py) parses the command and selects the campaign home. [planner.py](../macbench/planner.py) reads the matrix, checks profiles, resolves repetitions and hashes the plan.
2. [journal.py](../macbench/journal.py) associates the request ID with the plan. An identical request retrieves its campaign. Reusing the ID for different inputs raises a conflict.
3. [adapters.py](../macbench/adapters.py) provides a recorded response. [sample.py](../macbench/sample.py) computes the expected order independently. [verdict.py](../macbench/verdict.py) checks the deadline, submission binding and intervention evidence.
4. [commands.py](../macbench/commands.py) checks the stored trial before reporting. [proof.py](../macbench/proof.py) renders the same rows in Markdown and CSV. [signals.py](../macbench/signals.py) exposes ordered events for watchers.
5. [analysis.py](../macbench/analysis.py) pairs comparable slots. For the operator, [measure.py](../macbench/measure.py) records resource and token observations and checks a nominated baseline.

## Distribution boundaries

| Distribution | Purpose |
| --- | --- |
| Reader | Interactive oMLX sessions, offline experiments, profile inspection, comparison and reporting |
| Operator | Reader plus Mac-specific device supervision, consent checks, relay, isolation and cleanup |
| Study ZIP | Standard-library replay of aggregate tables with no dependency on either wheel |

The [package builder](../tools/package.py) lists the source files in each wheel. Both install the same module and console command. Keep them in separate Python environments. The flat package layout also supports running directly from a checkout.

## Live boundaries

The operator includes [pilot orchestration](../macbench/pilot.py), [host coordination](../macbench/host.py) and [the local relay](../macbench/transport.py). The owner service, private benchmark launchers, dashboard state, protected application and live evidence stay in the lab. A source checkout does not supply those dependencies. The tests substitute fixtures at those boundaries.

The [study replay](../studies/cascade/replay.py) reads only the published aggregate inputs. It never consults the campaign journal. See [measurement rules](method.md) before interpreting a result.

[Back to overview](../README.md)

## Versioned model studies

The [study CLI](studies.md) is separate from the historical replay journal. A deterministic plan selects profile, context, mode, checkpoint and repetition. The reader can preview that plan and the paper matrix without loading an operator. The operator locks each campaign and the shared lab, checks pinned sources and controls, then asks for a local start. It uses the independent endpoint lease and a host watchdog while each task runs in a fresh sandbox. The restricted grading step consumes sealed submissions after cleanup.

A slot moves from planned to running and then to a terminal outcome, pending independent grading or pending human review. Unfinished grading can resume without another generation. The operator preserves ambiguous starts and uncertain cleanup for diagnosis. The [paper export](../studies/lite/README.md) checks cohort completeness before combining records.
