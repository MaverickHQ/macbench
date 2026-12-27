"""Single-use operator queue. Start work only on the original submission path."""
from .journal import uid
from .planner import verify_pilot
from .protocol import check,digest,identifier,now


class PilotQueue:
    def __init__(self,jobs,host,grant,plan):
        self.jobs=jobs
        self.host=host
        self.grant=grant
        self.plan=plan
        self.selection=None

    def nominate(self,path,pin,factor):
        import re
        check(self.selection is None and factor in ('harness','model','settings')
              and isinstance(pin,str) and re.fullmatch('[a-f0-9]{64}',pin),6)
        self.baseline_path=path
        self.selection=dict(pin=pin,factor=factor)
        self.baseline()

    def baseline(self):
        import json
        from .results import classify
        from .measure import snapshot
        path=self.baseline_path
        check(path.is_file() and not path.is_symlink() and path.stat().st_size<=1048576,6)
        body=json.loads(path.read_bytes())
        check(digest(body)==self.selection['pin'] and set(body)=={'run','event','plan'}
              and identifier(body['run']),6)
        return snapshot(**body,outcome=classify(body['event'])['outcome'])

    def comparison(self,current,selection):
        from .measure import compare
        if selection:
            try:
                check(selection==self.selection,6)
                baseline=self.baseline()
                pair=compare(current,baseline,digest(baseline),selection['factor'])
                return dict(pair,baseline_digest=selection['pin'])
            except Exception:
                return compare(current,pin=selection['pin'],factor=selection['factor'])
        return compare(current)

    def submit(self,key,observed,fault=lambda where:None):
        scope=self.grant.scope
        verify_pilot(self.plan,scope['plan'],observed)
        check(identifier(key) and scope['home']==str(self.jobs.root.resolve()) and
              self.host.store.path==self.grant.store.path and scope['settings']==digest(observed)
              and all(scope[k]==observed[k] for k in ('binary','fixture')),5)
        binding=digest(scope)
        with self.jobs.lock('pilot-submit'):
            if self.jobs.path.is_file():
                with self.jobs.transaction() as db:
                    row=db.execute('SELECT cid FROM requests WHERE key=?',(key,)).fetchone()
                    if row:
                        previous=self.jobs.read(row[0],db=db)
                        check(previous.get('binding')==binding and previous['plan']==self.plan and
                              previous.get('baseline')==self.selection,4)
                        return previous['id'],False
                    check(not db.execute('SELECT 1 FROM campaigns').fetchone(),4)
            if self.selection:
                self.baseline()
            fault('before_consumption')
            self.grant.consume(key)
            fault('after_consumption')
            check(self.grant.valid(),5)
            with self.jobs.transaction(True) as db:
                check(not db.execute('SELECT 1 FROM campaigns').fetchone(),4)
                cid=uid('c')
                c=dict(id=cid,baseline=self.selection,state='queued',sequence=0,plan=self.plan,plan_digest=scope['plan'],
                       slots=[dict(slot_id=uid('s'),key='reference',repetition=1,state='pending',reason=None)],
                       cleanup='not_needed',report='pending',release='hold',binding=binding)
                db.execute('INSERT INTO requests VALUES(?,?,?)',(key,binding,cid))
                self.jobs.save(db,c,'queued')
            fault('after_queue')
            return cid,True

    def update(self,cid,event,**fields):
        with self.jobs.transaction(True) as db:
            c=self.jobs.read(cid,db=db)
            if event=='heartbeat':
                check(c['state'] in ('queued','running'),5)
                c.setdefault('samples',[]).append(dict(fields['telemetry'],at=fields['worker_at']))
            c.update(fields)
            self.jobs.save(db,c,event)

    def reserve(self,cid):
        with self.jobs.transaction(True) as db:
            c=self.jobs.read(cid,db=db)
            check(c['state']=='queued' and c['slots'][0]['state']=='pending',4)
            check(c['binding']==digest(self.grant.scope) and c['plan']==self.plan
                  and self.grant.valid(),5)
            verify_pilot(c['plan'],self.grant.scope['plan'],self.plan['slots'][0]['inputs'])
            c['slots'][0].update(state='reserved',attempt_id=uid('a'),started=now())
            c.update(state='running',worker_at=now())
            self.jobs.save(db,c,'reserved')
            return c['slots'][0]['attempt_id']


