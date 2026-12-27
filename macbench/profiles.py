"""Versioned offline contract. A profile selects registered code, never a command."""
import json
import re
from pathlib import Path

PARTS=('model','engine','harness','task','grader')
CLIENTS=('claude','codex','opencode')
LIMITS={'watchlist':1800,'repair':1200}
TAG=re.compile(r'[A-Za-z0-9][A-Za-z0-9._+/-]{0,159}')

def resolve(spec):
    if not isinstance(spec,dict) or set(spec)!=set(PARTS)|{'schema','timeout'}:
        raise ValueError('invalid experiment fields')
    if type(spec['schema']) is not int or spec['schema']!=1 or type(spec['timeout']) is not int:
        raise ValueError('invalid schema or timeout')
    for field in PARTS:
        obj=spec[field]
        if not isinstance(obj,dict) or set(obj)!={'id','revision','capabilities'}:
            raise ValueError('missing or unknown fields in '+field)
        for key in ('id','revision'):
            if not isinstance(obj[key],str) or not TAG.fullmatch(obj[key]) or obj[key] in ('unknown','latest'):
                raise ValueError('invalid '+field+' '+key)
        caps=obj['capabilities']
        if not isinstance(caps,list) or not caps or any(not isinstance(c,str) or not TAG.fullmatch(c) for c in caps):
            raise ValueError('invalid capabilities for '+field)
    model,engine,client,task,grader=[spec[k]['id'] for k in PARTS]
    if engine=='replay':
        if (client,task,grader)!=('fixture','order','order-check') or model not in ('sample-good','sample-broken'):
            raise ValueError('unsupported replay')
        if any(spec[k]['revision']!='1' for k in PARTS):
            raise ValueError('unsupported replay revision')
        limit,required=30,{'structured'}
    elif engine=='omlx' and client in CLIENTS and task in LIMITS and grader==task+'-check':
        limit,required=LIMITS[task],{'tools','local'}
    else:
        raise ValueError('unsupported combination')
    if spec['timeout']!=limit or set(spec['task']['capabilities'])!=required:
        raise ValueError('task contract drift')
    for key in PARTS:
        if not required.issubset(spec[key]['capabilities']):
            raise ValueError('incompatible '+key)
    return json.loads(json.dumps(spec))

def load(path):
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):
            raise ValueError('duplicate field')
        return dict(pairs)
    return resolve(json.loads(Path(path).read_text(),object_pairs_hook=unique))
