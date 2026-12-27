"""MacBench human and agent interface. Reads do not initialise a home."""
import argparse
import json
import os
import sys
from pathlib import Path

VERSION = "1.2.0"


def envelope(command, state, data, action, campaign=None, request=None, error=None):
    code = error['code'] if error else 0
    return dict(schema_version=1, command=command, ok=not code, code=code,
                request_id=request, campaign_id=campaign, state=state,
                data=data, error=error, next_action=action)


def display(result, machine):
    if machine:
        print(json.dumps(result, ensure_ascii=True, allow_nan=False),flush=True)
    elif result['command']=='help':
        print(result['data']['usage'])
    elif result['command']=='profiles' and 'profiles' in result['data']:
        for p in result['data']['profiles']:
            print(f"{p['id']:18} {p['mode']:9} {p['reason'] or 'ready'}")
    elif result['command']=='readiness' and result['data']:
        data=result['data']
        print('HOLD ·',data['scope'],'·',data['estimate'])
        print('Required ·',', '.join(data['blockers']))
        for row in data['pairings']:
            print(row['model'],'/',row['harness'],'·',', '.join(row['reasons']) or 'review only')
        print('Next',result['next_action'])
    elif result['command']=='plan' and result['ok']:
        data=result['data']
        print('Plan',data['plan_digest'])
        for slot,reason in zip(data['plan']['slots'],data['blockers']):
            print(slot['key'],slot['repetition'],slot['profile']['id'],slot['task']['id'],reason or 'ready')
        print('Maximum timed seconds',data['maximum_timed_seconds'])
    else:
        print(result['state'].upper(), result['campaign_id'] or '')
        if result['error']:
            print(result['error']['message'])
        for key, value in result['data'].items():
            if key=='release_scope':
                print('Prior release', 'approved' if value['historical']['approved'] else 'unverified',
                      '· prior device', value['prior_host'])
                print('Candidate',value['candidate']['spec'],'· HOLD ·',value['next'])
                continue
            if key=='build' and value:
                print('Build',value['spec'], '·', str(value['completed'])+'/'+str(value['total']),
                      'tasks complete ·',value['next_task'] or 'done',value['gate'] or '')
                continue
            if key=='slots':
                for slot in value:
                    print(' ',slot['key'],slot['repetition'],slot.get('outcome',slot['state']),slot.get('attempt_id',''))
                continue
            print(key.replace('_', ' ').capitalize(), 'unknown' if value is None else value)
        print('Next', result['next_action'])
    return result['code']


from .protocol import Problem, check, identifier

ERRORS = {2: 'Invalid arguments', 3: 'Missing resource or capability', 4: 'Request conflict',
          5: 'Owner permission or safety check required', 6: 'Evidence verification failed',
          7: 'Worker unavailable or timed out', 8: 'Internal error', 130: 'Viewer detached'}


def failure(command, code, message=None):
    return envelope(command, 'hold' if code == 5 else 'error', {},
                    'macbench --help' if code == 2 else 'macbench status',
                    error=dict(code=code, kind=ERRORS[code].lower().replace(' ', '_'),
                               message=message or ERRORS[code], retryable=code == 7))


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Problem(2)


