"""Local, allowlisted profiles and frozen experiment plans."""
import json
import shutil
import sys
from pathlib import Path

from .journal import fixture
from .profiles import load
from .protocol import Problem, check, digest, identifier
from .proof import sha

SAMPLES=('sample-good','sample-broken')
CANDIDATES={'qwen':'Qwen','dory':'Dory','glimmer-1.5':'Meta Glimmer 1.5','qwen-code':'Qwen'}
NAMES=(*SAMPLES,*CANDIDATES)


def profile(name,observed=None):
    if name==PILOT:
        return pilot_plan()['plan']['slots'][0]['profile']
    check(name in NAMES,3)
    if name in SAMPLES:
        try:
            raw=load(fixture(name))
        except (OSError,ValueError) as exc:
            raise Problem(6) from exc
        check(raw['model']['id']==name,6)
        for k in ('model','engine','task','harness','grader'):
            raw[k]['capabilities']=sorted(set(raw[k]['capabilities']))
        settings={'source':'recording'}
        ready=observed is None or observed==settings
        return dict(id=name,digest=digest(raw),mode='offline',ready=ready,
                    reason=None if ready else 'settings',settings=settings,**raw)
    return dict(id=name,mode='live',model=dict(id=CANDIDATES[name],revision=None),
                harness=dict(id='Qwen Code' if name=='qwen-code' else 'OpenCode',revision=None),
                engine={'id':'omlx','revision':None},ready=False,settings=None,
                reason='unverified model, conversion, licence, harness and runtime',digest=None)


def doctor(target,observed=None):
    check(target in ('reader','operator'))
    missing=[]
    for name in SAMPLES:
        if not profile(name,observed)['ready']:
            missing.append('settings')
    if target=='operator':
        if sys.platform!='darwin':
            missing.append('macOS')
        missing.extend(name for name in ('sandbox-exec','node','claude','codex','opencode') if not shutil.which(name))
        missing.extend(['owner approval source','exclusive window','verified worker and watcher',
                        'private task fixtures','engine readiness unknown','notification approval'])
    return dict(target=target,blockers=sorted(set(missing)),engine_status=None,loads=0)


def readiness(plan,qualification=None,shared=None,window=None):
    """One reason per slot. The first shared fault stops admission for all peers."""
    reasons=[]
    for item in plan['slots']:
        p=item['profile']
        reason=shared or item['exclusion'] or (None if p['ready'] else p['reason'])
        if not reason and qualification is not None:
            q=qualification.get(p['id'],'unqualified')
            reason=None if q=='pass' else q or 'unqualified'
        if not reason and window is not None:
            seconds=item['timeout_ms']/1000
            if seconds>window:
                reason='window'
            else:
                window-=seconds
        reasons.append(reason)
    return reasons


def inputs(name,task):
    p=profile(name)
    if p['mode']=='offline':
        check(task=='order')
        from .sample import PROMPT,ITEMS
        refs=dict(prompt=digest(PROMPT),fixture=digest(ITEMS),grader=digest(p['grader']),
                  code=sha(Path(__file__).with_name('sample.py').read_bytes()))
        return dict(profile=p,task=p['task'],inputs=refs,timeout_ms=30000)
    check(task in ('watchlist','repair'))
    return dict(profile=p,task=dict(id=task,revision=None),inputs=None,
                timeout_ms=1800000 if task=='watchlist' else 1200000)


def policy():
    return dict(domain='local',cache='cold',deadline='strict',disk_min=10*2**30,
                source={n:sha(Path(__file__).with_name(n+'.py').read_bytes())
                        for n in ('planner','adapters','verdict','journal','sample','profiles')})


def describe(plan):
    return dict(plan=plan,plan_digest=digest(plan),blockers=readiness(plan),
                maximum_timed_seconds=sum(s['timeout_ms'] for s in plan['slots'] if not s['exclusion'])/1000)


def matrix(path):
    def unique(pairs):
        check(len(dict(pairs))==len(pairs))
        return dict(pairs)
    def reject(_):
        raise Problem(2)
    try:
        obj=json.loads(Path(path).read_text(encoding='utf-8'),object_pairs_hook=unique,
                       parse_float=reject,parse_constant=reject)
        json.dumps(obj,ensure_ascii=False).encode()
    except OSError as exc:
        raise Problem(3) from exc
    except (ValueError,RecursionError) as exc:
        raise Problem(2) from exc
    return obj


