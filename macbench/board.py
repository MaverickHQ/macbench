"""Build and campaign status are separate read models. Publish only display fields."""
import argparse
import json
import os
import re
import tempfile
import time
from datetime import datetime
from pathlib import Path

SPEC='04-macbench-v12'


REFERENCE='279f5832f7eca8c044cb79a02cf731a9a6ae43080a785fff2b6e8409df587d8c'


def visual_review(root):
    # Original dashboard at 9b32fd5. A valid capture still needs owner review.
    return visual_gate(root,reference='194c5a90297fe50292376a8b99ca12b12fdb7aa7419bb6d4224ab80911ba9741',
                       folder='evidence/v12/3.3/visual')


def visual_gate(root,decision=None,reference=REFERENCE,folder='evidence/v1/6.1'):
    """Check the captured files and a separately supplied owner decision. Never grant authority."""
    from hashlib import sha256
    from struct import unpack
    directory=root/folder
    missing=dict(state='missing',approved=False)
    try:
        raw=(directory/'captures.json').read_bytes()
        evidence=json.loads(raw)
        if (evidence['reference']!=reference or not evidence['browser'] or not evidence['at']
                or evidence['candidate']!=sha256((root/'dashboard.html').read_bytes()).hexdigest()):
            return missing
        for kind in ('reference','candidate'):
            for width in (390,1280):
                name=f'{kind}-{width}.png'
                image=(directory/name).read_bytes()
                if (len(image)<24 or image[:16]!=b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
                        or sha256(image).hexdigest()!=evidence['images'][name]):
                    return missing
                w,h=unpack('>II',image[16:24])
                if w!=width or h<900:
                    return missing
    except (OSError,ValueError,KeyError,TypeError):
        return missing
    receipt=sha256(raw).hexdigest()
    approved=(isinstance(decision,dict) and decision.get('actor')=='owner'
              and decision.get('decision')=='approved' and decision.get('widths')==[390,1280]
              and decision.get('capture_sha256')==receipt)
    return dict(state='approved' if approved else 'owner',approved=approved,capture_sha256=receipt)


def rehearsal_passed(root):
    """Credit the offline exercise only for the tested implementation."""
    from hashlib import sha256
    directory=root/'evidence/v1/8.2/integration'
    try:
        raw=(directory/'result.json').read_bytes()
        if sha256(raw).hexdigest()!=(directory/'result.sha256').read_text().strip():
            return False
        result=json.loads(raw)
        expected=dict(restarts=2,loss_notices=1,reservations=2,orphans=0,
                      reports_match=True,fixture_cleanup=True,live_operations=False,
                      outcomes=['rejected','accepted'])
        if not all(result[k]==v for k,v in expected.items()):
            return False
        files=list((root/'macbench').glob('*.py'))
        if not files:
            return False
        files.extend([root/'tools/rehearsal_v1.py',root/'tools/package.py'])
        return result['sources']=={str(path.relative_to(root)):sha256(path.read_bytes()).hexdigest()
                                    for path in files}
    except (OSError,KeyError,ValueError,TypeError):
        return False


def maintenance_status(root):
    # Read-only display. This projection cannot grant permission or certify cleanup.
    directory=root/'evidence/v1/8.2/integration'
    try:
        approval=json.loads((directory/'owner-window.json').read_bytes())
        from .maintenance import approval_valid, release_id
        if not approval_valid(approval,release_id()):
            return None
        runs=sorted((directory/'host').glob('run-*/start.json'))
        if not runs:
            return 'awaiting_start'
        start=json.loads(runs[-1].read_bytes())
        if start['release']!=approval['release']:
            return 'inspect'
        result=runs[-1].with_name('result.json')
        if not result.is_file():
            return 'inspect' if time.time()>=start['expires'] else 'in_window'
        end=json.loads(result.read_text())
        return 'review' if end['state']=='finished' and end['cleanup']=='verified' else 'inspect'
    except (OSError,ValueError,KeyError,TypeError,AttributeError,ImportError):
        return None


