# What did the 1,014 checks check?

Film Atlas lets you explore connections between films. Pick a film, drag the timeline forward a few years and press Play. Where should it start?

At the year the film was released.

Now pause it at exactly the same point on the timeline and press Resume. Where should it start?

At the year you paused it.

Same film, same year on the screen, two different answers. That was the bug. The agent could change one timeline module. I could then exercise that distinction across both collections and the intervening years.

![Play returns to release and Resume continues from pause. Glimmer passed with Claude Code in 316.07 seconds, OpenCode in 351.09 and Codex in 454.18.](../figures/03-repair.png)

*Figure 3. Each accepted patch passed 1,014 checks. I tested one defect.*

There’s a useful asymmetry here. I can tell you quite a lot about what the three accepted patches did. What can I tell you about Cascade?

With Claude Code I got empty context summaries. With Codex the response exhausted its output allowance. With OpenCode two continuations still left me with a truncated response. In all three cases I was left without a usable fix. Counting those as three incorrect implementations would require me to know rather more than I do.

[Previous report](02-analysis.md) · [Configuration audit](../CONFIG.md) · [Paper](../PAPER.md)