HELP="""MacBench 1.2  ·  local coding benchmarks

Read
  readiness [--decision STATE] [--evidence FILE]   Offline pairing and resource checks
  doctor --target reader|operator     Check prerequisites without loading
  profiles list | profiles show ID    Inspect models and harnesses
  plan --profile ID --task ID         Resolve one slot, or use --matrix FILE
  status [--campaign ID | --request-id KEY]
  inspect --campaign ID | --attempt ID
  watch --campaign ID [--after N] [--timeout SECONDS] [--ndjson]
  compare --base ID --candidate ID --factor model|harness|configuration
          [--base-key KEY --candidate-key KEY]
  report --campaign ID|latest [--format markdown|csv] [--out NEW_PATH]
         [--diagnostic --out NEW_PATH]   Writes only to a fresh destination
  verify --bundle FILE --sha256 HASH
  release status                       Owner controls release, default HOLD

Write  ·  Add --dry-run for validation without changes
  run --offline --profile ID --task ID --request-id KEY
  run --offline --matrix FILE --request-id KEY
  pause | resume | cancel --campaign ID --request-id KEY
  recover --campaign ID (--dry-run | --apply --request-id KEY)
  worker serve | watcher serve --home PATH   Foreground operator processes
  Live work requires --live --exclusive --window ID --plan-digest HASH
  and separate owner approval. The Cascade pilot is closed. There is no live start for this candidate.

Start with Python 3.9+ and the installed reader
  macbench doctor --target reader
  macbench run --offline --profile sample-good --task order --request-id demo-001
  macbench report --campaign latest

Global  --home PATH  --json  --non-interactive  --no-color  --help  --version
JSON returns one object. Watch streams events with --ndjson. Press Ctrl-C to detach.
Exit  0 success  2 usage  3 missing  4 conflict  5 hold  6 integrity  7 timeout
      8 internal error  130 detached"""


def arguments(argv):
    common = Parser(add_help=False, allow_abbrev=False, argument_default=argparse.SUPPRESS)
    for flag in ('json','ndjson','no-color','non-interactive','version','help'):
        common.add_argument('--'+flag, action='store_true')
    common.add_argument('--home')
    def make(**kwargs):
        return Parser(parents=[common], add_help=False, allow_abbrev=False, **kwargs)
    parser = make(prog='macbench', description='Local coding benchmarks. Start with profiles list.')
    subs = parser.add_subparsers(dest='command')
    for name in ('readiness','status','inspect','plan','run','pause','resume','cancel','recover','watch',
                 'worker','watcher','profiles','doctor','report','compare','verify','release'):
        sub = subs.add_parser(name, parents=[common], add_help=False, allow_abbrev=False)
        if name in ('plan','run'):
            sub.add_argument('--profile')
            sub.add_argument('--task')
            sub.add_argument('--matrix')
            if name=='run':
                sub.add_argument('--candidate')
                sub.add_argument('--window-start',type=int)
        if name in ('run','resume'):
            for flag in ('live','offline','exclusive'):
                sub.add_argument('--'+flag, action='store_true')
            sub.add_argument('--plan-digest')
            sub.add_argument('--window')
        if name in ('run','resume','cancel','recover','pause','status'):
            sub.add_argument('--request-id')
        if name in ('run','resume','cancel','recover','pause','worker','watcher'):
            sub.add_argument('--dry-run',action='store_true')
        if name in ('status','inspect','pause','resume','cancel','recover','watch','report'):
            sub.add_argument('--campaign')
        if name == 'recover':
            sub.add_argument('--apply',action='store_true')
        if name == 'inspect':
            sub.add_argument('--attempt')
        if name == 'watch':
            sub.add_argument('--after',type=int,default=0)
            sub.add_argument('--timeout',type=int)
        if name in ('worker','watcher','profiles','release'):
            sub.add_argument('verb',nargs='?')
        if name == 'profiles':
            sub.add_argument('profile_id',nargs='?')
        if name=='readiness':
            from .readiness import ACTIONS
            sub.add_argument('--evidence')
            sub.add_argument('--decision',choices=tuple(ACTIONS))
        if name == 'doctor':
            sub.add_argument('--target',choices=['reader','operator'])
        if name == 'report':
            sub.add_argument('--format',choices=['csv','markdown'])
            sub.add_argument('--out')
            sub.add_argument('--diagnostic',action='store_true')
        if name == 'compare':
            for flag in ('base','candidate','base-key','candidate-key','factor'):
                sub.add_argument('--'+flag)
        if name == 'verify':
            sub.add_argument('--bundle')
            sub.add_argument('--sha256')
    a = parser.parse_args(argv)
    if not a.command or getattr(a, 'help',False) or getattr(a,'version',False):
        return envelope('help','ready',{'usage': VERSION if '--version' in argv else HELP},
                        'macbench status')
    a.root = Path(getattr(a,'home',os.environ.get('MACBENCH_HOME','~/.macbench'))).expanduser()
    for key in ['campaign','request_id','profile','task','attempt','base','candidate','base_key','candidate_key']:
        value = getattr(a,key,None)
        if value is not None:
            check(identifier(value))
    if a.command=='status' and not hasattr(a,'home') and 'MACBENCH_HOME' not in os.environ:
        from .board import pilot_home
        a.root=pilot_home(Path(__file__).resolve().parents[1],a.root)
    if a.command == 'watch':
        check('--json' not in argv,2,'Use watch --ndjson for streaming events')
    else:
        check('--ndjson' not in argv)
    if a.command in ('pause','resume','cancel','recover','watch','report'):
        check(a.campaign and (a.command == 'report' or a.campaign != 'latest'))
    if a.command in ('pause','resume','cancel','recover','run'):
        check(a.request_id or a.dry_run)
    if a.command == 'recover':
        check(a.apply != a.dry_run)
    if a.command == 'status':
        check(not (a.request_id and a.campaign))
    if a.command == 'inspect':
        check(bool(a.campaign) != bool(a.attempt))
    return a