def resolve(a):
    if a.profile==PILOT:
        check(not a.matrix and a.task=='repair-c')
        return pilot_plan()
    if a.matrix:
        check(not a.profile and not a.task)
        obj=matrix(a.matrix)
    else:
        check(a.profile and a.task)
        obj=dict(schema_version=1,factor='model',dependent_settings=[],exclusions=[],
                 slots=[dict(key='single',profile=a.profile,task=a.task,repetitions=1)])
    check(isinstance(obj,dict) and set(obj)=={'schema_version','slots','exclusions','factor','dependent_settings'})
    check(type(obj['schema_version']) is int and obj['schema_version']==1)
    check(obj['factor'] in ('model','harness','configuration'))
    # No installed fixture currently declares a dependent setting.
    check(obj['dependent_settings']==[])
    check(isinstance(obj['slots'],list) and obj['slots'] and isinstance(obj['exclusions'],list))
    excluded={}
    for e in obj['exclusions']:
        check(isinstance(e,dict) and set(e)=={'key','repetition','reason'})
        check(identifier(e['key']) and type(e['repetition']) is int and e['repetition']>0)
        check(isinstance(e['reason'],str) and e['reason'].strip())
        k=(e['key'],e['repetition'])
        check(k not in excluded)
        excluded[k]=e['reason']
    slots=[]
    keys=set()
    modes=set()
    for item in obj['slots']:
        check(isinstance(item,dict) and set(item)=={'key','profile','task','repetitions'})
        check(all(identifier(item[k]) for k in ('key','profile','task')))
        key=item['key']
        check(key not in keys)
        keys.add(key)
        n=item['repetitions']
        check(type(n) is int and n>0)
        check(len(slots)+n<=10000,3,'Local planner capacity exceeded')
        info=inputs(item['profile'],item['task'])
        modes.add(info['profile']['mode'])
        for rep in range(1,n+1):
            slots.append(dict(info,key=key,repetition=rep,exclusion=excluded.pop((key,rep),None)))
    check(not excluded and len(modes)==1)
    plan=dict(schema_version=1,mode=modes.pop(),factor=obj['factor'],dependent_settings=[],
              policy=policy(),slots=slots)
    return describe(plan)


def validate_frozen(plan,expected):
    check(digest(plan)==expected and plan['policy']==policy(),4)
    for slot in plan['slots']:
        fresh=inputs(slot['profile']['id'],slot['task']['id'])
        check(all(slot[k]==v for k,v in fresh.items()),4)
    check(plan['mode']=='offline',5)

PILOT='cascade-opencode-test-c'


def pilot_plan():
    inputs=dict(model='Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit',
        revision='4c140920741482913ea9cc9071387fba1395e226',engine='omlx 0.8.8',
        harness='opencode',version='2.6.6',conversion='MLX-4bit',
        binary='6cf372013e95085a93ebfad70addd126c32fa7c4792d3c933021fb38f158756f',
        fixture='34aab3882227bd97ac1b25d49d0246c68162e277ee0230ffd916f711319b5bd2',
        prompt='5cdbf5aeff82691cf1aec39f1f13ded5876108863f2996bb1234cbef82977577',
        grader='9b255ce17fa8c9739d8d4ab9e01dbfb86ef7379abb1af598690af18b54b063ec',
        cache='cold',template='checkpoint default',reasoning='checkpoint default',
        environment='fresh isolated home',tools=['read','edit'],writable='dist/timeline.js',
        transport='loopback only',settings='owner-verified checkpoint defaults')
    profile=dict(id=PILOT,mode='live',model=dict(id=inputs['model'],revision=inputs['revision']),
                 harness=dict(id='opencode',revision=inputs['version']),ready=False,
                 reason='requires verified operator, device, local qualification and fresh pilot grant')
    slot=dict(key='reference',repetition=1,profile=profile,inputs=inputs,exclusion=None,
              task=dict(id='repair-c',revision=inputs['fixture']),timeout_ms=1200000)
    return describe(dict(schema_version=1,mode='live',policy=policy(),slots=[slot],
         factor='configuration',dependent_settings=[],budget=2700,
         limits=dict(setup=300,qualification=360,warmup=180,timed=1200,grading=300,cleanup=120,report=240)))


def verify_pilot(plan,expected,observed):
    fresh=pilot_plan()
    check(digest(plan)==expected==fresh['plan_digest'],4)
    check(digest(observed)==digest(fresh['plan']['slots'][0]['inputs']),5)
