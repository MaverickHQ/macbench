"""Exclusive local execution and outcome classification."""
from contextlib import contextmanager
import fcntl
import os
import signal
import subprocess
import time
from .store import OUTCOMES

@contextmanager
def exclusive(root):
    root.mkdir(parents=True,exist_ok=True)
    with (root/'.run.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def bounded(argv,cwd,seconds):
    """Trusted fixture or controller commands only. Native clients own their deadlines."""
    if seconds<=0:
        raise ValueError('no time left')
    with subprocess.Popen(argv,cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,start_new_session=True) as p:
        try:
            code=p.wait(timeout=seconds)
        finally:
            if p.poll() is None:
                try:
                    os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait(timeout=5)
        if code:
            raise RuntimeError('controller failed')
    return code

def execute(invoke,limit,grade=None,clock=time.monotonic):
    start=clock()
    try:
        raw=invoke()
    except subprocess.TimeoutExpired:
        return dict(outcome='timeout',seconds=clock()-start)
    except Exception as exc:
        return dict(outcome='infrastructure',seconds=clock()-start,reason=type(exc).__name__)
    elapsed=clock()-start
    if elapsed>=limit:
        return dict(outcome='timeout',seconds=elapsed)
    if grade is None:
        if not isinstance(raw,dict) or raw.get('outcome') not in OUTCOMES:
            return dict(outcome='infrastructure',seconds=elapsed,reason='invalid result')
        return raw
    try:
        passed=grade(raw)
        if type(passed) is not bool:
            raise ValueError('missing verdict')
    except Exception as exc:
        return dict(outcome='ungraded',seconds=elapsed,reason=type(exc).__name__)
    return dict(outcome='accepted' if passed else 'rejected',seconds=elapsed)

def untouched(store,batch,keys):
    if len(keys)!=len(set(keys)):
        raise ValueError('duplicate plan')
    return [k for k in keys if not store.slot(batch,k).exists()]
