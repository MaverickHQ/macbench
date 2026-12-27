"""Read-only historical certification and matched comparisons."""
import csv
import io
import zipfile
from .proof import sha,FIELDS
from .protocol import digest,check,Problem


def counts(rows):
    planned=[r for r in rows if r['included']=='True']
    return (len(planned),sum(r['outcome']!='skipped' for r in planned),
            sum(r['outcome']=='accepted' for r in planned),len(rows)-len(planned))


def historical(path):
    try:
        blob=path.read_bytes()
        check(sha(blob)=='8b1749fc98913cbeb19ed299058b3b3b5719fd2cf24e00af53227bc0de5b11f3',6)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            raw=archive.read('trials.csv')
        check(sha(raw)=='8943ae8f628ed39924046735b5f3d79f24c89e1f0395808048a61726284a4886',6)
        rows=[{k:r[k] for k in ('group','harness','included','outcome')}
              for r in csv.DictReader(io.StringIO(raw.decode()))]
        check(digest(rows)=='3dcbdc5ba37f6db92363f065969288bb24db9c121218ce3b792b3148905fdfd9',6)
        check(counts(rows)==(24,23,9,3),6)
        return dict(verified=True,counts=counts(rows),archive=sha(blob),member=sha(raw),semantic=digest(rows))
    except (OSError,Problem,ValueError,KeyError,zipfile.BadZipFile):
        return dict(verified=False)


def select(c,key,factor):
    plan=c['plan']
    check(factor in ('model','harness','configuration') and plan['factor']==factor)
    keys={x['key'] for x in plan['slots']}
    check(key or len(keys)==1)
    key=key or next(iter(keys))
    check(key in keys,3)
    result={}
    for item,trial in zip(plan['slots'],c['slots']):
        if item['key']!=key:
            continue
        profile=dict(item['profile'])
        provenance={k:profile.pop(k,None) for k in ('id','digest')}
        profile.pop('settings' if factor=='configuration' else factor,None)
        if 'settings' in profile:
            profile['settings']=dict(profile['settings'])
            for path in plan.get('dependent_settings',[]):
                profile['settings'].pop(path.split('.',1)[-1],None)
        controls=dict(profile=profile,task=item['task'],inputs=item['inputs'],limit=item['timeout_ms'],
                      mode=plan['mode'],policy=plan['policy'],dependent=plan.get('dependent_settings',[]))
        outcome=trial.get('outcome',trial.get('state'))
        result[item['task']['id'],item['repetition']]=dict(controls=controls,identity=provenance,
            outcome=outcome,reason=item['exclusion'] or trial.get('reason'),
            metrics={k:trial.get(k) for k in FIELDS[4:]})
    return key,result


def compare(a,b,left_key,right_key,factor):
    ka,left=select(a,left_key,factor)
    kb,right=select(b,right_key,factor)
    check(ka!=kb or a.get('id')!=b.get('id'))
    pairs=[]
    for key in sorted(set(left)|set(right)):
        l,r=left.get(key),right.get(key)
        reason='missing counterpart'
        delta={}
        if l and r:
            reason=l['reason'] or r['reason']
            mismatch=[k for k,v in l['controls'].items() if v!=r['controls'][k]]
            if not reason and mismatch:
                reason='mismatch '+', '.join(mismatch)
            if not reason and any(t['outcome'] not in ('accepted','rejected','timeout') for t in (l,r)):
                reason='incomplete or unverified'
            if not reason:
                delta={k:r['metrics'][k]-l['metrics'][k] if None not in
                       (l['metrics'][k],r['metrics'][k]) else None for k in FIELDS[4:]}
                delta['accepted']=int(r['outcome']=='accepted')-int(l['outcome']=='accepted')
        pairs.append(dict(task=key[0],repetition=key[1],base=l,candidate=r,reason=reason,delta=delta))
    return dict(pairs=pairs,planned=len(left)+len(right),matched=sum(not p['reason'] for p in pairs),
                ranking=None)
