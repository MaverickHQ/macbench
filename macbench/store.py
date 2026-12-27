"""Append-only slots. A reservation without a result is preserved across restarts."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from .profiles import resolve

OUTCOMES=('accepted','rejected','timeout','token-limit','execution-error','interrupted','infrastructure','ungraded','skipped','excluded')

def utc():
    return datetime.now(timezone.utc).isoformat()

def encode(value):
    return json.dumps(value,sort_keys=True,allow_nan=False,separators=(',',':')).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def once(path,record):
    payload=encode(record)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(encode(dict(payload=record,sha256=sha(payload))))
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(tmp,path)
    finally:
        tmp.unlink()

def checked(path):
    obj=json.loads(path.read_bytes())
    if not isinstance(obj,dict) or 'payload' not in obj or obj.get('sha256')!=sha(encode(obj['payload'])):
        raise ValueError('changed evidence '+path.name)
    return obj['payload']

class Store:
    def __init__(self,root):
        self.root=Path(root).resolve()

    def slot(self,batch,key):
        path=self.root
        for name in (batch,key):
            if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,79}',name):
                raise ValueError('invalid ID')
            path=path/name
            if path.is_symlink():
                raise ValueError('invalid evidence directory')
        return path

    def reserve(self,batch,key,order,profile,context):
        base=self.slot(batch,key)
        if base.exists():
            raise FileExistsError(key)
        profile=resolve(profile)
        if (type(order) is not int or order<1 or not context.get('machine')
                or not context.get('quantisation') or not isinstance(context.get('settings'),dict)
                or any(not re.fullmatch('[0-9a-f]{64}',context.get('hashes',{}).get(k,''))
                       for k in ('prompt','task','grader','adapter'))):
            raise ValueError('incomplete provenance')
        manifest=dict(batch=batch,trial=key,attempt=batch+'/'+key,order=order,
                      started=utc(),profile=profile,context=context)
        encode(manifest)
        base.mkdir(mode=0o700,parents=True,exist_ok=False)
        once(base/'manifest.json',manifest)

    def finish(self,batch,key,result):
        base=self.slot(batch,key)
        manifest=checked(base/'manifest.json')
        if result['outcome'] not in OUTCOMES:
            raise ValueError('unknown outcome')
        if result['outcome']=='accepted' and manifest['profile']['engine']['id']!='replay':
            raise ValueError('live submissions require independent owner review')
        row=dict(seconds=None,tokens=None,first_edit=None,tool_failures=None,resources=None,
                 claims=None,interventions=None)
        if set(result)-set(row)-{'outcome','reason'}:
            raise ValueError('unexpected result fields')
        row.update(result)
        once(base/'result.json',dict(row,ended=utc(),manifest=sha(encode(manifest))))

    def read(self,batch,key):
        base=self.slot(batch,key)
        manifest=checked(base/'manifest.json')
        if (manifest['batch'],manifest['trial'])!=(batch,key):
            raise ValueError('slot mismatch')
        if not (base/'result.json').exists():
            return dict(manifest,outcome='interrupted',ended=None,tokens=None)
        result=checked(base/'result.json')
        if result.pop('manifest')!=sha(encode(manifest)):
            raise ValueError('manifest mismatch')
        return dict(manifest,**result)
