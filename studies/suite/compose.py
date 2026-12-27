"""Assemble a Substack draft from the three source reports without network access."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPORTS = ('01-client', '02-analysis', '03-repair')
INTRO = """# MacBench: Evaluating Local AI Coding Agents on Consumer Apple Silicon

*I ran three models through three coding clients on a 32 GB Mac. The client that delivered the fastest fix left me waiting for a project review.*"""
END = """## What I would run tomorrow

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

[Code and benchmark data](https://github.com/MaverickHQ/macbench) · [Technical paper and methods](https://github.com/MaverickHQ/macbench/blob/v1.4.1.post1/studies/suite/PAPER.md)"""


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
