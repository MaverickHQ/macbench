"""Application read services for journal evidence."""
from pathlib import Path
from .protocol import Problem, check, digest
from .proof import FIELDS,render


def verified_rows(j,c,diagnostic=False):
    rows=[]
    valid=digest(c['plan'])==c['plan_digest']
    if c['plan'].get('mode')=='live' and 'observation' in c:
        try:
            from .results import records
            event=c['observation']
            summary=records(event)
            if 'measurement' in event:
                from .measure import snapshot
                raw={k:v for k,v in event.items() if k not in ('measurement','comparison')}
                valid=valid and snapshot(c['id'],c['plan'],raw,summary['outcome'])==event['measurement']
                valid=valid and event.get('cleanup')==c['cleanup']
            valid=valid and summary==c.get('report') and c.get('cleanup')=='verified'
            valid=valid and len(c['slots'])==1 and all(c['slots'][0].get(k)==v
                            for k,v in summary['rows'][0].items())
        except (ImportError,TypeError,ValueError,Problem):
            valid=False
    for slot in c['slots']:
        row={k:slot.get(k) for k in FIELDS}
        row['outcome']=slot.get('outcome',slot['state'])
        if slot['state']=='graded':
            try:
                copy=dict(slot)
                j.attach(c,copy)
                check(copy==slot,6)
            except Problem:
                valid=False
                row['outcome']='unverified'
                row['reason']='source missing or changed'
        rows.append(row)
    check(valid or diagnostic,6)
    return rows,valid


def report(j,a):
    check(not a.diagnostic or a.out)
    c=j.read(a.campaign)
    rows,valid=verified_rows(j,c,a.diagnostic)
    data=dict(rows=rows,verified=valid,diagnostic=a.diagnostic,semantic=digest(rows),
              planned=len(rows),attempted=sum('attempt_id' in s for s in c['slots']),
              accepted=sum(r['outcome']=='accepted' for r in rows))
    text=render(rows,a.format or 'markdown')
    if 'measurement' in c.get('observation',{}):
        from .results import records
        detail=records(c['observation'])
        data.update(evidence=detail['evidence'],attempted=detail['attempted'],semantic=detail['semantic'])
        text=detail[a.format or 'markdown']
    if a.diagnostic:
        text=('DIAGNOSTIC · '+('verified' if valid else 'unverified')+'\n')+text
    if a.out:
        dest=Path(a.out)
        check(not dest.exists() and not dest.is_symlink(),4)
        try:
            with dest.open('x',encoding='utf8') as f:
                f.write(text)
        except FileExistsError:
            raise Problem(4)
        except OSError:
            raise Problem(3)
        data['written']=True
    elif not getattr(a,'json',False):
        print(text,end='')
        return
    from .cli import envelope
    return envelope('report',c['state'],data,'macbench status',c['id'])
