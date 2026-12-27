"""Adapter contract. Inference is injected only by an authorised controller."""
from .profiles import LIMITS, resolve

def native_profile(agent,task,model,revision,engine,client,source,grader):
    fields={'model':(model,revision),'engine':('omlx',engine),
            'harness':(agent,client),'task':(task,source),'grader':(task+'-check',grader)}
    return resolve(dict(schema=1,timeout=LIMITS[task],**{
        k:dict(id=name,revision=rev,capabilities=['tools','local'])
        for k,(name,rev) in fields.items()}))

class Adapter:
    def __init__(self,definition):
        self.profile=resolve(definition)

    def prepare(self,observed):
        p=self.profile
        if observed.get('model')!=p['model']['id']:
            raise ValueError('model mismatch')
        for key in ('model','engine','harness','task','grader'):
            if observed.get(key+'_revision')!=p[key]['revision']:
                raise ValueError('revision drift in '+key)

    def execute(self,runner=None,observed=None):
        p=resolve(self.profile)
        if p['engine']['id']=='replay':
            return {'solution':[2,1,3] if p['model']['id']=='sample-good' else [1,2,3]}
        if runner is None:
            raise RuntimeError('native controller required')
        self.prepare(observed or {})
        return self.collect(runner(p))

    def collect(self,record):
        p=self.profile
        expected=dict(agent=p['harness']['id'],model=p['model']['id'],
                      revision=p['model']['revision'],timeout=p['timeout'])
        if p['task']['id']=='watchlist':
            expected.update(task='atlas-watchlist',batch='P08G')
        else:
            expected.update(task='atlas-repair',batch='P09')
        if any(record.get(k)!=v for k,v in expected.items()):
            raise ValueError('wrong trial identity')
        version=record.get('version','').split()
        if p['harness']['revision'] not in version:
            raise ValueError('client drift')
        status={'timeout':'timeout','fail':'rejected','review':'ungraded',
                'awaiting_grade':'ungraded','interrupted':'interrupted',
                'token-limit':'token-limit','error':'infrastructure'}.get(record.get('status'))
        if status is None:
            raise ValueError('nonterminal result')
        result=dict(outcome=status,seconds=record.get('elapsed'),tokens=record.get('output'))
        if status=='token-limit':
            result['reason']='max_output_tokens'
        if record['status']=='review':
            result['reason']='visual-review'
        if (p['task']['id']=='watchlist' and status=='infrastructure' and
                record.get('note')=='Unexpected model ID. Check provider configuration.'):
            result['reason']='local-model-id-rejection'
        return result

ROUTES={'claude':('2.1.358','/v1/messages'),'codex':('0.180.0','/v1/responses'),
        'opencode':('2.6.6','/v1/chat/completions')}


def qualify_local(pin,observed):
    """Compare independent supervisor observations against the client contract."""
    import hashlib
    import os
    from pathlib import Path
    from urllib.parse import urlsplit
    client=pin.get('client')
    def deny(reason):
        return str(client)+': '+reason
    if client not in ROUTES:
        return deny('unsupported client')
    try:
        version,route=ROUTES[client]
        if observed['client']!=client or pin['version']!=version or observed['version']!=version:
            return deny('unsupported version')
        exe=Path(pin['path'])
        if exe.resolve()!=exe or not exe.is_file() or not os.access(exe,os.X_OK) or observed['path']!=str(exe):
            return deny('executable changed')
        h=hashlib.sha256()
        with exe.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):
                h.update(block)
        if h.hexdigest()!=pin['binary'] or observed['binary']!=pin['binary']:
            return deny('binary changed')
        if not pin['model'] or observed['model']!=pin['model']:
            return deny('unexpected model ID')
        if observed['isolated'] is not True or observed['writable'] is not True:
            return deny('workspace isolation')
        if sorted(observed['tools'])!=['edit','read']:
            return deny('tool contract')
        relay=urlsplit(observed['relay'])
        if (not relay.port or observed['relay']!='http://127.0.0.1:'+str(relay.port)
                or observed['local'] is not True or observed['fallback'] is not False):
            return deny('unverified local transport')
        if not isinstance(observed['requests'],list) or not observed['requests']:
            return deny('missing relay proof')
        for req in observed['requests']:
            if req['model']!=pin['model']:
                return deny('unexpected model ID')
            if req['route']!=route or req['http']!=200 or req['errors']!=0:
                return deny('failed transport')
    except (ValueError,KeyError,TypeError,OSError,AttributeError):
        return deny('incomplete qualification evidence')
    return 'pass'
