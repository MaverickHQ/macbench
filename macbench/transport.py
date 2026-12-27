"""Single-model loopback relay and constrained OpenCode child. No stored prompts or tokens."""
from contextlib import contextmanager,closing
from http.server import HTTPServer,BaseHTTPRequestHandler
import http.client
import json
import os
from pathlib import Path
import secrets
import select
import signal
import socket
import subprocess
import threading
import time

from .engine import CASCADE
from .measure import Usage
from .protocol import check
from .repair import MODULE
from .consent import unique

ROUTE='/v1/chat/completions'
# Only counters are protected. The relay must never wait on the status network call.
TRAFFIC=threading.Lock()


def payload(body):
    check(isinstance(body,dict) and body.get('model')==CASCADE,5,'model-id')
    check(isinstance(body.get('messages'),list),5,'relay-request')
    check(isinstance(body.get('tools',[]),list),5,'tool-policy')
    for tool in body.get('tools',[]):
        check(isinstance(tool,dict) and tool.get('type')=='function'
              and isinstance(tool.get('function'),dict)
              and tool['function'].get('name') in ('read','edit'),5,'tool-policy')
    return dict(body,store=False)


def client_config(port):
    return dict(model='omlx/'+CASCADE,providers=dict(omlx=dict(name='oMLX',
        package='@opencode/ai/providers/openai-compatible',env=['LAB_TOKEN'],
        settings=dict(baseURL='http://127.0.0.1:%d/v1'%port),models={CASCADE:dict(name=CASCADE)})),
        permissions=[dict(action='*',resource='*',effect='deny')]+[
            dict(action=k,resource='*',effect='allow') for k in ('read','edit')])


@contextmanager
def relay(device):
    secret=secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_POST(self):
            self.connection.settimeout(15)
            sent=owned=False
            record=dict(route=ROUTE if self.path==ROUTE else "invalid",http=0,errors=1,model=CASCADE)
            device.calls.append(record)
            try:
                check(self.path==ROUTE and self.headers.get('Authorization')=='Bearer '+secret,5,'relay-route')
                n=int(self.headers['Content-Length'])
                check(0<n<=8*1024*1024 and not self.headers.get('Transfer-Encoding'),5)
                data=payload(json.loads(self.rfile.read(n),object_pairs_hook=unique))
                check(device.allowed(),5,'permission')
                key=json.loads((Path.home()/'.omlx/settings.json').read_bytes()).get('auth',{}).get('api_key')
                headers={'Content-Type':'application/json'}
                if key:
                    headers['Authorization']='Bearer '+key
                with closing(http.client.HTTPConnection('127.0.0.1',8000,timeout=120)) as upstream:
                    with TRAFFIC:
                        check(not device.inflight,5,'overlap')
                        device.inflight=True
                        device.requests+=1
                        owned=True
                    upstream.request('POST',ROUTE,json.dumps(data).encode(),headers)
                    response=upstream.getresponse()
                    check(response.status==200,5,'relay-response')
                    record['http']=200
                    self.send_response(200)
                    self.send_header('Content-Type','text/event-stream' if data.get('stream') else 'application/json')
                    self.end_headers()
                    sent=True
                    usage=Usage()
                    while True:
                        chunk=response.read1(65536)
                        if not chunk:
                            break
                        usage.feed(chunk)
                        self.wfile.write(chunk)
                    record["usage"]=usage.finish()
                    record['errors']=0
            except Exception as exc:
                if hasattr(device,'note_failure'):
                    device.note_failure(getattr(exc,'message',None) or 'relay-request','relay')
                device.transport_failed=True
                if not sent:
                    self.send_error(502)
            finally:
                if owned:
                    with TRAFFIC:
                        device.inflight=False

    with HTTPServer(('127.0.0.1',0),Handler) as server:
        server.timeout=.25
        stop=threading.Event()
        def serve():
            while not stop.is_set():
                server.handle_request()
        thread=threading.Thread(target=serve,daemon=True)
        thread.start()
        try:
            yield server.server_port,secret
        finally:
            stop.set()
            thread.join(1)


