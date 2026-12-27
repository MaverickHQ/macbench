"""Reconcile the published matrix offline, independent of local campaign state."""
import csv
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import lite
from lite import HERE, r
from freeze_lite import verify_plan
from macbench.study import RUBRIC

def verify():
    verify_plan()
    cfg=json.loads((HERE/'experiment.json').read_text())
    r.require(r.sha(HERE/'extension.csv')==cfg['extension_sha256'],'Extension digest mismatch')
    data=list(lite.rows(snapshot=True))[:9]
    refs={(x['model'],x['slot']):x for x in lite.baseline.derive()['primary_a']}
    with (HERE/'extension.csv').open() as f:
        rows=list(csv.DictReader(f))
    r.require(len(rows)==18,'Expected 18 extension rows')
    for p in lite.campaigns():
        for t in p['tasks']:
            x=rows.pop(0)
            ref=refs[p['model'],t['slot']]
            r.require(x['plan_hash']==r.digest(p) and x['client']==p['harness']
                      and x['model']==p['model'] and x['slot']==t['slot']
                      and x['outcome'] in lite.TERMINAL and x['limit_s']==ref['limit_s'],'Unexpected task')
            if x['outcome']!='blocked':
                r.require(x['fixture_hash']==ref['fixture'] and x['prompt_hash']==ref['prompt'],'Task drift')
            if x['outcome']=='scored':
                r.require(x['slot']=='L2' and all(x[k] in ('0','1','2') for k in RUBRIC)
                          and sum(int(x[k]) for k in RUBRIC)==int(x['review_total']),'Grade mismatch')
            if x['model']=='glimmer' and x['client']=='codex':
                obs=cfg['extension_settings']['glimmer_codex_observed'][x['slot']]
                r.require((obs['requests'],obs['peak_input'],obs['total_output'])==
                          tuple(int(x[k]) for k in ('requests','peak_input','output_tokens')),'Telemetry drift')
            data.append(tuple(x[k] for k in ('client','repeat','model','slot','outcome','elapsed_s','review_total')))
    for name,web in [('results.csv',False),('status.html',True)]:
        r.require(lite.render(data,web,publication=web)==(HERE/name).read_text(),name+' differs from receipts')
    return data

if __name__=='__main__':
    print(lite.render(verify()),end='')
