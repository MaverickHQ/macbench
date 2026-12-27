"""MacBench A/B/C foreground entry point."""
import argparse
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.abcbench.bench import Bench, base, LEVELS, MODELS, BUDGETS, profile_for, budget_for, source_for
from tools.abcbench.attribution import PROFILES, MATCHED, HEADER_OFF
from tools.abcbench.recovery import recover
from macbench.study.records import read
from tools.abcbench.status import comparison, describe, freeze, snapshot, review


def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(prog="bench.command",allow_abbrev=False)
    cli.add_argument("action",choices=("plan","preflight","run","status","review","export","recover","compare"),
                     default="plan",nargs="?")
    cli.add_argument("--repeat",type=int,default=1,choices=range(1,21),metavar="1..20")
    cli.add_argument("--reuse-a",type=int,choices=range(1,21),metavar="1..20",
                     help="Use all completed A observations from an earlier repeat")
    cli.add_argument("--claude-profile",choices=PROFILES,
                     help="Claude child environment for A and C only. Matched uses each context and the 4096 output cap.")
    cli.add_argument("--against",type=int,choices=range(1,21),metavar="1..20",
                     help="Default-attribution A repeat to compare with this repeat")
    cli.add_argument("--out",type=Path)
    cli.add_argument("--b-minutes",choices=tuple(BUDGETS),type=int,
                     help="Total capacity budget for three models. Defaults to the saved plan or 360.")
    args=cli.parse_args()
    if bool(args.out)!=(args.action=="export"):
        cli.error("Only export requires --out NEW_DIRECTORY")
    if bool(args.against)!=(args.action=="compare"):
        cli.error("Only compare requires --against REPEAT")
    n=args.repeat
    if args.claude_profile is not None and args.action not in ("plan","preflight","run"):
        cli.error("Only plan, preflight and run can specify the Claude profile setting")
    mode=profile_for(n,args.claude_profile)
    if args.action=="recover":
        if args.reuse_a is not None or args.b_minutes is not None:
            cli.error("Use recover with --repeat only")
        recover(n)
        return
    if args.reuse_a is not None and args.action not in ("plan","preflight","run"):
        cli.error("Only plan, preflight and run can select an A baseline")
    minutes=budget_for(n,args.b_minutes)
    if args.action=="plan":
        print("Offline only ·",", ".join(MODELS),"· no Docker")
        a=source_for(n,args.reuse_a)
        if a!=n:
            from tools.abcbench.bench import baseline
            baseline(a,mode)
            print("A · reuse repeat",a,"· verified · no new A trials")
        else:
            print("A · 32K timed Lite · 3/10/20 min · 99 timed minutes")
        print("Claude profile ·",mode,"· A/C only · sandboxed client")
        if mode in MATCHED:
            print("Claude context · A 32768 · C selected capacity · maximum output 4096")
        if mode in HEADER_OFF:
            print("CLAUDE_CODE_ATTRIBUTION_HEADER=0 · measured Claude clients only")
        saved=base(n)/"plan.json"
        limit=read(saved)["plan"]["probe_s"] if saved.is_file() else BUDGETS[minutes]
        print("B · synthetic recall ·",LEVELS,"· 3 cold/warm pairs per level")
        print("B ·",minutes,"minutes total ·",minutes//len(MODELS),"minutes per model ·",
              limit,"seconds per request")
        print("C · largest verified level per model · timed Lite · up to 99 timed minutes")
        print("One reviewed 12-hour window · Ctrl-C stops · defer rubric scoring until review")
        print("Private evidence",base(n))
        if saved.exists() or (a==n and mode=="default"):
            print(describe(n))
    elif args.action=="compare":
        print(comparison(n,args.against))
    elif args.action=="status":
        print(describe(n))
    elif args.action=="review":
        review(n)
    elif args.action=="export":
        freeze(n,args.out)
    else:
        try:
            Bench(n,minutes,args.reuse_a,mode).start(check_only=args.action=="preflight")
        finally:
            if args.action=="run":
                snapshot(n)


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("STOP · inspect status and cleanup receipts",file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        reason=str(exc) if isinstance(exc,(ValueError,RuntimeError,OSError)) else type(exc).__name__
        print("HOLD ·",reason[:280],file=sys.stderr)
        sys.exit(3)
