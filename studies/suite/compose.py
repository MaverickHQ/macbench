"""Assemble a Substack draft from the three source reports without network access."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPORTS = ('01-client', '02-analysis', '03-repair')
INTRO = """# What was I actually benchmarking?

*Three local models, three coding agents and a bug in Film Atlas.*

TL;DR — I went into this thinking I would end up with a model I could run on my Mac. I’ve ended up with a rather more specific answer. For the work I tested I’d use Glimmer with Codex. Had I confined the exercise to fixing the bug I’d have chosen Glimmer with Claude Code. Same model. Same Mac. So what exactly did I measure?

Reading back through [The World Model We Actually Built](https://harveygill.substack.com/p/the-world-model-we-actually-built), I found myself asking a familiar question. If I change the agent inside a system, how much of what I’ve observed belongs to the agent? With MacBench I’ve managed to give myself the same problem the other way round. I wanted to change the model and take the rest of the system for granted.

The bit I took for granted was the software I use to talk to it."""
END = """## Was there something special about the Codex configuration?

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