def build(root,spec=SPEC):
    folder=root/'.builder'/spec
    state=json.loads((folder/'state.json').read_text())
    text=(root/'.kiro/specs'/spec/'tasks.md').read_text()
    phases={}
    for line in (folder/'log.jsonl').read_text().splitlines():
        row=json.loads(line)
        if row['event']=='phase_done' and row['data']['gate']=='pass':
            phases[str(row['data']['n'])]=datetime.fromisoformat(row['at'].replace('Z','+00:00')).timestamp()
    live=spec in (SPEC,'03-macbench-live')
    maintenance=None if live else maintenance_status(root)
    captured=not live and visual_gate(root)["state"]!="missing"
    tasks=[]
    group=None
    pending=False
    for line in text.splitlines():
        top=re.match(r'^- \[.\] (\d+)\. (.+)',line)
        sub=re.match(r'^  - \[(.)\] (\d+\.\d+) (.+) \[(\w+)\]',line)
        if top:
            group,title=top.groups()
        if sub:
            tick,number,name,role=sub.groups()
            status='waiting'
            last=phases.get(group)
            if live:
                records=root/('evidence/v12' if spec==SPEC else 'evidence/live')/number
                attempts=sorted(records.glob('start.json' if spec==SPEC else '*/start.json'))
                latest=attempts[-1] if attempts else None
                finish=latest.with_name('finish.json') if latest else None
                passed=False
                if latest:
                    import hashlib
                    last=latest.stat().st_mtime
                    if finish.is_file():
                        outcome=json.loads(finish.read_bytes())
                        passed=(outcome.get('outcome')=='pass' and outcome.get('task')==number and
                                outcome.get('start_sha256')==hashlib.sha256(latest.read_bytes()).hexdigest())
                        last=finish.stat().st_mtime
                if spec==SPEC and passed:
                    passed=bool(outcome.get('outputs')) and all(
                        (root/p).is_file() and (root/p).resolve().is_relative_to(root.resolve())
                        and hashlib.sha256((root/p).read_bytes()).hexdigest()==pin
                        for p,pin in outcome['outputs'].items())
                credit=passed if spec==SPEC and latest else group in phases or passed
                if credit and (tick=='x' or spec==SPEC and passed) and not pending:
                    status='done'
                elif not pending:
                    pending=True
                    status='ready' if role=='auto' else 'owner'
                    if latest and not finish.exists():
                        status='running' if time.time()-last<1200 else 'stale'
                        if spec==SPEC and number=='3.3' and visual_review(root)['state']=='missing':
                            status='owner'
                    elif tick=='x' or latest:
                        status='blocked'
            elif tick=='x' and (group in phases or (number=='6.1' and captured)
                              or (number=='7.1' and rehearsal_passed(root))
                              or (number=='7.2' and maintenance)):
                status='done'
            elif not pending:
                pending=True
                status='ready' if role=='auto' else 'owner'
                if number=='7.3':
                    status={'review':'review','inspect':'blocked','in_window':'running'}.get(maintenance,'owner')
                if number=='6.1' and not captured:
                    status='blocked'
                if number=='6.1' and status=='ready':
                    status='review'
            tasks.append(dict(id=number,name=name,state=status,window=f'{group} · {title}',
                              deps=tasks[-1]['id'] if tasks else 'none',last=(max((f.stat().st_mtime for f in (root/'evidence/v1/8.2/integration/host').glob('run-*/start.json')),default=0)
                              if not live and number=='7.3' and status=='running' else last),
                              effort='High' if group in ('1','2','3','7','8') else 'Low' if group=='0' else 'Medium',
                              owner='Builder' if role=='auto' else 'Owner'))
        if tasks and line.strip().lstrip('- ').startswith('**Done when:**'):
            tasks[-1]['check']=line.split('**Done when:**',1)[1].strip()
    if state['spec']!=spec or not tasks:
        raise ValueError('invalid build snapshot')
    next_task=next((t for t in tasks if t['state']!='done'),None)
    steps=[['Phase '+n,'done',at] for n,at in reversed(list(phases.items()))]
    return dict(spec=spec,maintenance=maintenance,stage=state['stage'],track=state['track'],tasks=tasks,events=steps,
                completed=sum(t['state']=='done' for t in tasks),total=len(tasks),
                next_task=next_task and next_task['id'],gate=next_task and next_task['state'])


def pilot_home(root,fallback):
    base=root/'evidence/live/windows'
    if base.is_dir() and base.resolve()==base:
        homes=[p for p in base.iterdir() if re.fullmatch('[0-9a-f]{64}',p.name)
               and p.resolve()==p and (p/'journal.db').is_file() and not (p/'journal.db').is_symlink()]
        if homes:
            return max(homes,key=lambda p:(p/'journal.db').stat().st_mtime_ns)
    return fallback


def progress():
    for root in (Path(__file__).resolve().parents[1],Path.cwd()):
        try:
            data=build(root)
            return {k:v for k,v in data.items() if k not in ('tasks','events')}
        except (OSError,KeyError,TypeError,ValueError):
            continue
    return None


def activity(result):
    data=result['data']
    parts=['Benchmark '+result['state']]
    if result['campaign_id']:
        parts.append(result['campaign_id'])
    if data.get('last_result'):
        parts.append('Last '+data['last_result']+' '+data['outcome'])
    if data.get('worker_at'):
        parts.append('Heartbeat '+data['worker_at']+' ('+data['freshness']+')')
    parts.append('Live HOLD')
    parts.append(result['next_action'])
    return dict(message=' · '.join(parts),freshness=data.get('freshness'),worker_at=data.get('worker_at'))


def publish_board(root,home,directory):
    from .cli import arguments,dispatch
    model=build(root)
    result=dispatch(arguments(['status','--home',str(home)]))
    data=dict(at=time.time(),builder={k:model[k] for k in ('spec','stage','track')},
              issues=[],events=model['events'],tasks=model['tasks'],worker=activity(result))
    directory.mkdir(exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile('w',dir=directory,delete=False) as tmp:
        tmp.write('window.macbench='+json.dumps(data,ensure_ascii=True))
    os.replace(tmp.name,directory/'status.js')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--watch',action='store_true')
    parser.add_argument('--home',default=os.environ.get('MACBENCH_HOME','~/.macbench'))
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    while True:
        try:
            publish_board(root,pilot_home(root,Path(args.home).expanduser()),root/'.local')
        except Exception:
            if not args.watch:
                raise
            print('Display refresh failed. Last good snapshot preserved.',flush=True)
        if not args.watch:
            return
        time.sleep(10)


if __name__=='__main__':
    main()
