"""Read-only candidate preview and owner-terminal entry point."""
from .planner import pilot_plan


def preview(seconds=3600):
    data=pilot_plan()
    blockers=['no grant checked in preview','owner review','Mac preflight','client qualification']
    if seconds<data['plan']['budget']:
        blockers.append('insufficient window')
    return dict(data,blockers=blockers,may_launch=False,dry_run=True,fixture_only=True,
                planned=1,attempted=0,model_operations=0)


def require_start(decision,terminal,reviewed):
    from .protocol import check,identifier
    check(terminal is True and reviewed is True and identifier(decision),5)


def watch(root,cid):
    import subprocess
    from .journal import Journal
    from .signals import supervise_watch
    def notify(event):
        subprocess.run(['/usr/bin/osascript','-e',
            'display notification "Pilot stopped. Check the journal and device status." with title "MacBench Live"'],
            capture_output=True,check=True,timeout=5)
    supervise_watch(Journal(root),cid,notify)


def execute(device,jobs,scope,request):
    import os
    import subprocess
    import sys
    import time
    from .consent import Grant
    from .host import Coordinator
    from .pilot import PilotQueue,run_slot
    from .protocol import check
    host=Coordinator(scope['endpoint'])
    grant=Grant(host,scope)
    require_start(grant.read(scope),sys.stdin.isatty(),scope['purpose']=='pilot')
    queue=PilotQueue(jobs,host,grant,pilot_plan()['plan'])
    device.allowed=grant.valid
    def observe(cid):
        device.jobs=jobs
        device.cid=cid
        device.watcher=subprocess.Popen([sys.executable,'-B','-c',
            'import sys;from macbench.operator import watch;watch(*sys.argv[1:])',str(jobs.root),cid],
            stdin=subprocess.DEVNULL,start_new_session=True)
        for _ in range(50):
            if device.watcher_ready():
                return
            time.sleep(.1)
        check(False,7,'heartbeat')
    with jobs.lock('worker'):
        try:
            return run_slot(queue,request,device,device.qualify,device.attempt,device.grade,on_queue=observe)
        finally:
            if device.watcher:
                try:
                    device.watcher.wait(timeout=18)
                except subprocess.TimeoutExpired:
                    device.watcher.terminate()
                    device.watcher.wait(timeout=5)
