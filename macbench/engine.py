"""oMLX 0.8.8 loopback transport. No global unload, redirects or automatic POST retries."""
import http.client
import json
from pathlib import Path
import time
import uuid

CASCADE='Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit'
PREFIX='/v1/models/'+CASCADE+'/'

def transport():
    settings=json.loads((Path.home()/'.omlx/settings.json').read_text())
    port=int(settings['server'].get('port',8000))
    key=settings.get('auth',{}).get('api_key')
    def send(method,path,timeout):
        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout)
        try:
            conn.request(method,path,headers={'Authorization':'Bearer '+key} if key else {})
            response=conn.getresponse()
            if response.status!=200:
                raise RuntimeError('oMLX '+path+' HTTP '+str(response.status))
            return json.loads(response.read(4*1024*1024))
        finally:
            conn.close()
    return send

class Engine:
    def __init__(self,root,request=None,sleep=time.sleep):
        self.request=request or transport()
        self.lease=root/'cascade-owner.json'
        self.owner=uuid.uuid4().hex
        self.acquired=False
        self.pending=False
        self.boot=None
        self.sleep=sleep

    def status(self,timeout=4):
        info=self.request('GET','/api/status',timeout)
        if (info.get('status')!='ok' or info.get('version')!='0.8.8' or
                not isinstance(info.get('loaded_models'),list) or
                any(type(info.get(k)) is not int or info[k]<0 for k in
                    ('models_loading','active_requests','waiting_requests','total_requests','model_memory_used'))):
            raise RuntimeError('unverified oMLX status or version')
        boot=time.monotonic()-float(info['uptime_seconds'])
        if self.boot is None:
            self.boot=boot
        elif abs(self.boot-boot)>5:
            raise RuntimeError('oMLX session changed')
        return info

    def idle(self,expected):
        info=self.status()
        if (info['loaded_models']!=expected or
                any(info[k] for k in ('models_loading','active_requests','waiting_requests'))):
            raise RuntimeError('unexpected model residency or server activity')
        return info

    def available(self):
        if self.idle([])['model_memory_used']:
            raise RuntimeError('unaccounted model memory')
        models=self.request('GET','/v1/models',8)['data']
        if not any(m.get('id')==CASCADE and m.get('max_model_len')==1048576 for m in models):
            raise RuntimeError('expected Cascade checkpoint or context unavailable')
        if self.lease.exists():
            raise RuntimeError('unresolved lease. Inspect previous run before loading')

    def acquire(self):
        self.available()
        self.idle([])
        with self.lease.open('x') as f:
            json.dump(dict(owner=self.owner,model=CASCADE),f)
        result=self.request('POST',PREFIX+'load',180)
        if (result.get('status')!='ok' or result.get('model_id')!=CASCADE or
                not result.get('message','').lower().startswith('loaded')):
            raise RuntimeError('load ownership unclear. No automatic unload')
        self.acquired=True
        self.idle([CASCADE])

    def release(self,model,timeout=10):
        if (model!=CASCADE or not self.acquired or not self.lease.is_file() or
                json.loads(self.lease.read_text())!=dict(model=CASCADE,owner=self.owner)):
            raise RuntimeError('refusing to unload a model without an owned lease')
        if self.pending:
            raise RuntimeError('ambiguous unload. Refusing to repeat POST')
        before=self.status()
        if before['loaded_models']:
            self.idle([CASCADE])
            self.sleep(1)
            after=self.idle([CASCADE])
            if before['total_requests']!=after['total_requests']:
                raise RuntimeError('request activity during cleanup')
            self.pending=True
            reply=self.request('POST',PREFIX+'unload',timeout)
            if reply.get('status')!='ok' or reply.get('model_id')!=CASCADE:
                raise RuntimeError('unload not acknowledged')
            for _ in range(12):
                state=self.status()
                if not state['loaded_models']:
                    break
                if state['loaded_models']!=[CASCADE] or any(state[k] for k in
                        ('models_loading','waiting_requests','active_requests')):
                    raise RuntimeError('unexpected activity after unload')
                self.sleep(.5)
        if self.idle([])['model_memory_used']:
            raise RuntimeError('model memory retained after release')
        self.acquired=False
        self.lease.unlink()
        self.pending=False
