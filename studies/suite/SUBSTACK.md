# Would I give a local coding agent the next ticket?

*Three models, three coding clients and one application on a 32 GB Mac. The most useful measure turned out to be what I still had to do when the agent stopped.*

I spent just under 93 minutes of recorded agent time asking for project reviews and repairs. Fifty-five of those minutes ended without a review I could read or a change that passed the tests.

There’s a qualification to that figure. I counted a review that got four marks out of ten as delivered. It was on time, it was comprehensible and, had I followed one of its recommendations, I could have signed off work that was still outstanding.

I started MacBench because I wanted to know which language model I could use locally for my own development work. If I were making the decision for an engineering team I’d start with Glimmer running through Codex, give it a bounded piece of work and retain an engineer at the point of acceptance. For a well-specified repair I’d also try Glimmer with Claude Code.

The reason for the two answers lies in who has to establish that the work is complete.

## What I was buying with ten minutes

Film Atlas is an application I built to explore the connections between films. It has two collections, a timeline, a backlog and an accumulation of evidence about what works. Some of that evidence is executable. Some of it records what somebody checked in a browser at a particular point in the development of the application.

I wanted to give an agent the repository and ask it the question I’d ask an engineer taking over the project. What can we demonstrate, what are we taking on trust and what would you check next?

For the purposes of the exercise I gave it ten minutes, read access to the files and no permission to run the application. That last constraint matters. A previous test result is evidence that somebody ran a test. An engineer reading that result today still has to decide whether it applies to the version in front of them.

I also gave the agent a separate twenty-minute task. Fix a known defect in the timeline. I supplied the defect description and restricted the change to one module. The agent doing the repair had no access to the answer from the review. An excellent review could contribute nothing to the repair, and a missing review couldn’t prevent it.

Before either session I required the configuration to read a token, write it to two files and execute a Node check. This is the sort of thing I’d normally do once to establish that the installation worked. Cascade was the quickest to complete it in every client.

I’d have made a very poor selection on the strength of that check.

![Glimmer returned three working repairs. Codex and OpenCode also delivered its two reviews. Cascade passed the initial tool check with every client.](figures/01-outcomes.png)

*Figure 1. Read across each row. GLM timed out at the first step with OpenCode. Those two later tasks never started. Eight configurations went on to do each job.*

The three models were GLM, Cascade and Glimmer. Claude Code, Codex and OpenCode supplied the software that gave each model access to the files and the shell. All the model inference for the tasks ran locally on the same 32 GB Mac. When I refer to Codex with Glimmer, it was Glimmer deciding what to read and proposing the changes.

Of the eight configurations that qualified, three supplied a review and three supplied a working repair. Only two appear in both groups.

## The acceptance criterion that disappeared

The quickest review, in a little over two minutes, came from GLM running through Codex. It was structured, referenced files and attributed 7,287 claims to the second collection. The verification record for that collection documents 328.

The error that would have worried me if I’d been responsible for the release was elsewhere in the answer. The review discounted the need to produce screenshots. The acceptance checklist required them.

Consider what happens if that review becomes the basis of the next sprint. The team can take an item out of the backlog without anybody doing the work, changing the requirement or supplying the missing evidence. The application hasn’t changed. The organisation’s account of its readiness has.

