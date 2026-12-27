"""Rebuild the published aggregate tables with Python 3.9 or later."""
import csv
import hashlib
import io
import json
import math
from pathlib import Path

GROUPS=('duration','Astropy','P08E','P08F','P08G','Test C')
CLIENTS=('Claude Code','Codex','OpenCode')
COUNTS=('planned','started','accepted','skipped','excluded')
TIMES=('median','minimum','maximum')
PILOT=('planned','attempted','graded','skipped')
FILES=('README.md','article.md','replay.py','summary.json','report.md','report.csv')


def require(ok):
    if not ok:
        raise ValueError('Unexpected or changed study input')


def validate(doc):
    require(set(doc)=={'groups','duration','pilot'})
    require(set(doc['groups'])==set(GROUPS) and set(doc['duration'])==set(CLIENTS))
    for name,row in doc['groups'].items():
        require(set(row)==set(COUNTS) and all(type(v) is int and v>=0 for v in row.values()))
        require(row['planned']==row['started']+row['skipped'] and row['accepted']<=row['started'])
        require(row['planned']==(9 if name=='duration' else 3))
    for row in doc['duration'].values():
        require(set(row)==set(TIMES) and all(type(v) in (int,float) and math.isfinite(v)
                                           and 0<v<900 for v in row.values()))
        require(row['minimum']<=row['median']<=row['maximum'])
    require(doc['pilot']==dict(planned=1,attempted=0,graded=0,skipped=1)
            and all(type(v) is int for v in doc['pilot'].values()))
    total=[sum(r[k] for r in doc['groups'].values()) for k in COUNTS]
    require(total==[24,23,9,1,3])
    return total


def reports(doc):
    total=validate(doc)
    counts=[[name,*[doc['groups'][name][k] for k in COUNTS]] for name in GROUPS]
    counts.append(['Total',*total])
    times=[[name,*[format(doc['duration'][name][k],'.2f') for k in TIMES]] for name in CLIENTS]
    pilot=doc['pilot']
    def table(header,rows):
        return ''.join('| '+' | '.join(map(str,r))+' |\n' for r in [header,['---']*len(header),*rows])
    md='# MacBench · Cascade study\n\n'
    md+=f'{total[0]+total[-1]} archived entries. P08E, P08F and P08G are the Watchlist rounds in order.\n\n'
    md+=table(['Group','Planned','Started','Passed on time','Skipped','Excluded'],counts)
    md+='\n## Duration utility · seconds\n\n'+table(['Client','Median','Minimum','Maximum'],times)
    md+='\n## Separate unscored pilot\n\n'+', '.join(f'{pilot[k]} {k}' for k in PILOT)+'.\n'
    buf=io.StringIO()
    writer=csv.writer(buf,lineterminator='\n')
    writer.writerow(['scope','name',*COUNTS,'graded',*TIMES])
    for row in counts:
        writer.writerow(['study',*row,'','','',''])
    for name,*values in times:
        writer.writerow(['duration_seconds',name,'','','','','','',*values])
    writer.writerow(['pilot','unscored',pilot['planned'],pilot['attempted'],'',pilot['skipped'],'',
                     pilot['graded'],'','',''])
    return {'report.md':md.encode(),'report.csv':buf.getvalue().encode()}


def manifest(files):
    return ''.join(hashlib.sha256(files[n]).hexdigest()+'  '+n+'\n' for n in FILES).encode()


def replay(root):
    names=set(FILES)|{'SHA256SUMS'}
    require({p.name for p in root.iterdir()}<=names|{'out'})
    require(all((root/n).is_file() and not (root/n).is_symlink() for n in names))
    files={n:(root/n).read_bytes() for n in names}
    require(manifest(files)==files['SHA256SUMS'])
    expected=reports(json.loads(files['summary.json']))
    require(all(files[n]==v for n,v in expected.items()))
    out=root/'out'
    require(not out.is_symlink())
    out.mkdir(exist_ok=True)
    require({p.name for p in out.iterdir()}<=set(expected))
    for n,v in expected.items():
        path=out/n
        if path.exists():
            require(not path.is_symlink() and path.is_file() and path.read_bytes()==v)
        else:
            with path.open('xb') as f:
                f.write(v)
    print(expected['report.md'].decode())


if __name__=='__main__':
    replay(Path(__file__).resolve().parent)
