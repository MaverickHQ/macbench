"""Worker-owned endpoint coordination. No live transport or default consent."""
import os
import pwd
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from .journal import Journal, uid
from .protocol import check, digest, now, Problem


def idle(s):
    return all(type(s.get(k)) is int and s[k]==0 for k in ('active','queued','loading'))


def empty(s):
    return idle(s) and s.get('models')==[] and type(s.get('resident')) is int and s['resident']==0


def admission(s,runtime):
    check(all(s.get(k) is True for k in ('permission','ac','fresh','settings_match','exclusive')),5)
    check(s.get('runtime')==runtime and runtime and s.get('session') and s.get('pressure')=='normal',5)
    check(all(type(s.get(k)) is int and s[k]>=0 for k in
              ('timed','window','warmup','grading','headroom','disk','available')),5)
    check(s['available']>=s['headroom']>0 and s['disk']>=10*2**30,5)
    check(s['timed']>0 and s['window']>=s['timed']+s['warmup']+s['grading']+120,5)


class Coordinator:
    def __init__(self,endpoint,store=None):
        url=urlsplit(endpoint)
        check(url.scheme in ('http','https') and url.hostname in ('localhost','127.0.0.1','::1')
              and url.port and not url.username and url.path in ('','/') and not url.query,5)
        root=Path(store) if store else Path(pwd.getpwuid(os.getuid()).pw_dir)/'.macbench-host'
        self.store=Journal(root/digest(['loopback',url.port]))

    @contextmanager
    def guard(self):
        with self.store.lock('endpoint'), self.store.transaction(True) as db:
            db.execute('CREATE TABLE IF NOT EXISTS lease (singleton INTEGER PRIMARY KEY CHECK(singleton=1),'
                       ' token TEXT, session TEXT, model TEXT, intent TEXT, alert TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS verified (token TEXT PRIMARY KEY, session TEXT, at TEXT)')
        with self.store.lock('coordinator'):
            yield

    def acquire(self,sample,model,runtime):
        with self.guard(), self.store.transaction(True) as db:
            check(not db.execute('SELECT 1 FROM lease').fetchone(),4)
            admission(sample,runtime)
            check(model and empty(sample),5)
            token=uid('lease')
            db.execute('INSERT INTO lease VALUES(1,?,?,?,NULL,NULL)',(token,sample['session'],model))
            return token

    def reconcile(self,token,read,**options):
        return self.cleanup(token,read,None,None,recovery=True,**options)

    def cleanup(self,token,read,unload,stop_owned,clock=time.monotonic,sleep=time.sleep,
                fault=lambda stage: None,recovery=False,final_check=None):
        """Callbacks must honour their timeout. stop_owned drains only the registered children."""
        end=clock()+120
        def remaining():
            left=end-clock()
            check(left>0,5)
            return left

        with self.guard():
            with self.store.transaction() as db:
                lease=db.execute('SELECT * FROM lease WHERE token=?',(token,)).fetchone()
                if not lease and recovery:
                    return bool(db.execute('SELECT 1 FROM verified WHERE token=?',(token,)).fetchone())
                check(lease,4)

            def sample():
                s=read(remaining())
                check(s.get('fresh') is True and s.get('owner')==token and
                      s.get('session')==lease['session'] and s.get('models') in ([],[lease['model']]),5)
                remaining()
                return s

            try:
                if not recovery:
                    check(not lease['intent'],5)
                    stop_owned(5)
                until=min(end,clock()+60)
                consecutive=0
                while True:
                    s=sample()
                    consecutive=consecutive+1 if idle(s) else 0
                    if consecutive>=2:
                        break
                    check(clock()+1<=until,5)
                    sleep(1)
                if not empty(s):
                    check(s['models']==[lease['model']] and type(s.get('resident')) is int and s['resident']>0,5)
                    check(not recovery,5)
                    fault('before_intent')
                    with self.store.transaction(True) as db:
                        check(db.execute('UPDATE lease SET intent=? WHERE token=? AND session=? AND intent IS NULL',
                                         (now(),token,lease['session'])).rowcount==1,4)
                    fault('after_intent')
                    fault('before_send')
                    unload(lease['model'],remaining())
                    fault('after_send')
                    fault('after_ack')
                check(empty(sample()),5)
                sleep(min(1,remaining()))
                check(empty(sample()),5)
                if final_check is not None:
                    final = final_check(remaining())
                    check(final.get('session') == lease['session'] and final.get('fresh') is True
                          and empty(final) and final.get('pressure') == 'normal', 5,
                          'Final host check failed')
                    remaining()
                fault('before_receipt')
                with self.store.transaction(True) as db:
                    db.execute('INSERT OR IGNORE INTO verified VALUES(?,?,?)',(token,lease['session'],now()))
                fault('after_receipt')
                fault('before_release')
                remaining()
                with self.store.transaction(True) as db:
                    check(db.execute('DELETE FROM lease WHERE token=? AND session=?',
                                     (token,lease['session'])).rowcount==1,4)
                fault('after_release')
                return True
            except (Problem,OSError,RuntimeError,ValueError,TypeError,KeyError,sqlite3.Error):
                with self.store.transaction(True) as db:
                    db.execute('UPDATE lease SET alert=? WHERE token=?',('cleanup-required',token))
                return False


def drill_allowed(request,read_owner_decision,at):
    """Check a trusted, read-only decision source. No source is installed by default.

    This checks scope only. Before a real operation the operator must also consume
    the one-shot window atomically and pass normal host admission for the full budget.
    """
    fields=('runtime','model','channel','window','release','purpose','endpoint')
    if not callable(read_owner_decision) or not isinstance(request,dict):
        return False
    try:
        receipt=read_owner_decision()
    except Exception:
        return False
    if not isinstance(receipt,dict) or request.get('purpose')!='maintenance':
        return False
    if set(request)!=set(fields) or not all(
            isinstance(request[k],str) and request[k].strip() and request[k]==receipt.get(k)
            for k in fields):
        return False
    start,end=receipt.get('start'),receipt.get('expires')
    if type(start) is not int or type(end) is not int or type(at) is not int:
        return False
    return (receipt.get('actor')=='owner' and receipt.get('exclusive') is True
            and receipt.get('revoked') is False and receipt.get('scored') is False
            and receipt.get('single_use') is True and start<=at and at+120<end)
