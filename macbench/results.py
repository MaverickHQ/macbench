"""Strict scoring. Grade time and late diagnostics cannot change the handoff time."""
import math
import re
from .proof import FIELDS,render
from .protocol import check,digest


def independent(e):
    g=e.get('grade')
    if (not isinstance(g,dict) or e.get('isolated') is not True or
            not isinstance(e.get('submission'),str) or not re.fullmatch('[a-f0-9]{64}',e['submission'])
            or g.get('candidate')!=e['submission'] or not isinstance(g.get('checks'),dict)
            or set(g['checks'])!={'gangster','mcu'}):
        return None
    passed=True
    for name,count in [('gangster',935),('mcu',79)]:
        c=g['checks'][name]
        if (not isinstance(c,dict) or set(c)!={'checked','wrong'} or type(c['checked']) is not int
                or c['checked']!=count or type(c['wrong']) is not int or not 0<=c['wrong']<=count):
            return None
        passed=passed and c['wrong']==0
    return passed if g.get('passed') is passed else None


def classify(e):
    check(type(e.get('started')) is bool,6)
    stop=e.get('terminal')
    elapsed=e.get('elapsed')
    handoff=e.get('handoff')
    for t in (elapsed,handoff):
        check(t is None or type(t) in (int,float) and math.isfinite(t) and t>=0,6)
    grade=independent(e)
    if not e['started']:
        result='skipped'
    elif stop=='timeout' or (handoff if handoff is not None else elapsed or 0)>=1200:
        result='timeout'
    elif stop in ('interrupted','infrastructure'):
        result=stop
    elif (stop!='submitted' or handoff is None or elapsed is None or elapsed<handoff
          or grade is None):
        result='ungraded'
    else:
        result='accepted' if grade else 'rejected'
    unassisted=(result=='accepted' and e.get('coverage') is True and
                type(e.get('interventions')) is int and e['interventions']==0 and e.get('claims') is True)
    return dict(outcome=result,unassisted=unassisted,attempted=int(e['started']),planned=1)


def records(event):
    assessment=classify(event)
    row={k:event.get(k) for k in FIELDS[4:]}
    row.update(key='reference',repetition=1,outcome=assessment['outcome'],
               reason=None if assessment['unassisted'] else 'no-unassisted-claim')
    if 'measurement' in event:
        from .measure import projection,table
        evidence=projection(event)
        row['reason']=evidence['cause'] or row['reason']
        return dict(assessment,excluded=0,rows=[row],semantic=digest(evidence),evidence=evidence,
                    csv=table(evidence,'csv'),markdown=table(evidence,'markdown'))
    return dict(assessment,excluded=0,rows=[row],semantic=digest([row]),
                csv=render([row],'csv'),markdown=render([row],'markdown'))
