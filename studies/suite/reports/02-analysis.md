# The fastest answer gave me the wrong number

If I had picked a project reviewer by speed, I would have picked GLM with Codex. It delivered a structured answer in two minutes and 15 seconds. It even supplied file references.

One detail changed my reading of the entire answer. GLM said the second collection had 7,287 recorded claims. The verification record said 328. It also dismissed screenshots that the acceptance checklist explicitly required. A developer following that advice could sign off on unfinished work.

![GLM with Codex scored 4 in 134.81 seconds. Glimmer scored 10 with Codex in 404.37 seconds and 9 with OpenCode in 599.34 seconds.](../figures/02-analysis.png)

*Figure 2. Only three of eight attempted reviews yielded a final submission. The other five received no score.*

I used one GPT session to check each submitted answer against the same project files. It awarded up to two points each for architecture, scope, evidence, outstanding work and practical usefulness. It could see the model and client names.

Glimmer with Codex earned full credit. Its strongest contribution was separating tests someone had already run from browser checks that still needed doing. The OpenCode answer also gave a usable plan, although it understated the number of filming-location records.

I would be cautious about that one-point difference. A second reviewer could reasonably weigh the error differently. The more consequential distinction was between a review I could act on and one that would send me back through the repository to check its basic claims.

Could the same configurations also change code safely? For that question I had an executable test.

[Previous report](01-client.md) · [Next report](03-repair.md) · [Rubric](../METHOD.md)