def dispatch(a):
    result=command(a)
    if a.command in ('release','status','doctor'):
        here=Path(__file__).resolve().parent
        if not (here/'distribution.json').exists() and (here.parent/'tools/provenance.py').is_file():
            from tools.provenance import release_scope
            scope=release_scope()
        else:
            scope=dict(historical=dict(approved=False),prior_host='unavailable',
                       candidate=dict(spec='04-macbench-v12',version=VERSION,approved=False),
                       available=['status','preview','offline'],may_launch=False,
                       next='Review private evidence in the source checkout')
        result['data']['release_scope']=scope
    if a.command=='status':
        from .board import progress
        info=progress()
        result['data']['build']=info
        if info and info['spec'] in ('04-macbench-v12','03-macbench-live'):
            if result['state']=='idle':
                if info['gate']=='owner' and info['next_task']=='3.3':
                    result['next_action']='Await owner Terminal capture with tools/review-v12.command. Keep oMLX unloaded.'
                    return result
                if info['stage']=='done' and not info['next_task']:
                    result['next_action']='Build complete. Live work on hold. Keep oMLX unloaded.'
                    return result
                result['next_action']={'owner':'Await owner review. Keep oMLX unloaded.',
                    'running':'Build in progress. Keep oMLX unloaded.',
                    'blocked':'Reconcile task evidence before continuing.',
                    'stale':'Check the build session before resuming.'}.get(info['gate'],
                        'Check Builder for '+(info['next_task'] or 'release review'))
            return result
        if result['state']=='idle' and info and info['next_task'] in ('6.1','6.2'):
            result['next_action']=('tools/review-v1.command' if info['gate']=='blocked'
                                   else 'Review evidence/v1/6.1/review.html')
        if result['state']=='idle' and info and info['next_task']=='7.2':
            result['next_action']='Owner decision: reserve a Mac verification window or keep release on HOLD'
        if result['state']=='idle' and info and info['next_task'] in ('8.1','8.2',None):
            result['next_action']='New models on HOLD. Check macbench release status'
        if result['state']=='idle' and info and (info['next_task']=='7.3' or info['maintenance']):
            result['next_action']={
                'awaiting_start':'Start tools/drill-v1.command in Terminal with oMLX idle and unloaded',
                'in_window':'Maintenance window open. Check Terminal for progress. Do not start another job.',
                'review':'Review the Mac drill receipt in evidence/v1/8.2/integration/host',
            }.get(info['maintenance'],'Inspect maintenance evidence and oMLX status before proceeding')
    return result


