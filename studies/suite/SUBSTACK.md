# MacBench: Evaluating Local AI Coding Agents on Consumer Apple Silicon

*I ran three models through three coding clients on a 32 GB Mac. The client that delivered the fastest fix left me waiting for a project review.*

## The ten-minute review that never arrived

I almost chose a coding setup on the strength of one bug fix.

On my 32 GB Mac, Glimmer running through Claude Code repaired a playback bug in just over five minutes. The fix passed every check. Then I looked at the project review I had asked for in a separate session. After ten minutes, there was no final answer.

Was project analysis beyond this model? I had one useful clue. An earlier trial with a different setup had produced a strong review. I needed a way to compare the tools I might actually use at my desk.

I kept the tasks and deadlines fixed. I ran GLM, Cascade and Glimmer through two more clients, Codex and OpenCode. The clients decide how to present tools and manage a conversation. A model working through one client can have a very different experience with another.

![Nine configurations. Glimmer passed repair with every client. Only Codex and OpenCode returned gradeable reviews.](figures/01-outcomes.png)

*Figure 1. Each cell represents one scheduled task. GLM missed the OpenCode qualification deadline, so its next two tasks never started.*

The project was Film Atlas, a browser app for exploring connections between films. First I gave each setup three minutes to edit files and run a Node check. Next came a ten-minute, read-only project review. Finally, the agent had twenty minutes to fix one bug. A failed qualification stopped the remaining work. A review failure still allowed an independent repair.

With Glimmer, Codex returned an analysis in six minutes and 44 seconds. OpenCode finished with 0.66 seconds to spare. My first impression of Glimmer came from a session that ran out of time. Now I had two answers to inspect.

## The fastest answer gave me the wrong number

If I had picked a project reviewer by speed, I would have picked GLM with Codex. It delivered a structured answer in two minutes and 15 seconds. It even supplied file references.

One detail changed my reading of the entire answer. GLM said the second collection had 7,287 recorded claims. The verification record said 328. It also dismissed screenshots that the acceptance checklist explicitly required. A developer following that advice could sign off on unfinished work.

![GLM with Codex scored 4 in 134.81 seconds. Glimmer scored 10 with Codex in 404.37 seconds and 9 with OpenCode in 599.34 seconds.](figures/02-analysis.png)

*Figure 2. Only three of eight attempted reviews yielded a final submission. The other five received no score.*

I used one GPT session to check each submitted answer against the same project files. It awarded up to two points each for architecture, scope, evidence, outstanding work and practical usefulness. It could see the model and client names.

Glimmer with Codex earned full credit. Its strongest contribution was separating tests someone had already run from browser checks that still needed doing. The OpenCode answer also gave a usable plan, although it understated the number of filming-location records.

I would be cautious about that one-point difference. A second reviewer could reasonably weigh the error differently. The more consequential distinction was between a review I could act on and one that would send me back through the repository to check its basic claims.

Could the same configurations also change code safely? For that question I had an executable test.

## Play and Resume should do different things

Choose a film, drag the timeline forward several years and press Play. Playback should start at the film’s release. Pause midway and press Resume, and it should continue from the paused year. One missing condition made those actions behave alike.

The agent could edit only the timeline module. After it handed back its patch, the grader checked both film collections, including the years between release and the end of the timeline.

![Accepted Glimmer repair times in seconds. Claude Code 316.07, OpenCode 351.09 and Codex 454.18.](figures/03-repair.png)

*Figure 3. Three accepted patches, all from Glimmer. The 1,014 checks per patch exercise one defect.*

Claude Code finished the repair fastest. Codex took about two minutes and 18 seconds longer. That matters if I am waiting for a patch. If I need a project review too, the Codex result looks more attractive.

There is an important asymmetry here. We can inspect a passing patch against executable checks. When a session ends without handing back a patch, we learn what the developer received, but very little about the code the model might eventually have produced.

Cascade illustrates the problem. Claude Code reported empty context summaries. Codex reached its output allowance. OpenCode tried two continuations before reporting that the repair response was still truncated. Calling all of these coding mistakes would overstate what we observed.

## What I would run tomorrow

For this project, I would start with Glimmer and Codex when I need both an explanation and a fix. If I already understand the bug and want a short repair session, I would try Glimmer with Claude Code. OpenCode completed both jobs too.

One reason to record the setup is easy to miss. Glimmer’s Codex review made nine requests. The largest carried 21,995 input tokens. My earlier 16K configuration would have needed to handle that request differently. I used a 32,768-token context and a 4,096-token output ceiling per response. The largest output during that review was just 1,464 tokens. A context limit and an output limit answer different questions.

The tests used local 4-bit checkpoints and oMLX 0.8.8 on an Apple M6. The lab requested medium reasoning and used a text-only configuration. I did not compare those choices with untouched defaults. I cannot say which setting caused the results.

## How far would I trust this?

This was one machine, one repository and one attempt at each scheduled task. Of 27 slots, 25 started. I chose the Claude baseline after seeing earlier results and ran the other clients later in a fixed order. The 10/10 is a single GPT assessment. The original Film Atlas project is private, so readers can verify the published arithmetic but cannot independently repeat the entire evaluation from the results alone.

The next comparison I would trust more would start with a new, openly licensed project, rotate client order, repeat each configuration and have a second reviewer score anonymised answers. I would change one setting at a time before recommending a context size or output allowance to anyone else.

The question I now ask before adopting a local model is simple. With the client I intend to use, can it hand back work I can check before I run out of time?

## Results at a glance

![25 of 27 tasks started. Eight setups qualified. Three reviews were graded and three repairs passed. Glimmer with Codex was my choice for both tasks.](figures/04-summary.png)

*Figure 4. The two blocked tasks were excluded from the review and repair denominators. This was an exploratory empirical study.*

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.

[Code and benchmark data](https://github.com/MaverickHQ/macbench) · [Technical paper and methods](https://github.com/MaverickHQ/macbench/blob/v1.4.1.post1/studies/suite/PAPER.md)
