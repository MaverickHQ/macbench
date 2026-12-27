"""Mac owner window. Imported only by the operator after independent review."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time

from .adapters import qualify_local
from .engine import Engine,CASCADE,PREFIX
from .grading import sealed_grade
from .protocol import check,digest
from .repair import original,regressed,stage,verify_scope,fingerprint,CLEAN,BROKEN,FIXTURES,MODULE
from .resources import host_read,query
from .store import sha
from .transport import TRAFFIC,opencode_environment,sandbox,stop,tool_session


def identity():
    pid=query('/usr/sbin/lsof','-nP','-t','-iTCP:8000','-sTCP:LISTEN')
    if not pid.isascii() or not pid.isdigit() or int(pid)<1:
        raise RuntimeError('expected one oMLX listener on port 8000')
    # IORegistry also contains serial numbers. Never persist its output.
    registry=query('/usr/sbin/ioreg','-rd1','-c','IOPlatformExpertDevice')
    values=re.findall(r'^\s*"IOPlatformUUID"\s*=\s*"([^"]*)"\s*$',registry,re.MULTILINE)
    if (len(values)!=1 or not re.fullmatch(r'[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}',values[0])
            or not int(values[0].replace('-',''),16)):
        raise RuntimeError('missing, invalid or ambiguous IOPlatformUUID')
    host=digest([values[0].lower(),os.getuid()])
    start=query('/bin/ps','-p',pid,'-o','lstart=')
    if not start or len(start.splitlines())!=1:
        raise RuntimeError('unverified oMLX process start time')
    return host,digest([host,pid,start])


class MacDevice:
    def __init__(self,lab,folder,inputs):
        self.inputs=inputs
        self.folder=folder
        self.exe=(lab/'.opencode/bin/opencode').resolve()
        self.node=Path(shutil.which('node') or '/missing').resolve()
        self.lab=lab
        self.engine=Engine(folder)
        self.owner=None
        self.calls=[]
        self.requests=0
        self.children=[]
        self.inflight=False
        self.transport_failed=False
        self.watcher=None
        self.closing=False
        self.allowed=lambda:False
        self.confirmed=False

    def validate(self):
        check(sha(self.exe.read_bytes())==self.inputs['binary'],5,'client-contract')
        config=Path.home()/'.omlx/models/mlx-community'/CASCADE/'.cache/huggingface/download/config.json.metadata'
        check(config.read_text().splitlines()[0].strip()==self.inputs['revision'],5)
        check(sha((FIXTURES/'repair.txt').read_bytes())==self.inputs['prompt'],5)
        check(sha((FIXTURES/'check-repair.mjs').read_bytes())==self.inputs['grader'],5)
        base=original(self.lab/'atlas-v1')
        self.broken=regressed(base)
        check(fingerprint(base)==CLEAN and fingerprint(self.broken)==BROKEN,5)
        self.engine.available()
        self.base=self.engine.idle([])['total_requests']
        self.host,self.session=identity()

    def watcher_ready(self):
        if not self.watcher or self.watcher.poll() is not None:
            return False
        with self.jobs.transaction() as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='watcher_beat'").fetchone():
                return False
            row=db.execute('SELECT at FROM watcher_beat WHERE cid=?',(self.cid,)).fetchone()
            return bool(row and 0<=(datetime.now(timezone.utc)-datetime.fromisoformat(row[0])).total_seconds()<20)

    def read(self,timeout):
        until=time.monotonic()+timeout
        for _ in range(3):
            with TRAFFIC:
                count,busy=self.requests,self.inflight
            left=until-time.monotonic()
            check(left>0,5,'traffic-uncertain')
            info=self.engine.status(left)
            with TRAFFIC:
                if (count,busy)==(self.requests,self.inflight):
                    break
        else:
            check(False,5,'traffic-uncertain')
        check(time.monotonic()<until,5,'traffic-uncertain')
        diff=info['total_requests']-self.base
        active=info['active_requests']+info['waiting_requests']
        # An issued request may still be travelling to the server.
        accounted=diff==count and active<=int(busy)
        pending=busy and count>0 and diff==count-1 and active==0
        foreign=int(not (accounted or pending))
        host,session=identity()
        s=dict(active=info['active_requests'],queued=info['waiting_requests'],loading=info['models_loading'],
               resident=info['model_memory_used'],models=info['loaded_models'],foreign=foreign,
               owner=self.owner,fresh=True,session=session,host=host,runtime='omlx')
        if self.closing:
            return s
        data=host_read(lambda:info)
        available=int(query('/usr/sbin/sysctl','-n','hw.memsize'))-data['memory']
        return dict(s,permission=True,exclusive=not foreign,settings_match=True,local=not self.transport_failed,
                    watcher=self.watcher_ready(),ac=True,pressure=data['pressure'],memory=data['memory'],
                    swap=data['swap'],disk=shutil.disk_usage(self.folder).free,overhead=2**31,available=available)

    def load(self,token,timeout):
        self.owner=token
        reply=self.engine.request('POST',PREFIX+'load',min(timeout,180))
        return (reply.get('status')=='ok' and reply.get('model_id')==CASCADE
                and reply.get('message','').lower().startswith('loaded'))

    def stop_owned(self,timeout):
        self.closing=True
        for proc in self.children:
            stop(proc)

    def unload(self,model,timeout):
        check(model==CASCADE and not self.inflight,5)
        reply=self.engine.request('POST',PREFIX+'unload',min(15,timeout))
        return reply.get('status')=='ok' and reply.get('model_id')==model

    def confirm(self,timeout):
        check(timeout>30,5)
        self.closing=False
        try:
            state=self.read(4)
            self.confirmed=not state['models'] and state['resident']==0 and not state['foreign']
            return state
        finally:
            self.closing=True

    def qualify(self,poll):
        try:
            self.validate_binary()
        except (OSError,RuntimeError,subprocess.SubprocessError):
            check(False,5,'client-contract')
        work=self.folder/'probe'
        token=secrets.token_hex(10)
        stage({'answer.txt':b'pending','input.txt':token.encode()},work)
        event=tool_session(self,self.folder/'probe-home',work,
            'Read input.txt and replace pending in answer.txt with the exact contents of input.txt. No other changes.',
            300,poll,True)
        check(event['terminal']=='submitted',5,
              'deadline' if event['terminal']=='timeout' else 'client-exit')
        def exact(name,cause):
            path=work/name
            check(not path.is_symlink() and path.is_file() and path.stat().st_size==len(token)
                  and path.read_bytes()==token.encode(),5,cause)
        exact('input.txt','input-integrity')
        exact('answer.txt','probe-edit')
        check({p.name for p in work.iterdir()}=={'answer.txt','input.txt'},5,'probe-scope')
        pin=dict(client='opencode',path=str(self.exe),version=self.inputs['version'],
                 binary=self.inputs['binary'],model=CASCADE)
        result=qualify_local(pin,dict(pin,version=self.version,relay=self.relay,local=True,isolated=True,
                               writable=True,fallback=False,tools=['read','edit'],requests=self.calls))
        check(result=='pass',5,'client-contract')
        self.probes=len(self.calls)
        return True

    def validate_binary(self):
        check(sha(self.exe.read_bytes())==self.inputs['binary'],5,'client-contract')
        home=self.folder/'version'
        env=opencode_environment(home)
        args=sandbox(self.exe,home,home,home/'unused')+['--version']
        banner=subprocess.check_output(args,cwd=home,timeout=15,text=True,env=env).strip()
        expected=self.inputs['version']
        if banner not in (expected,'v'+expected,'opencode '+expected,'opencode v'+expected):
            raise RuntimeError('OpenCode did not report the pinned version')
        self.version=expected

    def attempt(self,ticket,poll):
        work=self.folder/'submission'
        self.work=work
        stage(self.broken,work)
        prompt=(FIXTURES/'repair.txt').read_text()
        check(sha(prompt.encode())==self.inputs['prompt'] and sha(self.exe.read_bytes())==self.inputs['binary'],5)
        # The archived repository's developer instructions are not the repair task.
        agent=work/'AGENTS.md'
        check('AGENTS.md' in self.broken,6)
        agent.write_text(prompt)
        event=tool_session(self,self.folder/'client-home',work,prompt,1200,poll)
        check(not agent.is_symlink() and agent.read_bytes()==prompt.encode(),6)
        agent.write_bytes(self.broken['AGENTS.md'])
        event.update(calls=len(self.calls)-self.probes,failed_calls=sum(c['errors'] for c in self.calls[self.probes:]))
        if not event['calls'] or event['failed_calls']:
            if event['terminal']!='timeout':
                event.update(terminal='infrastructure',handoff=None)
        return event

    def grade(self,event):
        submission=sha(verify_scope(self.broken,self.work))
        grade=sealed_grade(self.node,self.broken,self.work)
        return dict(event,submission=submission,grade=grade,isolated=True)
