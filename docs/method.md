# How to interpret a benchmark

For the new MacBook Lite trials, see [how context consumes memory](context.md) and [how to record evidence across runs](../studies/lite/context-notes.md). The archived Cascade study retains its original methodology.

## Count attempts before scoring them

| Observation | Question |
| --- | --- |
| Planned | Was the slot included in the comparison? |
| Started | Did the client reach the timed task? |
| Graded | Did an independent evaluator return a valid result for that submission? |
| Accepted on time | Was the handoff before the deadline and the grade a pass? |
| Skipped | Did the included slot end without a timed start? |
| Excluded | Was the record outside the planned denominator? |

For the [Cascade study](../studies/cascade/report.md), 27 archived records yielded 24 included slots. One slot was skipped. Nine of the 23 starts were accepted on time. All nine came from the duration utility. An interrupted qualification in a later pilot contributed no timed start or grade to that table.

## Why the deadline matters

A 20-minute repair must be handed off strictly before 1,200 seconds. Grading can finish later. A patch recovered after a timeout may still be useful. Report that separately. A passing independent check on a known repair says nothing about a generated patch unless the grader can bind the result to that exact submission.

A claim that the run was unassisted also needs continuous observation and a verified absence of interventions. Missing measurements remain unknown. A model being unloaded at the start does not establish a cold prompt cache. The separate pilot restored 431 of 480 prompt tokens.

## Did the change help?

1. Choose the baseline, record its digest and specify the factor before running the comparison.
2. Keep the task, grader, deadline, runtime, conversion, reasoning, tool policy and cache conditions fixed unless one is the declared factor. For a harness comparison keep the same model revision.
3. Compare operating outcomes such as starts and successful cleanup separately from coding outcomes such as accepted submissions.
4. Report missing or changed evidence. Withhold unsupported deltas and avoid rankings from small or unmatched samples.

In the last two Watchlist rounds, starts recovered from two to three and on-time passes stayed at zero. Several settings changed at once. The evidence supports improved coverage and leaves the contribution of each fix unresolved.

## What can be replayed?

The [control matrix](../examples/controls.json) exercises the runner and grader with two synthetic responses. The [study replay](../studies/cascade/replay.py) validates the published summaries. The original application, raw trials and host receipts remain private. Neither exercise runs a model.

[Back to overview](../README.md)
