"""Read-only owner decision consumer. No provider, keys or grants are shipped."""
import base64
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile
import time
from .protocol import encode, identifier

SERVICE=Path('/Library/MacBench/owner')
ACTIONS=['load','qualify','warmup','attempt','grade','cleanup','notify']
HASHES=('source','wheel','evidence','plan','settings','binary','fixture')
LABELS=('host','session','window','home')
FIELDS=set(HASHES+LABELS+('purpose','start','expires','endpoint','task','model','client','actions'))


def scoped(s,now):
    return (isinstance(s,dict) and set(s)==FIELDS and
            all(isinstance(s[k],str) and re.fullmatch('[a-f0-9]{64}',s[k]) for k in HASHES) and
            all(isinstance(s[k],str) and s[k].strip() for k in LABELS) and
            s['model']=='Cascade' and s['client']=='opencode' and s['task']=='repair-c' and
            s['endpoint']=='http://127.0.0.1:8000' and ((s['purpose']=='pilot' and s['actions']==ACTIONS) or
            (s['purpose']=='verification' and s['actions']==['check'])) and type(s['start']) is type(s['expires']) is int and
            s['start']<=now<s['expires']<=s['start']+3600)


def unique(pairs):
    if len(dict(pairs))!=len(pairs):
        raise ValueError('duplicate decision field')
    return dict(pairs)


class OwnerReader:
    public=SERVICE/'owner.pub'

    def channel(self,request,timeout):
        # Fixed system location. Reject links, writable installations and unpinned peers.
        exe=SERVICE/'read-decision'
        for path in [*SERVICE.parents,SERVICE,exe,self.public]:
            meta=path.lstat()
            if (path.is_symlink() or meta.st_uid!=0 or meta.st_mode & 0o022
                    or os.access(path,os.W_OK) or
                    (path in (exe,self.public) and not stat.S_ISREG(meta.st_mode))):
                raise ValueError('untrusted installation')
        return subprocess.check_output([str(exe)],input=encode(request).encode(),cwd='/',
              env={'PATH':'/usr/bin:/bin'},stderr=subprocess.DEVNULL,timeout=timeout)

    def read(self,scope):
        deadline=time.monotonic()+2
        if not scoped(scope,int(time.time())):
            return None
        request=dict(scope=scope,nonce=secrets.token_hex(32),peer='macbench-owner-v1',
                     audience='macbench-live-03')
        try:
            raw=self.channel(request,deadline-time.monotonic())
            if len(raw)>65536 or time.monotonic()>=deadline:
                return None
            body,signature=json.loads(raw,object_pairs_hook=unique)
            if not isinstance(body,dict) or set(body)!=set(request)|{'granted','revoked','id','issued','until'}:
                return None
            if (any(encode(body[k])!=encode(v) for k,v in request.items()) or
                    body['granted'] is not True or body['revoked'] is not False or
                    not identifier(body['id']) or type(body['issued']) is not int or type(body['until']) is not int):
                return None
            with tempfile.TemporaryDirectory() as folder:
                sig=Path(folder)/'signature'
                sig.write_bytes(base64.b64decode(signature,validate=True))
                subprocess.run(['/usr/bin/openssl','dgst','-sha256','-verify',str(self.public),
                                '-signature',str(sig)],check=True,input=encode(body).encode(),
                    env={'PATH':'/usr/bin:/bin'},cwd='/',stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,timeout=deadline-time.monotonic())
            now=int(time.time())
            if (body['issued']<=now<body['until']<=body['issued']+15 and
                    time.monotonic()<deadline and scoped(scope,now)):
                return body['id']
        except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,RecursionError):
            pass
        return None


class Grant:
    """The endpoint ledger survives home changes. A lost acknowledgement stays spent."""
    def __init__(self,coordinator,scope,read=None):
        self.store=coordinator.store
        self.scope=json.loads(encode(scope))
        self.read=read or OwnerReader().read
        self.decision=None
        self.binding=encode(self.scope)

    def valid(self):
        return bool(self.decision and self.binding==encode(self.scope) and
                    scoped(self.scope,int(time.time())) and self.read(self.scope)==self.decision)

    def consume(self,request):
        from .protocol import check,digest
        check(identifier(request) and scoped(self.scope,int(time.time())) and self.scope['purpose']=='pilot',5)
        choice=self.read(self.scope)
        check(identifier(choice) and self.binding==encode(self.scope),5)
        with self.store.transaction(True) as db:
            db.execute('CREATE TABLE IF NOT EXISTS pilot_grants (window TEXT PRIMARY KEY, '
                       'decision TEXT UNIQUE, binding TEXT, request TEXT)')
            check(db.execute('INSERT OR IGNORE INTO pilot_grants VALUES(?,?,?,?)',
                  (self.scope['window'],choice,digest(self.scope),request)).rowcount==1,4)
        self.decision=choice
