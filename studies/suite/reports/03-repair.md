# Two histories of the same year

Suppose a film was released in 1980. I select it, drag the timeline forward to 1990 and press Play. Playback should start in 1980.

I let it play through to 1990 and pause it. When I press Resume it should continue from 1990.

These are illustrative dates. In both cases the application has the same film selected and displays the same year. The correct behaviour depends on how it arrived there. A change that always reset playback to release would make the first demonstration work perfectly and break the second.

For this piece of work I could put the distinction into a test and keep the test outside the agent’s control. There were 935 checks in one collection and 79 in the other. All 1,014 exercise one defect.

![Glimmer passed the protected repair checks with Claude Code in 316.07 seconds, OpenCode in 351.09 and Codex in 454.18.](../figures/03-repair.png)

*Figure 3. The bars show time to an accepted change. Five other sessions started and left me without an accepted patch.*

This is where I’d expected the exercise to end. I’d seen Glimmer produce a good review with Claude Code in an earlier run. It had now given me the quickest working fix. I was already favourably disposed towards the combination.

In the comparison I’d selected as the baseline, however, its review had timed out. I then established that Glimmer could recover all four requested fields in six successive direct requests at a 32K context. I put it back into Claude Code at that size. It repaired the application again. The review timed out again.

In the recall exercise I’d placed the material in the request. In the project review the agent had to decide where the material was, retrieve it, preserve the relationship between a requirement and a test result, and leave itself time to write the answer.

If you’re specifying an architecture, the difference between being able to hold the evidence and being able to assemble it is worth testing explicitly.

[Previous report](02-analysis.md) · [Configuration audit](../CONFIG.md) · [Paper](../PAPER.md)