class Device:
    def __init__(self,queue,io):
        self.queue=queue
        self.io=io
        self.token=None
        self.confirmed=False
        self.scope=queue.grant.scope
        self.model=queue.plan['slots'][0]['inputs']['model']

    def poll(self,initial=False):
        import time
        from .host import empty
        check(self.queue.grant.valid(),5,'permission')
        verify_pilot(self.queue.plan,self.scope['plan'],self.io.inputs)
        s=self.io.read(4)
        for key in ('ac','permission','exclusive','fresh','watcher','local','settings_match'):
            check(s.get(key) is True,5,'heartbeat' if key=='watcher' else key)
        check(s.get('runtime')=='omlx' and s.get('host')==self.scope['host']
              and s.get('session')==self.scope['session'] and s.get('pressure')=='normal'
              and s.get('foreign')==0 and s.get('disk',0)>=10*2**30,5,'host-guard')
        left=self.scope['expires']-time.time()
        if initial:
            check(empty(s) and type(s.get('overhead')) is int and s['overhead']>=0
                  and left>=self.queue.plan['budget'],5,'host-guard')
            floor=18664196972+max(2**30,s['overhead'])
            check(s.get('available',0)>=floor,5,'memory')
            self.io.initial_residency='unloaded'
            return dict(s,timed=1200,window=int(left),grading=300,warmup=180,headroom=floor)
        check(self.confirmed and s.get('models')==[self.model] and s.get('resident',0)>0
              and s.get('owner')==self.token and left>120,5,'residency')
        return s

    def load(self):
        check(self.token is None,4)
        self.token=self.queue.host.acquire(self.poll(True),self.model,'omlx')
        self.poll(True)
        self.confirmed=self.io.load(self.token,300) is True
        self.poll()

    def close(self,**opts):
        from .host import idle
        if self.token is None:
            return True

        def read(timeout):
            s=self.io.read(min(timeout,4))
            check(s.get('foreign')==0 and (self.confirmed or s.get('models')==[]),5)
            return s

        def unload(model,timeout):
            import time
            end=time.monotonic()+timeout
            s=read(timeout)
            check(self.confirmed and s.get('owner')==self.token and s.get('fresh') is True and
                  s.get('session')==self.scope['session'] and s['models']==[model] and idle(s),5)
            left=end-time.monotonic()
            check(left>0 and self.io.unload(model,left) is True,5)

        def final(timeout):
            s=self.io.confirm(timeout)
            check(s.get('foreign')==0 and s.get('owner')==self.token,5)
            return s
        return self.queue.host.cleanup(self.token,read,unload,self.io.stop_owned,final_check=final,**opts)


def restart_status(jobs,host,window):
    """Read-only recovery. Never infer release from process exit or from an empty device."""
    result=dict(spent=False,verified=False,may_dispatch=False,next='inspect reservation')
    if not host.store.path.is_file():
        return result
    with host.store.transaction() as db:
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'pilot_grants' not in tables:
            return result
        row=db.execute('SELECT request,binding FROM pilot_grants WHERE window=?',(window,)).fetchone()
        if not row:
            return result
        result['spent']=True
        if not jobs.path.exists():
            return result
        c=jobs.read(request=row['request'])
        check(c['binding']==row['binding'] and c['plan_digest']==digest(c['plan']),6)
        result['campaign']=c['id']
        token=c.get('lease')
        if token and 'verified' in tables:
            proof=db.execute('SELECT session FROM verified WHERE token=?',(token,)).fetchone()
            held=db.execute('SELECT token FROM lease').fetchone()
            result['verified']=bool(proof and proof[0]==c['session'] and not held)
            result['next']='review evidence' if result['verified'] else 'inspect lease, do not resend'
    return result


