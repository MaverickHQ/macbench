# The acceptance criterion that disappeared

The quickest review, in a little over two minutes, came from GLM running through Codex. It was structured, referenced files and attributed 7,287 claims to the second collection. The verification record for that collection documents 328.

The error that would have worried me if I’d been responsible for the release was elsewhere in the answer. The review discounted the need to produce screenshots. The acceptance checklist required them.

Consider what happens if that review becomes the basis of the next sprint. The team can take an item out of the backlog without anybody doing the work, changing the requirement or supplying the missing evidence. The application hasn’t changed. The organisation’s account of its readiness has.

In [The Adversarial Quality Loop](https://harveygill.substack.com/p/the-adversarial-quality-loop) I explored what happens when you give a second agent an external standard against which to challenge a decision. I had a rather prosaic version of the same problem here. Somebody had to go back to the file.

I used one GPT-6 Codex session to check the three submissions against the project evidence. The judge knew which configuration produced each answer. It awarded up to two marks apiece for architecture, scope, evidence, outstanding work and practical usefulness. GLM received four. Glimmer, through Codex, received ten. Through OpenCode it received nine.

The one mark concerned an understated count of filming locations. I wouldn’t select an engineering platform on the strength of that difference. I would want to know why the same local model took six minutes and forty-four seconds to produce one review and came within a second of missing the ten-minute deadline on the other.

## How the smaller exchange required more processing

When I ask an agent to review a project I see one instruction and eventually a response. At the inference server the instruction becomes a series of requests. The model asks to read a file. The client executes the read. On a subsequent call the model gets the result together with material it may already have seen. The server can reuse some of the work it did on the preceding input.

![Glimmer with Codex processed 19,963 uncached input tokens. With OpenCode it processed 27,564. GLM with Codex processed 14,507.](../figures/02-analysis.png)

*Figure 2. The spokes describe workload. Compare the same spoke between clients. The bars show the proportion of input tokens the server reported as cached.*

With Codex, Glimmer received 126,099 input tokens across nine calls. With OpenCode it received 90,706 across eight. If I’d stopped with those two counters I’d have concluded that the second exchange gave the model considerably less material to process.

Subtract the input reported as cached and the order reverses. Codex left 19,963 uncached tokens. OpenCode left 27,564. The smaller exchange contained 38% more uncached input. OpenCode also made 23 tool calls against eight and generated more output. I can describe these differences. I can’t allocate the additional three minutes and fifteen seconds between them.

For a team building the platform there’s a fairly inexpensive decision here. Save the request counters and the tool activity with the answer. Six months later you can reconstruct how the work was done. A transcript containing only my original instruction and the final review would have lost the distinction entirely.

[Previous report](01-client.md) · [Next report](03-repair.md) · [Rubric](../METHOD.md)
