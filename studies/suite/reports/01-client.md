# The result I’d already decided I liked

I’d seen Glimmer do a good job with Claude Code in an earlier run. I was predisposed to like the combination. Then, in the run I’ve used as the baseline, it fixed a bug in Film Atlas in 316 seconds. All 1,014 checks passed.

I’d also asked it, in a separate session, to read the project and tell me what had been built, what the evidence supported and what was still outstanding.

Ten minutes later I had nothing to read.

Now I had a problem. I’d seen it do the review before. Which result was I going to write up?

I kept the timeout in the baseline. Then I took the same three tasks and ran GLM, Cascade and Glimmer through Codex and OpenCode as well. Claude Code, Codex and OpenCode are the clients here. The inference was local. When I say Codex I’m talking about the software selecting tools, carrying the conversation forward and passing material back to the model.

![Nine model and client pairs. Glimmer passed repair with every client. Codex and OpenCode returned its two gradeable reviews.](../figures/01-outcomes.png)

*Figure 1. Three minutes to edit files and run a Node check, ten to review the project, twenty to repair it. GLM timed out on the first task with OpenCode. Its other two tasks never started.*

The bit that interested me was the bottom three rows. I’d held the model constant. I now had two reviews to read and three working fixes.

[Next report](02-analysis.md) · [Task records](../results.csv) · [Paper](../PAPER.md)