PROFILE="""(version 1)(deny default)(import "system.sb")
(allow process-exec (literal (param "CLI")))
(allow process-fork sysctl-read)
(allow signal (target self))
(allow file-read* file-map-executable file-test-existence
  (subpath "/usr/lib")(subpath "/usr/share")(subpath "/System")(literal (param "CLI"))
  (subpath (param "WORK")))
(allow file-read* file-test-existence file-write* (subpath (param "HOME")))
(allow file-write* (literal (param "OUTPUT")))
"""


def sandbox(exe,home,work,output,port=None,listen=None):
    parents={p for path in [exe,home,work,output] for p in path.parents}
    meta=' '.join('(literal '+json.dumps(str(p))+')' for p in sorted(parents))
    policy=PROFILE+'(allow file-read-metadata file-test-existence '+meta+')'
    if port:
        policy+='(allow network-outbound (remote ip "localhost:%d"))'%port
    if listen:
        policy+='(allow network-bind network-inbound (local ip "localhost:%d"))'%listen
    args=['/usr/bin/sandbox-exec']
    for k,v in [('CLI',exe),('HOME',home),('WORK',work),('OUTPUT',output)]:
        args+=['-D',k+'='+str(v)]
    return args+['-p',policy,str(exe)]


def stop(proc):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=2)


def opencode_environment(home):
    """Use a fresh private home even for --version, which creates tmp/opencode."""
    home.mkdir(mode=0o700)
    scratch=home/'tmp'
    scratch.mkdir(mode=0o700)
    return dict(HOME=str(home),TMPDIR=str(scratch),PATH='/usr/bin:/bin',LANG='en_US.UTF-8',
                XDG_CONFIG_HOME=str(home/'.config'),XDG_DATA_HOME=str(home/'.local/share'),
                XDG_CACHE_HOME=str(home/'.cache'),XDG_STATE_HOME=str(home/'.local/state'),
                OPENCODE_DISABLE_AUTOUPDATE='true',OPENCODE_DISABLE_MODELS_FETCH='1',
                OPENCODE_DISABLE_PROJECT_CONFIG='1')


def tool_session(device,home,work,prompt,budget,poll,probe=False):
    env=opencode_environment(home)
    env['OPENCODE_PASSWORD']=secrets.token_urlsafe(32)
    output=work/('answer.txt' if probe else MODULE)
    original=output.read_bytes()
    server=client=None
    with relay(device) as (port,secret):
        device.relay="http://127.0.0.1:%d"%port
        env['LAB_TOKEN']=secret
        path=home/'.config/opencode/opencode.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(client_config(port)))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            listen=sock.getsockname()[1]
        url='http://127.0.0.1:'+str(listen)
        def spawn(args,**kw):
            p=subprocess.Popen(args,cwd=work,env=env,stderr=subprocess.DEVNULL,start_new_session=True,**kw)
            device.children.append(p)
            return p
        first=None
        start=time.monotonic()
        deadline=start+budget
        next_poll=start
        try:
            server=spawn(sandbox(device.exe,home,work,output,port,listen)+['serve','--stdio',
                    '--hostname','127.0.0.1','--port',str(listen)],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            while not select.select([server.stdout],[],[],.2)[0]:
                check(time.monotonic()-start<25,7,'deadline')
                if time.monotonic()>=next_poll:
                    poll()
                    next_poll=time.monotonic()+5
            ready=os.read(server.stdout.fileno(),4096).splitlines()
            check(ready and json.loads(ready[0]).get('url','').rstrip('/')==url,5,'client-exit')
            poll()
            client=spawn(sandbox(device.exe,home,work,output,listen)+[
                '--server',url,'run','--model','omlx/'+CASCADE,prompt],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
            while client.poll() is None and time.monotonic()<deadline:
                if time.monotonic()>=next_poll:
                    poll()
                    next_poll=time.monotonic()+5
                if first is None and not output.is_symlink() and output.stat().st_size<=4000000 and output.read_bytes()!=original:
                    first=time.monotonic()-start
                time.sleep(.1)
            elapsed=time.monotonic()-start
            reason='timeout' if elapsed>=budget else 'submitted' if client.returncode==0 else 'infrastructure'
            return dict(started=True,terminal=reason,elapsed=elapsed,first_edit=first,
                        handoff=elapsed if reason=='submitted' else None,
                        coverage=False,interventions=None,claims=None,usage_source=None)
        finally:
            stop(client)
            stop(server)
            if server:
                server.stdin.close()
                server.stdout.close()
