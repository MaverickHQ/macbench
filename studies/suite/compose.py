"""Assemble a Substack draft from the three source reports without network access."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPORTS = ('01-client', '02-analysis', '03-repair')
INTRO = """# Would I give a local coding agent the next ticket?

*Three models, three coding clients and one application on a 32 GB Mac. The most useful measure turned out to be what I still had to do when the agent stopped.*

I spent just under 93 minutes of recorded agent time asking for project reviews and repairs. Fifty-five of those minutes ended without a review I could read or a change that passed the tests.

There’s a qualification to that figure. I counted a review that got four marks out of ten as delivered. It was on time, it was comprehensible and, had I followed one of its recommendations, I could have signed off work that was still outstanding.

I started MacBench because I wanted to know which language model I could use locally for my own development work. If I were making the decision for an engineering team I’d start with Glimmer running through Codex, give it a bounded piece of work and retain an engineer at the point of acceptance. For a well-specified repair I’d also try Glimmer with Claude Code.

The reason for the two answers lies in who has to establish that the work is complete."""
END = """## The fifty-five minutes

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

© 2026 MaverickHQ. Original research and charts licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). MacBench branding is reserved. Film Atlas remains private."""


def article():
    sections = [INTRO]
    for name in REPORTS:
        body = (HERE/'reports'/(name+'.md')).read_text().strip().rsplit('\n\n', 1)[0]
        sections.append('#'+body.replace('../figures/', 'figures/'))
    return '\n\n'.join([*sections, END])+'\n'


if __name__ == '__main__':
    target = HERE/'SUBSTACK.md'
    if sys.argv[1:] == ['--check']:
        if article() != target.read_text():
            sys.exit('Regenerate SUBSTACK.md with compose.py')
    elif len(sys.argv) == 1:
        target.write_text(article())
    else:
        sys.exit('Usage: compose.py [--check]')
