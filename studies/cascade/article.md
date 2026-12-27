# Nine passes on my MacBook. Could the same model build a watchlist?

*Three coding tools, one local model and a question I kept coming back to. If I leave the laptop alone for half an hour, what will be ready when I get back?*

I saved The Godfather. The film appeared in the list. The tab said **Watchlist (0)**.

I was looking at a feature a coding agent had left behind after its 30 minutes ran out. The original tests passed. So did the tests the agent wrote. It took one click in a browser to find a count that disagreed with the list.

By then I’d already had to fix my own test. It looked for a control before opening the panel where the brief allowed the agent to put it. I corrected the check and ran it against the same workspace. At 390 pixels wide, the stale count stopped the test. Anything further down that checklist remained untested.

That exchange between the code and the benchmark took me from a planned 90-minute session to three days of work on a 32 GB MacBook.

## What ran on the Mac

From 22 to 24 December 2026 I used one 4-bit Nemotron Labs Cascade 3 30B A3B checkpoint through oMLX. Claude Code, Codex and OpenCode were the three clients. Each brought its own way of assembling prompts, exposing tools, editing files and deciding that a task was finished.

My primary question was whether a client handed over working code by the deadline. I also wanted to know whether it left something useful behind. An independent check could answer the second question hours later. It couldn’t turn a late patch into an on-time pass.

| Assignment | Time allowed | Planned | Started | Passed on time |
|---|---:|---:|---:|---:|
| Python duration utility | 15 min | 9 | 9 | 9 |
| Astropy issue 12907 | 15 min | 3 | 3 | 0 |
| Film Atlas Watchlist, three rounds | 30 min | 9 | 8 | 0 |
| Film Atlas playback repair | 20 min | 3 | 3 | 0 |
| **Total** | | **24** | **23** | **9** |

The archive has 27 rows. Two records from the second Watchlist round and an interrupted Codex attempt from the final round sit outside the comparison. The 24 planned slots include one OpenCode turn that never started because the controller had already stopped. Counting it as a failed submission would invent work the client never did.

## The easy task hid a scheduling problem

Each client got three turns at the Python utility. I rotated the starting order. Every submission passed the same 18 independent command-line checks.

| Client | Median time | Fastest | Slowest |
|---|---:|---:|---:|
| Claude Code | 103.82 s | 61.98 s | 172.91 s |
| Codex | 103.87 s | 87.17 s | 237.35 s |
| OpenCode | 156.75 s | 117.90 s | 746.21 s |

Five hundredths of a second separated the first two medians. With three trials each, I wouldn’t use that difference to choose a tool. I would remember that OpenCode took under two minutes on one run and over twelve on another.

The next task changed my view of a timeout. All three clients ran out of time on the Astropy issue. I recovered the patch left in Claude Code’s workspace and sent it through the independent evaluator. It passed. I had a useful repair and three missed deadlines. Both results belonged in the report.

## Did the fixes help?

For the Watchlist I wanted a saved film to survive a reload, appear in a filtered list and agree with the count on the tab. After the first round I removed conflicting instructions, moved browser checks to the controller, asked for an early edit and changed the response relay. Before the final round I also disabled multi-agent features in Codex and changed when the relay acknowledged an OpenCode request.

| Client | First round | Revised round | Final round |
|---|---|---|---|
| Claude Code | First edit at 16m 51s, timed out | No edit recorded, timed out | First edit at 20m 06s, timed out |
| Codex | Output limit | Model ID rejected | Output limit |
| OpenCode | Broken pipe at deadline | Never started | First edit at 14m 47s, timed out |

**Coverage recovered from two starts to three. Accepted features stayed at zero.** The model ID error disappeared in the Codex recovery, but the underlying task still didn’t finish. The relay recorded 25 successful HTTP responses. The last response used its entire 32,768-token output allowance for reasoning. The run produced no file edit.

An early edit wasn’t a reliable substitute for a working feature either. Claude Code edited later in the final round than it had in the first. OpenCode left a module and a test behind without connecting the feature to the app.

The client versions changed, some runs shared a cache and I bundled several fixes together. These observations tell me where to investigate. They can’t isolate the effect of a particular change.

## A repair with an answer key

I introduced a single fault in Film Atlas. If you select a 1972 film, drag the timeline to 1980 and press Play, playback should start in 1972. If you pause in 1980 and press Resume, it should continue from 1980.

The existing tests missed the fault. An independent check exercised 1,014 combinations of films and intermediate years across two collections. The broken control failed every check. The known repair passed every check.

All three clients timed out on the 20-minute repair. OpenCode edited the file after 941.56 seconds, about 15 minutes 42 seconds. The independent runtime check on that recovered patch couldn’t start in the review environment. Its correctness remains unknown. The 1,014 passes belong to the known repair.

## The 21-second run that I left out of the table

I built a stricter controller and tried one further Cascade and OpenCode pilot. Before the timed repair, the client had to read a short value from one file and replace the word `pending` in another. The controller would allow the repair only after that edit succeeded.

The server recorded a completion. OpenCode recorded an interrupted step. The answer file still said `pending`. After 20.948 seconds, including startup and cleanup, the window had produced **zero timed attempts and zero grades**. The model unloaded, the controller verified cleanup and the Mac was available again.

Comparing 21 seconds with the earlier 20-minute timeout would make the new system look spectacularly fast. It hadn’t reached the assignment.

That short run exposed two problems in my measurements. First, the controller saved the word `Problem` where I needed the name of the failed check. In an offline simulation I later found that a request finishing between two observations could make the controller mistake its own traffic for another user’s. I can reproduce that fault. The old record cannot tell me whether it stopped this pilot.

Second, I’d started with the model unloaded. Even so, the server restored 431 of 480 prompt tokens from its prefix cache. The new lab records initial residency and observed token reuse separately.

## What changed in the lab

I turned the interrupted pilot into a test for the controller. I let a simulated request finish between two status readings. The old controller flagged outside traffic. The revised controller took another reading and recognised its own request. When I added a competing request, it still stopped. I haven’t repeated that test with a live model.

I also made the lab record which earlier run it will compare against before it starts work. In rehearsal, changing the baseline file during the run prevented the lab from reporting an improvement. That matters when two fixes land together or a faster run never reaches the assignment.

## What I’d trust it with

I’d use this setup again for a small utility with a cheap independent test. I’d inspect what it left behind on a repair. For a feature that crosses a browser, application state and storage, I’d budget time to exercise it myself.

Before I compare another model, I want the lab to answer three questions every time it stops. Did the client reach the task? What was the first check that failed? Was the Mac released safely?

And for a watchlist, I’d still start with one film. Save it. Count the entries. Read the tab.

## Check the figures

The companion archive is called `MacBench-Cascade-study.zip`. Check its SHA-256 digest against the separately supplied checksum, then extract it into an empty directory. From that directory, run this command with Python 3.9 or later.

```sh
python3 -IB replay.py
```

The script reconstructs the six groups and prints the totals. It checks the duration summaries and keeps the later pilot separate. The Markdown and CSV files appear in `out/`. The archive contains aggregate results and the replay code. I’ve kept individual runs and the private application out of it, so you can check the arithmetic but can’t independently regrade the submissions or recompute the medians from raw timings.