def run_slot(queue,key,io,qualify,attempt,grade,*,fault=lambda step:None,sleep=None,on_queue=None):
    """Consume once. A repeat only reads the old campaign, even after an unacknowledged start."""
    import os
    import time
    from .results import records
    cid,fresh=queue.submit(key,io.inputs,fault)
    if not fresh:
        return queue.jobs.read(cid)
    import threading
    start=time.monotonic()
    evidence={}
    lock=threading.Lock()
    phase='admission'
    def first(cause,source='controller'):
        with lock:
            if evidence:
                return
            known=('model-id','tool-policy','relay-request','relay-route','relay-response',
                   'permission','overlap','traffic-uncertain','heartbeat','deadline','cancelled',
                   'host-guard','residency','memory','client-exit','probe-edit','probe-scope',
                   'input-integrity','client-contract','ac','exclusive','fresh','local',
                   'settings_match','cleanup','qualification','grade')
            evidence.update(cause=cause if cause in known else 'unknown',phase=phase,
                            offset_ms=min(3600000,int((time.monotonic()-start)*1000)),
                            source=source if source in ('relay','controller','client','interrupt') else 'unknown')
    io.note_failure=first
    guard=Device(queue,io)
    attempt_id=None
    event=dict(started=False,terminal='skipped',reason='admission')
    outcome='skipped'
    qualified=False
    cleanup=False
    try:
        queue.jobs.register(cid,os.getpid())
        if on_queue:
            on_queue(cid)
        phase='load'
        guard.load()
        queue.update(cid,'loaded',lease=guard.token,session=guard.scope['session'])
        def poll():
            sample=guard.poll()
            queue.update(cid,'heartbeat',worker_at=now(),telemetry=sample)
            return sample
        phase='qualification'
        qualified=qualify(poll) is True
        check(qualified and not evidence,5,'qualification')
        poll()
        check(guard.scope['expires']-time.time()>1200+300+120+240,5,'deadline')
        fault('before_reserve')
        phase='reservation'
        attempt_id=queue.reserve(cid)
        fault('after_reserve')
        poll()
        phase='attempt'
        event=dict(started=True,terminal='infrastructure',elapsed=None,first_edit=None,
                   calls=None,usage_source=None,interventions=None,coverage=False)
        event=attempt(attempt_id,poll)
        if event.get('terminal')=='timeout':
            first('deadline')
        elif event.get('terminal')=='infrastructure':
            first('client-exit','client')
        fault('before_handoff')
        queue.update(cid,'handoff',handoff=event)
        fault('after_handoff')
        if event.get('terminal')=='submitted' and event.get('handoff',1200)<1200:
            poll()
            phase='grade'
            event=grade(dict(event))
        outcome=records(event)['outcome']
    except (Exception,KeyboardInterrupt) as exc:
        if isinstance(exc,KeyboardInterrupt):
            first('cancelled','interrupt')
        else:
            first(getattr(exc,'message',None) or ('host-guard' if phase=='load' else None))
        event['reason']=evidence['cause']
        if event.get('started') and isinstance(exc,KeyboardInterrupt):
            event.update(terminal='interrupted',handoff=None)
        if event.get('terminal')=='submitted':
            event.update(grade=None,isolated=False)
        outcome=records(event)['outcome']
    finally:
        if evidence:
            try:
                queue.update(cid,'first_failure',diagnosis=dict(evidence))
            except Exception:
                # A journal outage must never prevent the cleanup attempt.
                pass
        phase='cleanup'
        try:
            cleanup=guard.close(fault=fault,sleep=sleep or time.sleep)
        except Exception:
            cleanup=False
        with queue.jobs.transaction(True) as db:
            c=queue.jobs.read(cid,db=db)
            slot=c['slots'][0]
            if not cleanup:
                first('cleanup')
            event.update(diagnosis=dict(evidence) or None,
                         shutdown='controller' if guard.token else 'not-needed',
                         cleanup='verified' if cleanup and guard.token else 'not_needed' if cleanup else 'uncertain')
            from .measure import observe,snapshot
            observe(io,event,c.get('samples',[]))
            event['measurement']=snapshot(cid,c['plan'],event,outcome)
            event['comparison']=queue.comparison(event['measurement'],c.get('baseline'))
            details=records(event)
            slot.update(details['rows'][0])
            slot.update(state='terminal' if attempt_id else 'skipped',outcome=outcome)
            c.update(state='finished' if cleanup else 'cleanup_required',
                cleanup='verified' if cleanup and guard.token else 'not_needed' if cleanup else 'uncertain',
                qualified=qualified,observation=event,report=details,worker_at=now())
            queue.jobs.save(db,c,c['state'])
    return c