def command(a):
    from .journal import Journal, summary
    journal = Journal(a.root)
    cmd = a.command
    from .planner import profile, NAMES, doctor
    from .commands import report, verified_rows
    if cmd=='readiness':
        from .readiness import readiness,guidance
        action=guidance(a.decision) if a.decision else 'Record exact model and harness revisions. Keep oMLX unloaded.'
        from .planner import matrix
        supplied=matrix(a.evidence) if a.evidence else {}
        check(isinstance(supplied,dict) and set(supplied)<= {'profiles','host'})
        data=readiness(**supplied)
        if all(row['eligible'] for row in data['pairings']):
            data['blockers']=data['blockers'][1:]
            if not a.decision:
                action='Review the proposed profiles with the owner. Keep oMLX unloaded.'
        return envelope(cmd,'hold',data,action,error=failure(cmd,5)['error'])
    if cmd=='release':
        check(a.verb=='status')
        # Private receipts and the owner decision source never ship in a wheel.
        here = Path(__file__).resolve().parent
        if not (here/'distribution.json').exists() and (here.parent/'tools/release_status.py').is_file():
            from tools.release_status import review
            status = review()
            status['scope_note']='Legacy device checks only. See release_scope for the 1.2.0 candidate.'
            state = status.pop('state').lower()
            return envelope(cmd, state, dict(status, eligible=state == 'go'),
                            'Review current evidence and blockers with the owner')
        return envelope(cmd, 'hold', dict(eligible=False, allowed=[], checks={'host':None},
                        blockers=['local evidence unavailable','owner release decision'],
                        may_launch=False, may_merge=False, may_publish=False),
                        'Check release status from the reviewed source checkout')
    if cmd=='compare':
        from .analysis import compare
        check(a.base and a.candidate and a.factor)
        left,right=journal.read(a.base),journal.read(a.candidate)
        verified_rows(journal,left)
        verified_rows(journal,right)
        data=compare(left,right,a.base_key,a.candidate_key,a.factor)
        data['attempted']=sum(p[k] is not None and p[k]['outcome'] not in
                              ('pending','skipped','excluded') for p in data['pairs'] for k in ('base','candidate'))
        return envelope(cmd,'ready',data,'macbench status')
    if cmd=='report':
        return report(journal,a)
    if cmd=='verify':
        from .proof import verify_bundle
        import re
        check(a.bundle and a.sha256 and re.fullmatch('[a-f0-9]{64}',a.sha256))
        return envelope(cmd,'verified',verify_bundle(Path(a.bundle),a.sha256),'macbench status')
    if cmd=='doctor':
        result=doctor(a.target)
        return envelope(cmd,'hold' if result['blockers'] else 'ready',result,'macbench profiles list')
    if cmd=='profiles':
        check((a.verb=='list' and not a.profile_id) or (a.verb=='show' and a.profile_id))
        result=profile(a.profile_id) if a.profile_id else dict(profiles=[profile(k) for k in NAMES])
        return envelope(cmd,'ready',result,'macbench plan --profile sample-good --task order')
    if cmd=='watch':
        from .signals import stream
        return stream(journal,a.campaign,a.after,a.timeout,getattr(a,'ndjson',False))
    if cmd == 'status' and not (a.root / 'journal.db').exists():
        check(not (a.campaign or a.request_id),3)
        return envelope(cmd,'idle',dict(worker_at=None, resident_bytes=None,
                        model_guidance='Keep oMLX unloaded', last_result=None), 'macbench profiles list')
    if cmd=='plan':
        from .planner import resolve
        result=resolve(a)
        return envelope(cmd,'hold' if any(result['blockers']) else 'planned',result,'macbench status')
    if cmd == 'run':
        from .planner import resolve, validate_frozen
        data=resolve(a)
        plan=data['plan']
        check(a.live != a.offline and a.live==(plan['mode']=='live'))
        if a.live:
            check(a.plan_digest and a.exclusive and a.window)
            check(data['plan_digest']==a.plan_digest,4)
            if a.profile=='cascade-opencode-test-c' and a.dry_run:
                try:
                    from .operator import preview
                except ImportError:
                    raise Problem(5)
                return envelope(cmd,'preview',preview(),'Keep oMLX unloaded until owner review')
            if (a.profile=='cascade-opencode-test-c' and a.candidate and a.window_start and
                    sys.stdin.isatty() and not Path(__file__).with_name('distribution.json').exists()):
                check(not hasattr(a,'home'),5)
                from tools.candidate import owner_run
                result=owner_run(a.candidate,a.window,a.window_start,a.request_id)
                return envelope(cmd,'hold',result,'Review the original pilot receipts. No retry.',
                                result.get('campaign'),a.request_id)
            raise Problem(5)
        check(not (a.window or a.exclusive or a.plan_digest))
        validate_frozen(plan,data['plan_digest'])
        if a.dry_run:
            return envelope(cmd,'preview',dict(data,dry_run=True),'macbench status')
        c, created = journal.create(plan,a.request_id)
        if created:
            c = journal.execute(c['id'])
    elif cmd in ('worker','watcher'):
        check(a.verb=='serve' and hasattr(a,'home'))
        package=Path(__file__).with_name('distribution.json')
        if package.exists():
            check(json.loads(package.read_text())['role']=='operator',3)
        if not a.dry_run:
            journal.serve(cmd)
        return envelope(cmd,'preview',{'dry_run':True},'macbench status')
    elif cmd in ('pause','cancel','resume'):
        if cmd=='resume':
            check(not (a.live or a.exclusive or a.window or a.plan_digest),5)
        c = journal.control(a.campaign,cmd,None if a.dry_run else a.request_id)
        if cmd=='resume' and not a.dry_run:
            c = journal.execute(c['id'])
    elif cmd == 'recover':
        c = journal.recover(a.campaign,a.request_id if a.apply else None)
    elif cmd in ('status','inspect'):
        if cmd=='status' and not (a.request_id or a.campaign):
            c,last=journal.current()
            prior=last and last.get('report')
            outcome=prior.get('outcome',last['state']) if isinstance(prior,dict) else last and last['state']
            if c is None:
                return envelope(cmd,'idle',dict(last_result=last and last['id'],outcome=outcome,
                                worker_at=None,resident_bytes=None,model_guidance='Keep oMLX unloaded'),
                                'macbench report --campaign latest' if last else 'macbench profiles list')
            data=summary(c)
            data.update(last_result=last and last['id'],outcome=outcome)
            return envelope(cmd,c['state'],data,'macbench inspect --campaign '+c['id'],c['id'])
        c = journal.read(a.campaign,getattr(a,'request_id',None),getattr(a,'attempt',None))
    else:
        raise Problem(3)
    data=summary(c)
    if cmd=='inspect':
        data['plan']=c['plan']
        data['verified']=verified_rows(journal,c,True)[1]
    if getattr(a,'dry_run',False):
        data.update(dry_run=True,predicted=c['state'])
    return envelope(cmd,'preview' if data.get('dry_run') else c['state'],data,
                    'macbench inspect --campaign '+c['id'],c['id'],getattr(a,'request_id',None))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    machine = '--json' in argv or '--ndjson' in argv
    cmd = 'parse'
    try:
        args = arguments(argv)
        if isinstance(args,dict):
            result = args
        else:
            cmd = args.command
            result = dispatch(args)
    except Problem as exc:
        result = failure(cmd,exc.code,exc.message)
    except KeyboardInterrupt:
        result = failure(cmd,130)
    except Exception:
        import uuid
        result = failure(cmd,8,'Internal error '+uuid.uuid4().hex[:12])
    if result and '--ndjson' in argv and result.get('error'):
        from .protocol import now
        result.update(event_type='error',at=now(),sequence=None,event_id=None)
    return display(result,machine) if result is not None else 0
