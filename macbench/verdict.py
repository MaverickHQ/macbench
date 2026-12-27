"""Independent scoring. Elapsed times exclude qualification, warm-up and grading."""
CAUSES = ('qualification','interrupted','timeout','response_exhaustion','transport',
          'model_rejection','execution','scope','isolation','grading','visual_review',
          'rejected','accepted')


def classify(trial):
    cause=trial.get('failure')
    if cause in CAUSES[:-2]:
        return cause
    limit=trial.get('limit_ms')
    elapsed=trial.get('handoff_ms')
    if (cause is not None or type(limit) is not int or limit<=0 or
            type(elapsed) not in (int,float) or not elapsed>=0):
        return 'unverified'
    return 'submitted' if elapsed<limit else 'timeout'


def verdict(trial,grades,interventions):
    status=classify(trial)
    if status!='submitted':
        return status
    if not trial.get('submission') or not trial.get('attempt_id') or type(trial.get('visual')) is not bool:
        return 'grading'
    required=['scope','isolation','functional','regression','claims']
    if trial['visual']:
        required.append('owner')
    for name in required:
        grade=grades.get(name)
        if not isinstance(grade,dict) or any(grade.get(k)!=trial[k] for k in ('submission','attempt_id')):
            return 'visual_review' if name=='owner' else 'grading'
        if type(grade.get('passed')) is not bool:
            return 'grading'
        if not grade['passed']:
            return name if name in ('scope','isolation') else 'rejected'
    if (not isinstance(interventions,dict) or interventions.get('attempt_id')!=trial['attempt_id']
            or interventions.get('continuous') is not True or not isinstance(interventions.get('events'),list)):
        return 'unverified'
    return 'assisted' if interventions['events'] else 'accepted'


def run_fixture(profile,attempt):
    """A recorded structured answer has no external process or interactive input."""
    import time
    from .adapters import Adapter
    from .sample import grade
    from .protocol import digest,now
    start=time.monotonic_ns()
    response=Adapter(profile).execute()
    elapsed=time.monotonic_ns()-start
    identity=dict(attempt_id=attempt,submission=digest(response))
    trial=dict(identity,limit_ms=profile['timeout']*1000,handoff_ms=elapsed/1_000_000,visual=False)
    checks=dict(scope=set(response)=={'solution'},isolation=profile['engine']['id']=='replay',
                functional=grade(response['solution']),regression=sorted(response['solution'])==[1,2,3],
                claims=len(response['solution'])==3)
    grades={k:dict(identity,passed=v) for k,v in checks.items()}
    log=dict(attempt_id=attempt,continuous=True,events=[])
    return dict(trial=trial,grades=grades,observation=log,ended=now(),
                outcome=verdict(trial,grades,log),elapsed=elapsed/1_000_000_000,interventions=0)
