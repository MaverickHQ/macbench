# What I was buying with ten minutes

Film Atlas is an application I built to explore the connections between films. It has two collections, a timeline, a backlog and an accumulation of evidence about what works. Some of that evidence is executable. Some of it records what somebody checked in a browser at a particular point in the development of the application.

I wanted to give an agent the repository and ask it the question I’d ask an engineer taking over the project. What can we demonstrate, what are we taking on trust and what would you check next?

For the purposes of the exercise I gave it ten minutes, read access to the files and no permission to run the application. That last constraint matters. A previous test result is evidence that somebody ran a test. An engineer reading that result today still has to decide whether it applies to the version in front of them.

I also gave the agent a separate twenty-minute task. Fix a known defect in the timeline. I supplied the defect description and restricted the change to one module. The agent doing the repair had no access to the answer from the review. An excellent review could contribute nothing to the repair, and a missing review couldn’t prevent it.

Before either session I required the configuration to read a token, write it to two files and execute a Node check. This is the sort of thing I’d normally do once to establish that the installation worked. Cascade was the quickest to complete it in every client.

I’d have made a very poor selection on the strength of that check.

![Glimmer returned three working repairs. Codex and OpenCode also delivered its two reviews. Cascade passed the initial tool check with every client.](../figures/01-outcomes.png)

*Figure 1. Read across each row. GLM timed out at the first step with OpenCode. Those two later tasks never started. Eight configurations went on to do each job.*

The three models were GLM, Cascade and Glimmer. Claude Code, Codex and OpenCode supplied the software that gave each model access to the files and the shell. All the model inference for the tasks ran locally on the same 32 GB Mac. When I refer to Codex with Glimmer, it was Glimmer deciding what to read and proposing the changes.

Of the eight configurations that qualified, three supplied a review and three supplied a working repair. Only two appear in both groups.

[Next report](02-analysis.md) · [Task records](../results.csv) · [Paper](../PAPER.md)
