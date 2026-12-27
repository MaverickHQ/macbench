"""Transactional campaigns. A request, its transition and its event commit together."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path

from .protocol import check, digest, encode, now, Problem
from .verdict import run_fixture, verdict


def uid(prefix):
    return prefix + '_' + uuid.uuid4().hex


def fixture(profile):
    base=Path(__file__).resolve().parent
    if not (base/'distribution.json').exists():
        base=base.parent
    return base / 'profiles' / (
        'sample.json' if profile == 'sample-good' else 'broken.json')


def simple(profile):
    return dict(mode='offline',slots=[dict(key='single',repetition=1,
                profile=json.loads(fixture(profile).read_text()),task={'id':'order'},exclusion=None)])


class Journal:
    def __init__(self, root):
        self.root = Path(root)
        self.path = self.root / 'journal.db'

    @contextmanager
    def transaction(self, write=False):
        if write:
            self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        else:
            check(self.path.is_file(),3)
        mode = 'rwc' if write else 'ro'
        db = sqlite3.connect(self.path.resolve().as_uri()+'?mode='+mode,uri=True,timeout=5)
        try:
            db.row_factory = sqlite3.Row
            version=db.execute('PRAGMA user_version').fetchone()[0]
            check(version==1 or (version==0 and write and not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table'").fetchone()),6)
            if write:
                db.execute('PRAGMA synchronous=FULL')
                db.execute('BEGIN IMMEDIATE')
                db.execute('PRAGMA user_version=1')
                db.execute('CREATE TABLE IF NOT EXISTS campaigns (id TEXT PRIMARY KEY, body TEXT)')
                db.execute('CREATE TABLE IF NOT EXISTS requests (key TEXT PRIMARY KEY, payload TEXT, cid TEXT)')
                db.execute('CREATE TABLE IF NOT EXISTS events (cid TEXT, seq INTEGER, body TEXT, PRIMARY KEY(cid,seq))')
            else:
                db.execute('BEGIN')
            yield db
            db.commit()
        except sqlite3.Error as exc:
            raise Problem(7 if 'locked' in str(exc) else 6) from exc
        finally:
            db.close()

    def save(self, db, c, kind):
        c['sequence'] += 1
        c['progress_at'] = now()
        event = dict(sequence=c['sequence'],event_id=uid('e'),event_type=kind,
                     at=c['progress_at'],state=c['state'])
        db.execute('INSERT INTO events VALUES (?,?,?)',(c['id'],c['sequence'],encode(event)))
        db.execute('INSERT INTO campaigns VALUES (?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body',
                   (c['id'],encode(c)))

    def read(self,cid=None,request=None,attempt=None,db=None):
        if db is None:
            with self.transaction() as db:
                return self.read(cid,request,attempt,db)
        if request:
            row = db.execute('SELECT cid FROM requests WHERE key=?',(request,)).fetchone()
            check(row,3)
            cid = row[0]
        if cid and cid != 'latest':
            row = db.execute('SELECT body FROM campaigns WHERE id=?',(cid,)).fetchone()
            check(row,3)
            return json.loads(row[0])
        for row in db.execute('SELECT body FROM campaigns ORDER BY rowid DESC'):
            c = json.loads(row[0])
            if not attempt or any(s.get('attempt_id') == attempt for s in c['slots']):
                return c
        raise Problem(3)

    def current(self):
        # A newly finished small example must not obscure an older active campaign.
        with self.transaction() as db:
            last=None
            active=None
            order=('cleanup_required','inspection_required','running','cancelling',
                   'pausing','queued','interrupted','failed','paused','hold')
            for row in db.execute('SELECT body FROM campaigns ORDER BY rowid DESC'):
                c=json.loads(row[0])
                state=c['state']
                if state in ('finished','stopped'):
                    if last is None or c['progress_at']>last['progress_at']:
                        last=c
                elif state in order and (active is None or order.index(state)<order.index(active['state'])):
                    active=c
            return active,last

    def create(self,plan,key):
        payload = digest(dict(command='run',plan=plan))
        with self.transaction(True) as db:
            prior = db.execute('SELECT payload,cid FROM requests WHERE key=?',(key,)).fetchone()
            if prior:
                check(prior[0]==payload,4)
                return self.read(prior[1],db=db),False
            slots = [dict(slot_id=uid('s'),key=s['key'],repetition=s['repetition'],
                          state='excluded' if s['exclusion'] else 'pending',reason=s['exclusion'])
                     for s in plan['slots']]
            c = dict(id=uid('c'),state='queued',sequence=0,plan=plan,plan_digest=digest(plan),
                     slots=slots,cleanup='not_needed',report='pending',release='hold')
            db.execute('INSERT INTO requests VALUES (?,?,?)',(key,payload,c['id']))
            self.save(db,c,'queued')
        return c,True

    @contextmanager
    def lock(self, role):
        import fcntl
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with (self.root / (role+'.lock')).open('a') as stream:
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Problem(4)
            yield

    def register(self,cid,pid):
        with self.transaction(True) as db:
            c=self.read(cid,db=db)
            check(c['state']=='queued' and not c.get('worker'),4)
            c['worker_at']=now()
            c['worker']=dict(pid=pid,generation=uid('w'),registered=c['worker_at'])
            self.save(db,c,'registered')

    def execute(self, cid, fault=lambda point: None):
        with self.lock('execute-'+self.read(cid)['id']):
            import threading
            generation=uid('w')
            done=threading.Event()
            def heartbeat():
                while not done.wait(15):
                    with self.transaction(True) as db:
                        c=self.read(cid,db=db)
                        if c.get('worker',{}).get('generation')==generation:
                            c['worker_at']=now()
                            db.execute('UPDATE campaigns SET body=? WHERE id=?',(encode(c),cid))
            with self.lock(generation):
                thread=threading.Thread(target=heartbeat,daemon=True)
                thread.start()
                try:
                    return self._work(cid,fault,generation)
                finally:
                    done.set()
                    thread.join()


    def _work(self,cid,fault,generation):
        while True:
            with self.transaction(True) as db:
                c = self.read(cid,db=db)
                if c['state'] != 'queued':
                    return c
                check(c['plan']['mode']=='offline',5)
                check(digest(c['plan'])==c['plan_digest'],6)
                if 'schema_version' in c['plan']:
                    from .planner import validate_frozen
                    validate_frozen(c['plan'],c['plan_digest'])
                index = next((i for i,s in enumerate(c['slots']) if s['state']=='pending'),None)
                if index is None:
                    c['state'] = 'finished'
                    self.save(db,c,'finished')
                    return c
                fault('before_reserve')
                slot = c['slots'][index]
                slot.update(state='reserved',attempt_id=uid('a'),started=now())
                import os
                check(not c.get('worker') or c['worker']['pid']==os.getpid(),4)
                c['worker_at']=now()
                c.setdefault('worker',dict(pid=os.getpid(),generation=generation,start_identity=generation,registered=c['worker_at']))
                c['state'] = 'running'
                self.save(db,c,'reserved')
            fault('after_reserve')
            profile = c['plan']['slots'][index]['profile']
            measurement = run_fixture(json.loads(fixture(profile['model']['id']).read_text()),slot['attempt_id'])
            path = self.root / slot['attempt_id']
            path.mkdir(mode=0o700)
            record = self.identity(c,slot)
            record.update(measurement)
            self.persist(path / 'result.json',record,fault)
            fault('before_receipt')
            self.persist(path / 'receipt.json',dict(sha256=digest(record)),lambda _:None)
            fault('after_receipt')
            with self.transaction(True) as db:
                c = self.read(cid,db=db)
                self.attach(c,c['slots'][index])
                c['state'] = {'pausing':'paused','cancelling':'stopped'}.get(c['state'],'queued')
                c.pop('worker',None)
                fault('before_event')
                self.save(db,c,'graded')
                fault('after_event')
            fault('after_commit')

    @staticmethod
    def identity(c,slot):
        return dict(campaign_id=c['id'],slot_id=slot['slot_id'],attempt_id=slot['attempt_id'],
                    plan_digest=c['plan_digest'])

    @staticmethod
    def persist(path,obj,fault):
        import os
        with path.open('xb') as f:
            f.write(encode(obj).encode())
            f.flush()
            fault('before_sync')
            os.fsync(f.fileno())
        for parent in (path.parent,path.parent.parent):
            fd = os.open(parent,os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        fault('after_sync')

    def attach(self,c,slot):
        path = self.root / slot['attempt_id']
        try:
            raw = (path/'result.json').read_bytes()
            data = json.loads(raw)
            proof = (path/'receipt.json').read_bytes()
            check(proof==encode(dict(sha256=digest(data))).encode(),6)
            check(raw==encode(data).encode() and isinstance(data,dict),6)
            check(all(data.get(k)==v for k,v in self.identity(c,slot).items()),6)
            check(data['trial']['attempt_id']==slot['attempt_id'] and
                  data['outcome']==verdict(data['trial'],data['grades'],data['observation']),6)
            check(slot.get('digest',digest(data))==digest(data),6)
            slot.update(state='graded',outcome=data['outcome'],digest=digest(data),ended=data['ended'],
                        elapsed=data['elapsed'],interventions=data['interventions'])
        except (OSError,ValueError,TypeError,KeyError) as exc:
            raise Problem(6) from exc

    def recover(self,cid,key=None):
        c = self.read(cid)
        if not key:
            return self.reconcile(c)
        with self.lock('execute-'+c['id']), self.transaction(True) as db:
            c = self.read(cid,db=db)
            if self.request(db,cid,'recover',key):
                self.reconcile(c)
                self.save(db,c,'reconciled')
            return c

    def control(self,cid,command,key=None):
        check(self.path.exists(),3)
        with self.transaction(bool(key)) as db:
            c = self.read(cid,db=db)
            if key and not self.request(db,cid,command,key):
                return c
            state = c['state']
            if command == 'resume':
                check(c['plan']['mode']=='offline',5)
                if 'schema_version' in c['plan']:
                    from .planner import validate_frozen
                    validate_frozen(c['plan'],c['plan_digest'])
                check(state=='paused' and any(s['state']=='pending' for s in c['slots']),4)
                c['state']='queued'
            elif command == 'pause':
                check(state in ('running','queued'),4)
                c['state']='pausing' if state=='running' else 'paused'
            else:
                check(command=='cancel' and state in ('running','queued','paused','pausing'),4)
                for slot in c['slots']:
                    if slot['state']=='pending':
                        slot.update(state='skipped',reason='cancelled')
                c['state']='cancelling' if state in ('pausing','running') else 'stopped'
            if key:
                self.save(db,c,command)
            return c

    def serve(self, role, once=False):
        import time
        with self.lock(role):
            while True:
                if role=='watcher':
                    from .signals import poll, local_sink
                    poll(self,lambda event:local_sink(self,event))
                if role=='worker' and self.path.is_file():
                    with self.transaction() as db:
                        queue = [json.loads(row[0]) for row in db.execute('SELECT body FROM campaigns')]
                    for c in queue:
                        if c['state']=='queued' and c['plan']['mode']=='offline':
                            try:
                                self.execute(c['id'])
                            except Problem as exc:
                                if exc.code != 4:
                                    raise
                if once:
                    return
                time.sleep(1)

    def request(self,db,cid,command,key):
        payload = digest([cid,command])
        row = db.execute('SELECT payload FROM requests WHERE key=?',(key,)).fetchone()
        if row:
            check(row[0]==payload,4)
            return False
        db.execute('INSERT INTO requests VALUES (?,?,?)',(key,payload,cid))
        return True

    def reconcile(self,c):
        if c['state']=='inspection_required':
            previous=c.get('state_before_loss')
            if previous not in ('running','pausing','cancelling') or c['plan']['mode']!='offline':
                return c
            if sum(s['state']=='reserved' for s in c['slots'])!=1:
                return c
            check(digest(c['plan'])==c['plan_digest'],6)
            c['state']=c.pop('state_before_loss')
        c.pop('worker',None)
        for slot in c['slots']:
            if slot['state']=='reserved':
                try:
                    self.attach(c,slot)
                except Problem:
                    slot.update(state='interrupted',reason='unverified evidence')
                    c['state']='interrupted'
        if c['state'] in ('pausing','cancelling'):
            c['state'] = 'paused' if c['state']=='pausing' else 'stopped'
        if c['state'] in ('running','queued'):
            c['state']='paused' if any(s['state']=='pending' for s in c['slots']) else 'finished'
        return c


def summary(c):
    from .signals import snapshot
    return dict(slots=c['slots'], planned=len(c['slots']), plan_digest=c['plan_digest'],
                attempted=sum('attempt_id' in s for s in c['slots']),
                accepted=sum(s.get('outcome')=='accepted' for s in c['slots']),
                cleanup=c['cleanup'],report=c['report'],release=c['release'],
                sequence=c['sequence'],**snapshot(c),
                remaining_seconds=None,resident_bytes=None,model_guidance='Keep oMLX unloaded')
