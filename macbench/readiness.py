"""Offline planning. No authority reader, model client or resident process."""
PAIRS=(('Qwen','OpenCode'),('Dory','OpenCode'),('Meta Glimmer 1.5','OpenCode'),('Qwen','Qwen Code'))
ACTIONS={
    'declined':'Leave the request unused. Prepare a new review only when needed.',
    'partial':'Incomplete confirmation. Review the full request in owner Terminal.',
    'expired':'Request a new window after checking the clock.',
    'revoked':'Stop and review the revocation with the owner.',
    'changed':'Repeat source and host checks before a new review.',
    'spent':'Inspect the previous receipt and lease, never retry this window.',
    'unverifiable':'Check the verifier and its evidence with the owner.'
}


def guidance(state):
    return ACTIONS.get(state,ACTIONS['unverifiable'])


def readiness(profiles=None,host=None):
    return dict(scope='offline planning only',estimate='under 1 minute for local review checks',
                model_calls=0,may_launch=False,resident_limit=1,
                blockers=['candidate evidence','host checks','owner review','one-use grant','physical start'],
                pairings=matrix(profiles,host))


def matrix(profiles=None,host=None):
    import re
    from .protocol import check
    if profiles is None:
        profiles=[{} for _ in PAIRS]
    if host is None:
        host={}
    check(isinstance(host,dict) and isinstance(profiles,list) and len(profiles)==len(PAIRS)
          and all(isinstance(p,dict) for p in profiles))
    def positive(v):
        return type(v) is int and v>0
    shared=[key for key in ('ac','idle','isolated','cleanup') if host.get(key) is not True]
    if host.get('pressure')!='normal':
        shared.append('pressure')
    if not positive(host.get('disk')) or host['disk']<10*2**30:
        shared.append('disk')
    rows=[]
    for i,((model,harness),profile) in enumerate(zip(PAIRS,profiles)):
        reasons=shared.copy()
        if (profile.get('model'),profile.get('harness'))!=(model,harness):
            reasons.append('pair identity')
        for key in ('checkpoint','revision','licence','conversion','version'):
            v=profile.get(key)
            if not isinstance(v,str) or v.strip().lower() in ('','unknown','unverified','pending'):
                reasons.append(key)
        if profile.get('supported') is not True:
            reasons.append('support')
        if not re.fullmatch('[0-9a-f]{64}',str(profile.get('controls'))):
            reasons.append('control digest')
        for key in ('context','required','weights','overhead'):
            if not positive(profile.get(key)):
                reasons.append(key)
        if 'context' not in reasons and 'required' not in reasons and profile['context']<profile['required']:
            reasons.append('insufficient context')
        if (not positive(host.get('available')) or 'weights' in reasons or 'overhead' in reasons
                or host['available']<profile['weights']+max(profile['overhead'],2**30)):
            reasons.append('memory')
        if i:
            same=('controls','required')
            same+=('checkpoint','revision','licence','conversion','weights','context') if i==3 else ('version',)
            if any(profiles[0].get(k)!=profile.get(k) for k in same) or not rows[0]['eligible']:
                reasons.append('common reference')
        rows.append(dict(model=model,harness=harness,eligible=not reasons,reasons=reasons))
    return rows
