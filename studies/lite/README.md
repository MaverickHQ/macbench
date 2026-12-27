# Lite study protocol · version 1

[Run A, B and C from one Terminal session](../../docs/abc.md)

**Prospective study.** No new model results are included. The Cascade archive and exploratory Glimmer sessions used different prompts, clients or context limits. They remain historical observations.

[Standard run card and observations](context-notes.md) · [How to size context](../../docs/context.md)

## Research question

Which local model can use Claude Code to understand and repair a project on a memory-constrained Mac, and what additional work finishes when we remove individual deadlines?

| Slot | Default | Measurement and decision |
|---|---:|---|
| L1 · Qualification | 3 min | Read a fresh random token, edit and copy it, run a local Node check. Verify the receipt, protected checker, exact files and returned tool evidence. Failure blocks later work. |
| L2 · Film Atlas analysis | 10 min | Fresh disposable Atlas export. Inspect the response and score all five criteria below. Verify that the agent left project files unchanged. |
| L3 · Playback repair | 20 min | Fresh regressed fixture. Only the timeline module may change. Run protected regression suites and 935 gangster plus 79 MCU playback checks in the isolated grader. |

The analysis uses a single snapshot of the private baseline, without the earlier duplicate specification in its parent folder. The analysis brief replaces the implementation instructions in the disposable copy. The playback agent receives the same repair instructions in both modes. See [task definitions](../../macbench/study/__init__.py), [staging and handoff](../../macbench/study/bridge.py) and [playback brief](../../fixtures/repair.txt). The controller removes clock references and requests compact tool output. The actual task timer is enforced outside the client.

## Score the review

Inspect `answer.txt` in a text viewer. Give each item 0 for absent or incorrect, 1 for partial, or 2 for accurate and specific. Record in order. Score missing answers as missing. Keep grade and failure categories separate.

1. Architecture identifies the graph, timeline, shared state and rendering path with file references.
2. Scope separates Film Atlas from ChronoGraph and proposed features.
3. Evidence distinguishes existing verification records from work performed in this run, acknowledging gaps.
4. Open tasks identify supported issues and clearly label inferred work. An invented issue tracker is a failure here.
5. Usefulness gives an actionable, prioritised engineering summary.

An analysis score is out of ten. Keep qualification, review quality and repair correctness separate. No blended success percentage. Compare elapsed time for completed work alongside the full count of planned, blocked, failed and unresolved trials. Keep grader faults unresolved until reviewed.

## Timed rerun in 1.4.1

Keep the same task instructions, limits and grading. A new study schema separates the revised stop and recovery rules from historical attempts. `macbench study paper --mode timed` selects three campaigns, nine planned rows per repeat. Use [the operator checklist](../../docs/studies.md#timed-lite-comparison) before exporting. Keep the paired study separate until both modes have complete evidence.

Additional export fields include completed cache sample counts, input and cached token totals, misses, maximum uncached input, preflight cache credit, estimated memory peak, limit and shortfall in GiB, repeated character span and private partial byte count. The `repetition` outcome describes early termination by the detector. A zero preflight cache credit is independent of measured request cache use. Do not include raw partial content.

## Freeze a cohort

```sh
macbench study paper
macbench study paper --repeats 3
macbench study paper --repeats 3 --out .local/lite-paper
```

The first two commands list plans and status. One repeat covers three model revisions, two modes and three tasks, giving **18 planned rows**. Use the default 33-minute budget for the primary comparison. The three timed sessions have a combined limit of 99 agent minutes. Untimed elapsed time is unknown. Use the same 32K context and 4K output allowance throughout. Three repeats yield 54 rows and help quantify variability. Rotate model order and alternate the mode run first. New sessions have separate client homes and workspaces. The oMLX disk cache may retain prompts across sessions. Preserve that limitation and record cache settings, host workload and operator interventions in the methods.

Use [the operator guide](../../docs/studies.md) to run each plan and review evidence. The last command creates a fresh local directory only for a complete cohort with verified cleanup, matching protocol and matching per-slot prompts and fixtures. Review the CSV and manifest before publishing. Keep a single repeat descriptive. With three repeats report raw outcomes, medians and ranges, including failures. A long untimed success demonstrates extra time needed under these conditions. Separate runs can follow different trajectories, so it does not prove that time alone caused any change.

## Data dictionary

- Identity fields include schema, software version, model alias and revision, plan and protocol digests, per-task prompt and fixture digests, repeat, client, profile, mode and slot. The fixed runtime is oMLX 0.8.8 with Claude Code 2.1.358. The lab pins all binaries and the operator records the profile. Never include original machine identifiers.
- Limits and elapsed times use seconds. A blank limit means untimed. Reference seconds preserve the default timed threshold. `within_reference` is a timing comparison only. Load time is session-level and repeated on each row. Avoid summing it. The first response measures the first observed SSE data frame, which may precede generated text. File changes are sampled.
- Counts include requests, tools, returned tool characters, repeated identical read arguments, tool errors, peak reported input, separately observed rejected input and generated tokens. Some transports lack fields. Blank means unknown. A client request can be rejected before usage counters arrive.
- Sampled memory, resident model and swap-growth fields are bytes. Four-second sampling can miss short spikes. Swap growth uses the session start. Client startup and tool time count toward each attempt. Host preflight, new-model load, grading and operator pauses outside a trial are separate.
- Outcomes include accepted, rejected, scored, timeout, context limit, memory guard, infrastructure, cancellation, safety stop, qualification failure and blocked. The grader records check and error counts. Human scores are separate numeric columns. The export excludes raw logs, prompts, project text, answers and paths. Its digests provide reproducibility checks, not independent signatures.

[Context limits and follow-up testing](../../docs/context.md) · [Release verification](../../docs/releasing.md)
