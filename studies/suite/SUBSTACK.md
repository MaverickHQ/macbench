# What was I actually benchmarking?

*Three local models, three coding agents and a bug in Film Atlas.*

TL;DR — I went into this thinking I would end up with a model I could run on my Mac. I’ve ended up with a rather more specific answer. For the work I tested I’d use Glimmer with Codex. Had I confined the exercise to fixing the bug I’d have chosen Glimmer with Claude Code. Same model. Same Mac. So what exactly did I measure?

Reading back through [The World Model We Actually Built](https://harveygill.substack.com/p/the-world-model-we-actually-built), I found myself asking a familiar question. If I change the agent inside a system, how much of what I’ve observed belongs to the agent? With MacBench I’ve managed to give myself the same problem the other way round. I wanted to change the model and take the rest of the system for granted.

The bit I took for granted was the software I use to talk to it.

## The result I’d already decided I liked

I’d seen Glimmer do a good job with Claude Code in an earlier run. I was predisposed to like the combination. Then, in the run I’ve used as the baseline, it fixed a bug in Film Atlas in 316 seconds. All 1,014 checks passed.

I’d also asked it, in a separate session, to read the project and tell me what had been built, what the evidence supported and what was still outstanding.

Ten minutes later I had nothing to read.

Now I had a problem. I’d seen it do the review before. Which result was I going to write up?

I kept the timeout in the baseline. Then I took the same three tasks and ran GLM, Cascade and Glimmer through Codex and OpenCode as well. Claude Code, Codex and OpenCode are the clients here. The inference was local. When I say Codex I’m talking about the software selecting tools, carrying the conversation forward and passing material back to the model.

![Nine model and client pairs. Glimmer passed repair with every client. Codex and OpenCode returned its two gradeable reviews.](figures/01-outcomes.png)

*Figure 1. Three minutes to edit files and run a Node check, ten to review the project, twenty to repair it. GLM timed out on the first task with OpenCode. Its other two tasks never started.*

The bit that interested me was the bottom three rows. I’d held the model constant. I now had two reviews to read and three working fixes.

## 7,287

That’s the number of claims GLM told me had been recorded for the second collection in Film Atlas. It took Codex and GLM just under two and a quarter minutes to produce the review. Structured output, file references, a very precise number.

I went back to the verification record.

328.

The same review dismissed the need for screenshots. The acceptance checklist still required them. If I’d used that review to decide whether the work was finished I’d have signed off a piece of work I still had to do.

![GLM with Codex scored 4 in 134.81 seconds. Glimmer scored 10 with Codex in 404.37 seconds and 9 with OpenCode in 599.34 seconds.](figures/02-analysis.png)

*Figure 2. Three submissions in eight starts. The five sessions that didn’t deliver a review have no grade.*

I used a single GPT session to grade the three submissions against the project evidence. Two marks each for architecture, scope, evidence, outstanding work and practical usefulness. The judge could see which combination produced each answer.

Glimmer with Codex separated the checks that had actually run from the work that still needed doing in a browser. That distinction is worth something to me. Glimmer with OpenCode understated the filming-location count but gave me a plan I could use.

Would I defend the difference between a nine and a ten on the strength of one unblinded judge? No. I would defend going back to the file and checking the 328.

## What did the 1,014 checks check?

Film Atlas lets you explore connections between films. Pick a film, drag the timeline forward a few years and press Play. Where should it start?

At the year the film was released.

Now pause it at exactly the same point on the timeline and press Resume. Where should it start?

At the year you paused it.

Same film, same year on the screen, two different answers. That was the bug. The agent could change one timeline module. I could then exercise that distinction across both collections and the intervening years.

![Play returns to release and Resume continues from pause. Glimmer passed with Claude Code in 316.07 seconds, OpenCode in 351.09 and Codex in 454.18.](figures/03-repair.png)

*Figure 3. Each accepted patch passed 1,014 checks. I tested one defect.*

There’s a useful asymmetry here. I can tell you quite a lot about what the three accepted patches did. What can I tell you about Cascade?

With Claude Code I got empty context summaries. With Codex the response exhausted its output allowance. With OpenCode two continuations still left me with a truncated response. In all three cases I was left without a usable fix. Counting those as three incorrect implementations would require me to know rather more than I do.

## Was there something special about the Codex configuration?

I went back through the requests. Glimmer made nine calls during the Codex review. The largest request carried 21,995 input tokens. The longest response was 1,464 tokens.

I’d been considering whether I could get away with a 16K context. That particular request wouldn’t have fitted. The client would have had to leave something out, summarise it or split the work up. Which rather brings me back to the question I started with. Who decides what the model gets to see?

I’d configured a 32,768-token context, a ceiling of 4,096 output tokens per response and text only. The lab requested medium reasoning. All three 4-bit models ran through oMLX 0.8.8 on the same 32 GB Apple M6. I didn’t run a comparison against the defaults. I can describe the configuration that worked. I can’t tell you which of those settings bought me the result.

## What I’ll use

For Film Atlas I’d start with Glimmer and Codex. OpenCode gave me a perfectly usable alternative, albeit with two thirds of a second to spare on the review. If I’ve already done the analysis and can express the fault as a test, I’d happily use Claude Code with Glimmer again.

![25 of 27 tasks started. Eight setups qualified. Three reviews were graded and three repairs passed.](figures/04-summary.png)

*Figure 4. The denominators matter. Two tasks were blocked at qualification. The review and repair each had eight starts.*

There’s a fairly substantial qualification to all of this. I chose the Claude Code baseline having seen the earlier runs. I then ran the other two clients in a fixed order. Repeat 3 and Repeat 4 are identifiers in the lab. Each cell in that first diagram represents at most one attempt. I haven’t measured how often I’d get the same answer tomorrow.

Film Atlas is private. I’ve published the [code and results](https://github.com/MaverickHQ/macbench) so you can check the arithmetic and see how the lab works. You can’t reconstruct the application from those files. The [paper and method](https://github.com/MaverickHQ/macbench/blob/v1.4.1.post1/studies/suite/PAPER.md) set out the limits of this exploratory study. The next useful experiment would be to repeat it on a public repository, rotate the clients and have a second person grade the anonymised reviews.

The slightly uncomfortable bit is that I could have stopped after the first successful repair, published the time and the 1,014 passing checks, and every number would have been correct.

I’d have made a different decision about what to use on Monday morning.

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private.
