"""Read-only snapshots, watcher and independent display publishing."""
import json
import time
from datetime import datetime
from .protocol import now, check


def snapshot(c,at=None):
    at=at or now()
    beat=c.get('worker_at')
    age=(datetime.fromisoformat(at)-datetime.fromisoformat(beat)).total_seconds() if beat else None
    freshness=('unknown' if age is None or age<0 else 'stale' if age>=1200
               else 'delayed' if age>=30 else 'fresh')
    return dict(worker_at=beat,progress_at=c.get('progress_at'),freshness=freshness)


def publish(c,sink):
    try:
        sink(dict(snapshot(c),published_at=now(),state=c['state']))
    except Exception:
        return 'display_warning'


def monitor(read,record,display,cycles=None,sleep=time.sleep):
    """Display is a non-blocking enqueue. Telemetry failures propagate to the supervisor."""
    while cycles is None or cycles>0:
        record(read())
        try:
            display()
        except Exception:
            pass
        if cycles is not None:
            cycles-=1
        if cycles!=0:
            sleep(5)


TERMINAL = {'stopped','finished','paused','interrupted','inspection_required','cleanup_required','hold'}


def events(j,cid,cursor=0):
    with j.transaction() as db:
        c=j.read(cid,db=db)
        check(0<=cursor<=c['sequence'])
        return [json.loads(row[0]) for row in db.execute(
            'SELECT body FROM events WHERE cid=? AND seq>? ORDER BY seq',(cid,cursor))]


def poll(j,sink):
    if not j.path.exists():
        return
    observe(j)
    with j.transaction(True) as db:
        db.execute('CREATE TABLE IF NOT EXISTS notices (id TEXT PRIMARY KEY, status TEXT, body TEXT)')
        for cid,raw in db.execute('SELECT cid,body FROM events ORDER BY rowid'):
            event=json.loads(raw)
            if event['state'] in TERMINAL or event['event_type']=='stale':
                event['campaign_id']=cid
                db.execute('INSERT OR IGNORE INTO notices VALUES(?,?,?)',
                           (event['event_id'],'pending',json.dumps(event)))
        pending=list(db.execute("SELECT id,body FROM notices WHERE status!='delivered'"))
    for eid,raw in pending:
        try:
            sink(json.loads(raw))
            status='delivered'
        except Exception:
            status='retry'
        with j.transaction(True) as db:
            db.execute('UPDATE notices SET status=? WHERE id=?',(status,eid))


def local_sink(j,event):
    """Idempotent local inbox. macOS delivery requires a separate approved host drill."""
    folder=j.root/'notifications'
    folder.mkdir(mode=0o700,exist_ok=True)
    target=folder/(event['event_id']+'.json')
    if not target.exists():
        temp=target.with_suffix('.tmp')
        temp.write_text(json.dumps(event))
        temp.replace(target)


def stream(j,cid,cursor,timeout,machine):
    from .cli import envelope, display
    from .journal import summary
    from .protocol import Problem
    check(cursor>=0 and (timeout is None or timeout>=0))
    start=time.monotonic()
    while True:
        for event in events(j,cid,cursor):
            cursor=event['sequence']
            obj=envelope('watch',event['state'],{'event':event['event_type']},'macbench status',cid)
            obj.update(event)
            display(obj,machine)
        c=j.read(cid)
        if c['state'] in TERMINAL and cursor==c['sequence']:
            obj=envelope('watch',c['state'],summary(c),'macbench status',cid)
            obj.update(event_id='snapshot-'+cid+'-'+str(cursor),sequence=cursor,at=now(),event_type='snapshot')
            display(obj,machine)
            return
        if timeout is not None and time.monotonic()-start>=timeout:
            raise Problem(7)
        time.sleep(0.2)


def alive(identity):
    """A missing PID proves exit. Lack of visibility never does."""
    import os
    try:
        os.kill(identity['pid'],0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return None
    return True


def observe(j):
    from .journal import uid
    with j.transaction() as db:
        workers = [json.loads(row[0]) for row in db.execute('SELECT body FROM campaigns')]
    for prior in workers:
        worker=prior.get('worker')
        if not worker or prior['state'] in TERMINAL:
            continue
        lost=alive(worker) is False
        identity=worker.get('start_identity')
        if identity and not lost:
            # A unique flock belongs to exactly one worker lifetime, even after PID reuse.
            import fcntl
            try:
                with (j.root/(identity+'.lock')).open('r') as file:
                    fcntl.flock(file,fcntl.LOCK_EX | fcntl.LOCK_NB)
                    lost=True
            except OSError:
                pass
        if not lost and snapshot(prior)['freshness']!='stale':
            continue
        with j.transaction(True) as db:
            c=j.read(prior['id'],db=db)
            if c.get('worker')!=worker or c['state'] in TERMINAL or c['sequence']!=prior['sequence']:
                continue
            if lost:
                c['state_before_loss']=c['state']
                c['state']='inspection_required'
                j.save(db,c,'worker_lost')
            elif c.get('stale_generation')!=worker['generation'] and snapshot(c)['freshness']=='stale':
                c['stale_generation']=worker['generation']
                j.save(db,c,'stale')


def watcher_tick(j,dispatch=None):
    """Keep one local notice. Never resend an uncertain external notification."""
    def notify(event):
        local_sink(j,event)
        if not dispatch:
            return
        with j.transaction(True) as db:
            db.execute('CREATE TABLE IF NOT EXISTS dispatches (id TEXT PRIMARY KEY, state TEXT)')
            if not db.execute('INSERT OR IGNORE INTO dispatches VALUES(?,?)',
                              (event['event_id'],'uncertain')).rowcount:
                return
        try:
            dispatch(event)
            state='dispatched'
        except Exception:
            state='unconfirmed'
        with j.transaction(True) as db:
            db.execute('UPDATE dispatches SET state=? WHERE id=?',(state,event['event_id']))
    with j.lock('pilot-observer'):
        poll(j,notify)


def supervise_watch(j,cid,dispatch=None):
    """Run in an independent process. The viewer has no role in worker liveness."""
    with j.lock('pilot-watch'):
        while True:
            watcher_tick(j,dispatch)
            c=j.read(cid)
            with j.transaction(True) as db:
                db.execute('CREATE TABLE IF NOT EXISTS watcher_beat (cid TEXT PRIMARY KEY, at TEXT)')
                db.execute('INSERT OR REPLACE INTO watcher_beat VALUES(?,?)',(cid,now()))
            if c['state'] in TERMINAL:
                watcher_tick(j,dispatch)
                return
            time.sleep(10)
