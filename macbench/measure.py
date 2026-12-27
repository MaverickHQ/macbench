"""Evidence from a single slot. A missing observation is never an observed zero."""
import json
import math
from .protocol import check,digest
from .proof import FIELDS


def count(n):
    return type(n) is int and 0<=n<2**53


class Usage:
    """Bound memory and discard response content, retaining only explicit counters."""
    def __init__(self):
        self.buf=b''
        self.samples=set()
        self.invalid=False

    def feed(self,chunk):
        if self.invalid:
            return
        parts=(self.buf+chunk).split(b'\n')
        self.buf=parts.pop()
        for part in parts:
            self.line(part)
        if len(self.buf)>65536:
            self.invalid=True
            self.buf=b''

    def line(self,part):
        part=part.strip()
        if part.startswith(b'data:'):
            part=part[5:].strip()
        if not part.startswith(b'{'):
            return
        try:
            usage=json.loads(part).get('usage')
            if usage is None:
                return
            p=usage.get('prompt_tokens')
            r=usage.get('prompt_tokens_details',{}).get('cached_tokens')
            n=usage.get('completion_tokens')
            self.samples.add(tuple(v if count(v) else None for v in (p,r,n)))
            if len(self.samples)>1:
                self.invalid=True
        except (AttributeError,ValueError,TypeError,RecursionError):
            self.invalid=True

    def finish(self):
        self.line(self.buf)
        self.buf=b''
        if self.invalid or len(self.samples)!=1:
            return (None,None,None)
        return next(iter(self.samples))


def cache(residency,policy,samples):
    valid=bool(samples) and all(count(p) and p>0 and count(r) and r<=p for p,r in samples)
    prompt=sum(p for p,r in samples) if samples and all(count(p) and p for p,r in samples) else None
    reused=sum(r for p,r in samples) if valid else None
    return dict(residency=residency,requested=policy,prompt_tokens=prompt,reused_tokens=reused,
                observed='unknown' if not valid else 'reused' if reused else 'cold',
                provenance='relay usage' if valid else 'unverified')


def snapshot(run,plan,event,outcome):
    slot,=plan['slots']
    inputs=slot['inputs']
    info=cache(event.get('residency'),inputs.get('cache'),event.get('reuse') or [])
    controls={k:inputs.get(k) for k in ('conversion','prompt','grader','reasoning','template',
                                        'environment','settings','transport','engine','cache')}
    for key,fields in [('model',('model','revision')),('harness',('harness','version','binary')),
                       ('permissions',('tools','writable'))]:
        controls[key]=digest([inputs[k] for k in fields]) if all(inputs.get(k) for k in fields) else None
    controls.update(task=slot['task'],deadline=slot['timeout_ms'],policy=plan['policy'],
                    residency=info['residency'],reuse=info['observed'])
    metrics={k:event.get(k) for k in FIELDS[4:]}
    graded=int(outcome in ('accepted','rejected'))
    metrics.update(planned=1,started=int(event['started']),graded=graded,skipped=int(not event['started']),
                   excluded=0,accepted=int(outcome=='accepted'),prompt_tokens=info['prompt_tokens'],
                   reused_tokens=info['reused_tokens'])
    return dict(run=run,controls=controls,cache=info,metrics=metrics,outcome=outcome,
                cleanup=event.get('cleanup'),source=digest([run,plan,event]))


def known(value):
    if isinstance(value,dict):
        return bool(value) and all(known(v) for v in value.values())
    return value not in (None,'','unknown','unverified')


def compare(current,base=None,pin=None,factor=None):
    result=dict(status='no verified baseline',mismatches=[],delta={},baseline_digest=pin,
                source=current['source'],factor=factor)
    if base is None:
        return result
    check(digest(base)==pin and base['run']!=current['run'] and
          base['source']!=current['source'] and factor in current['controls'],6)
    a,b=base['controls'],current['controls']
    mismatch=sorted(k for k in set(a)|set(b) if not known(a.get(k)) or not known(b.get(k))
                    or (a[k]!=b[k])!=(k==factor))
    if any(s['cleanup']!='verified' for s in (base,current)):
        mismatch.append('cleanup')
    if mismatch:
        return dict(result,status='unmatched',mismatches=mismatch)
    left,right=base['metrics'],current['metrics']
    delta={}
    for k,v in right.items():
        pair=(v,left.get(k))
        valid=all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in pair)
        if k=='accepted' and not (left['graded'] and right['graded']):
            valid=False
        delta[k]=v-left[k] if valid else None
    return dict(result,status='matched',delta=delta)


def observe(io,event,samples):
    calls=getattr(io,'calls',[])
    counts=[c.get('usage',(None,None,None)) for c in calls]
    event['reuse']=[[p,r] for p,r,_ in counts]
    event['residency']=getattr(io,'initial_residency',None)
    if calls:
        event['failed_calls']=sum(c['errors'] for c in calls)
        event['output_tokens']=sum(n for _,_,n in counts) if all(count(n) for _,_,n in counts) else None
    for key in ('memory','swap'):
        event['peak_'+key]=max((s[key] for s in samples if count(s.get(key))),default=None)


def projection(event):
    snap,comparison=event['measurement'],event['comparison']
    diag=event.get('diagnosis') or {}
    row=dict(snap['metrics'],**snap['cache'],outcome=snap['outcome'],cleanup=snap['cleanup'],
             shutdown=event['shutdown'],cause=diag.get('cause'),phase=diag.get('phase'),
             offset_ms=diag.get('offset_ms'),source=diag.get('source'),source_digest=snap['source'],
             comparison=comparison['status'],baseline_digest=comparison['baseline_digest'],
             factor=comparison['factor'],mismatches=', '.join(comparison['mismatches']))
    row.update({'delta_'+k:v for k,v in comparison['delta'].items()})
    return dict(sorted(row.items()))


def table(row,fmt):
    import csv
    import io
    keys=list(row)
    values=['unknown' if row[k] is None else str(row[k]) for k in keys]
    if fmt=='csv':
        buf=io.StringIO()
        csv.writer(buf,lineterminator='\n').writerows([keys,values])
        return buf.getvalue()
    return '| Measure | Value |\n| --- | --- |\n'+''.join(
        '| '+k+' | '+v+' |\n' for k,v in zip(keys,values))
