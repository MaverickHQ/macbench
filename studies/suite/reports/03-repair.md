# Play and Resume should do different things

Choose a film, drag the timeline forward several years and press Play. Playback should start at the film’s release. Pause midway and press Resume, and it should continue from the paused year. One missing condition made those actions behave alike.

The agent could edit only the timeline module. After it handed back its patch, the grader checked both film collections, including the years between release and the end of the timeline.

![Accepted Glimmer repair times in seconds. Claude Code 316.07, OpenCode 351.09 and Codex 454.18.](../figures/03-repair.png)

*Figure 3. Three accepted patches, all from Glimmer. The 1,014 checks per patch exercise one defect.*

Claude Code finished the repair fastest. Codex took about two minutes and 18 seconds longer. That matters if I am waiting for a patch. If I need a project review too, the Codex result looks more attractive.

There is an important asymmetry here. We can inspect a passing patch against executable checks. When a session ends without handing back a patch, we learn what the developer received, but very little about the code the model might eventually have produced.

Cascade illustrates the problem. Claude Code reported empty context summaries. Codex reached its output allowance. OpenCode tried two continuations before reporting that the repair response was still truncated. Calling all of these coding mistakes would overstate what we observed.

[Previous report](02-analysis.md) · [Configuration audit](../CONFIG.md) · [Paper](../PAPER.md)
