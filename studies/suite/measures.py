"""Derived measures for the fixed publication. No operator state or inference."""
from decimal import Decimal
import statistics


def elapsed(rows):
    for slot, success in [('L2', 'scored'), ('L3', 'accepted')]:
        starts = [r for r in rows if r[3] == slot and r[4] != 'blocked']
        total = sum(Decimal(str(r[5])) for r in starts)
        returned = sum(Decimal(str(r[5])) for r in starts if r[4] == success)
        yield slot, len(starts), total, returned, total-returned


def direct(probes):
    for size in sorted({int(r['context']) for r in probes if r['model'] == 'glimmer'}):
        times = []
        for condition in ('cold','warm'):
            group = [r for r in probes if r['model']=='glimmer' and int(r['context'])==size
                     and r['condition']==condition]
            if len(group)!=3 or any(r['status']!='passed' for r in group):
                raise ValueError('Expected three exact passes for this condition')
            times.append(statistics.median(float(r['elapsed_s']) for r in group))
        yield size, *times


if __name__=='__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import published
    import baseline
    times = list(elapsed(published.verify()))
    print('Task,starts,elapsed_s,delivered_s,other_s')
    for row in times:
        print(*row, sep=',')
    print('Share without graded review or accepted repair',
          format(sum(t[4] for t in times)/sum(t[2] for t in times),'.1%'))
    print('Glimmer positions,cold median s,warm median s')
    for row in direct(baseline.derive()['direct_b']):
        print(*row, sep=',')