In [The Adversarial Quality Loop](https://harveygill.substack.com/p/the-adversarial-quality-loop) I explored what happens when you give a second agent an external standard against which to challenge a decision. I had a rather prosaic version of the same problem here. Somebody had to go back to the file.

I used one GPT-6 Codex session to check the three submissions against the project evidence. The judge knew which configuration produced each answer. It awarded up to two marks apiece for architecture, scope, evidence, outstanding work and practical usefulness. GLM received four. Glimmer, through Codex, received ten. Through OpenCode it received nine.

The one mark concerned an understated count of filming locations. I wouldn’t select an engineering platform on the strength of that difference. I would want to know why the same local model took six minutes and forty-four seconds to produce one review and came within a second of missing the ten-minute deadline on the other.

## How the smaller exchange required more processing

When I ask an agent to review a project I see one instruction and eventually a response. At the inference server the instruction becomes a series of requests. The model asks to read a file. The client executes the read. On a subsequent call the model gets the result together with material it may already have seen. The server can reuse some of the work it did on the preceding input.

![Glimmer with Codex processed 19,963 uncached input tokens. With OpenCode it processed 27,564. GLM with Codex processed 14,507.](figures/02-analysis.png)

*Figure 2. The spokes describe workload. Compare the same spoke between clients. The bars show the proportion of input tokens the server reported as cached.*

With Codex, Glimmer received 126,099 input tokens across nine calls. With OpenCode it received 90,706 across eight. If I’d stopped with those two counters I’d have concluded that the second exchange gave the model considerably less material to process.

Subtract the input reported as cached and the order reverses. Codex left 19,963 uncached tokens. OpenCode left 27,564. The smaller exchange contained 38% more uncached input. OpenCode also made 23 tool calls against eight and generated more output. I can describe these differences. I can’t allocate the additional three minutes and fifteen seconds between them.

For a team building the platform there’s a fairly inexpensive decision here. Save the request counters and the tool activity with the answer. Six months later you can reconstruct how the work was done. A transcript containing only my original instruction and the final review would have lost the distinction entirely.

## Two histories of the same year

Suppose a film was released in 1980. I select it, drag the timeline forward to 1990 and press Play. Playback should start in 1980.

I let it play through to 1990 and pause it. When I press Resume it should continue from 1990.

These are illustrative dates. In both cases the application has the same film selected and displays the same year. The correct behaviour depends on how it arrived there. A change that always reset playback to release would make the first demonstration work perfectly and break the second.

For this piece of work I could put the distinction into a test and keep the test outside the agent’s control. There were 935 checks in one collection and 79 in the other. All 1,014 exercise one defect.

![Glimmer passed the protected repair checks with Claude Code in 316.07 seconds, OpenCode in 351.09 and Codex in 454.18.](figures/03-repair.png)

*Figure 3. The bars show time to an accepted change. Five other sessions started and left me without an accepted patch.*

This is where I’d expected the exercise to end. I’d seen Glimmer produce a good review with Claude Code in an earlier run. It had now given me the quickest working fix. I was already favourably disposed towards the combination.

In the comparison I’d selected as the baseline, however, its review had timed out. I then established that Glimmer could recover all four requested fields in six successive direct requests at a 32K context. I put it back into Claude Code at that size. It repaired the application again. The review timed out again.

In the recall exercise I’d placed the material in the request. In the project review the agent had to decide where the material was, retrieve it, preserve the relationship between a requirement and a test result, and leave itself time to write the answer.

If you’re specifying an architecture, the difference between being able to hold the evidence and being able to assemble it is worth testing explicitly.

## The fifty-five minutes

I went back through the ten review and repair sessions that ended without a submission or a passing change. In two of the Cascade sessions Claude Code reported empty summaries when it tried to condense the exchange. Codex ran out of room in a response on three occasions across GLM and Cascade. OpenCode tried twice to continue a Cascade repair and still had a truncated response. Two GLM sessions repeated work. There was one context limit and one review timeout.

It makes quite a difference to the next piece of engineering whether the model has written an incorrect change, the client has failed to retain the conversation or a response has been cut off before the change could be applied. From the perspective of the person waiting for the fix the outcome is identical.

Those ten sessions account for 55.2 minutes. That’s elapsed time on the tasks across all the combinations I chose to try. I haven’t measured how much of it a developer would spend waiting, how much other work they could do, or how long they would take to recover the task. Turning that number into a salary saving would require another experiment.

![Two Glimmer configurations delivered both outputs. Codex returned the highest-rated review. Claude Code delivered the fastest accepted repair.](figures/04-summary.png)

*Figure 4. Twenty-seven tasks were scheduled. Nine were installation checks. Two later tasks were blocked. The remaining sixteen starts account for the time above.*

## What I would put into a pilot

I’d take a small set of recently closed issues from the team’s own repository. For each one I’d keep the original requirement and the test that established it was fixed. I’d include a second set of assignments where the engineer has to establish whether the evidence is sufficient to close the issue at all.

I’d run the same work through the existing development process and the proposed local configuration. I’d record the minutes an engineer spends reviewing, correcting and taking work back, as well as the time the agent runs. Where the answer claims a requirement has been satisfied, I’d ask the reviewer to identify the evidence that would allow them to remove it from the backlog.

There are limits to how far I can take my own result. I selected the Claude Code baseline after seeing earlier attempts. Codex and OpenCode followed in a fixed order. Each task that started in the comparison ran once. One application, one defect and one judge leave a good deal of room for the result to change. Film Atlas is private. The public records let you check my calculations, though you’d need the original project to repeat the work exactly.

I’d still give the agent the next ticket. I’d give it the playback defect. I can write down in advance what has to happen when I press Play and what has to happen when I press Resume.

I’d also ask it to review the outstanding work. I’d keep the person who owns the release responsible for deciding whether the screenshots can come off the list.

## Research and code

Try the [interactive dashboard](https://maverickhq.github.io/macbench/) with an eight-minute review limit. Then reduce the repair allowance to six minutes. Which configurations still deliver both?

The [full paper](https://maverickhq.github.io/macbench/paper.html) includes the failure analysis, memory observations and separate context tests. The [MacBench lab](https://github.com/MaverickHQ/macbench) contains the [dataset](https://github.com/MaverickHQ/macbench/tree/v1.4.2/studies/suite), the grading method and an offline example. The [Research Edition](https://github.com/MaverickHQ/macbench/releases/tag/v1.4.2) includes the offline site and six reusable figures.

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
