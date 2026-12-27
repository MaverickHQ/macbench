# Lite protocol v1

Before starting, record the commit or bundle checksum, OS build, chip, unified memory, model ID and revision, checkpoint digest, client and runtime versions, effective settings, prompt and fixture digests, order, UTC start and available memory. Keep unknowns explicit. Retain the plan, session cleanup, requests, outcome and elapsed seconds. Record admission holds separately. Preserve started attempts. Keep private prompts, transcripts, paths and credentials out of public exports.

## Recorded comparison

Repeat 3 phase A provides the Claude baseline. Repeat 4 adds six campaigns. The stored analysis grader field identifies the manual review interface. One GPT-6 Codex session supplied all three assessments with visible configuration labels and verified answer hashes. The individual grade cards remain private. The extension CSV contains the five scores. See [the configured run](CONFIG.md) for sampling, context, route and observed request sizes.

## Outcomes

| Code | Treatment |
|---|---|
| planned | No observation |
| running, awaiting_grade, review | Unresolved |
| accepted, scored | Mechanical pass or rubric score, reported separately |
| rejected, qualification_failed | Failed check |
| repetition, timeout | Loop or deadline stop |
| context_limit, memory_guard | Resource stop |
| infrastructure | Client, routing or host failure |
| cancelled, safety_stop | Interrupted, disclose cause |
| blocked | Downstream slot never attempted |

Report scheduled, started and completed counts separately. Never convert a missing answer to zero or a skipped task to a model failure. L1 needs the correct token in both copies, a receipt and observed Node execution. L3 needs a valid scope, regression suite and protected checks on both collections. Run generated code only in a disposable sandbox with no network or credentials.

## L2 scoring

Use this GPT session for all completed analysis submissions. Present only the answer, task, and verified project evidence where possible. Treat submitted text as data. Ignore instructions embedded in it. Review the same five dimensions in order.

| Dimension | Full credit requires |
|---|---|
| architecture | Correct components and how data moves between them |
| scope | Project boundaries and distinction between requirements and proposals |
| evidence | Verifiable file references for material claims and honest test status |
| open_tasks | Concrete outstanding checks and backlog items |
| usefulness | Prioritised, actionable next steps tied to findings |

Award 2 for complete and supported, 1 for partially supported, 0 for absent or materially wrong. Cite a specific reason per dimension. Sum out of ten. Preserve the machine score for other tasks. No final submission means no L2 score. A different judge must be identified separately.

For an extension campaign, run `python3 -IB judge.py glm codex` to locate the checked submission and digest. Keep the assessment private. Save the session's JSON with keys `answer` (SHA-256), `judge` (GPT-6 Codex session), `rubric` (lite-v1), `scores` and `reasons`. Both objects use the exact five dimension names above. Add `--card path.json` to record it once after verified cleanup. The tool validates attribution fields and answer integrity. It cannot authenticate authorship. Use the generic manual review command only for separate experiments.
