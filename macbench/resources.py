"""Local host observations and a fail-closed, exclusive model lease."""
from contextlib import contextmanager
import re
import subprocess
import time
from .control import exclusive
from .store import utc

def query(*args):
    return subprocess.check_output(args,text=True,timeout=5,stderr=subprocess.PIPE).strip()

def memory_bytes(run=query):
    vm=run('/usr/bin/vm_stat')
    page=int(re.search(r'page size of (\d+)',vm)[1])
    # Active + wired + compressed physical pages, in bytes. Not process RSS.
    return sum(int(re.search(re.escape(label)+r':\s+(\d+)',vm)[1])
               for label in ('Pages active','Pages wired down','Pages occupied by compressor'))*page

def host_read(server,run=query):
    memory=memory_bytes(run)
    swap=run('/usr/sbin/sysctl','-n','vm.swapusage')
    n,u=re.search(r'used\s*=\s*([\d.]+)([KMGT])',swap).groups()
    pressure=run('/usr/sbin/sysctl','-n','kern.memorystatus_vm_pressure_level')
    status=server()
    if status['status']!='ok':
        raise RuntimeError('oMLX status is not ready')
    if 'AC Power' not in run('/usr/bin/pmset','-g','batt'):
        raise RuntimeError('Mac is not on AC power. Connect the power adapter')
    return dict(memory=memory,swap=int(float(n)*1024**(' KMGT'.index(u))),
                pressure='normal' if pressure=='1' else 'elevated',
                # oMLX 0.8.8 registers the output collector before scheduler admission.
                # A queued request can already be counted as active.
                active=max(status['active_requests'],status['waiting_requests']),
                active_requests=status['active_requests'],waiting_requests=status['waiting_requests'],
                models_loading=status['models_loading'],
                models=list(status['loaded_models']))

def quiet(item):
    return not any(item.get(k,0) for k in ('active','active_requests','waiting_requests','models_loading'))

def single(item):
    return (item['active']==1 and item.get('active_requests',1)==1 and
            item.get('waiting_requests',0) in (0,1) and not item.get('models_loading',0))

def ready(item,model,in_flight=False):
    return (item['models']==[model] and item['pressure']=='normal' and
            (quiet(item) or (in_flight and single(item))))

@contextmanager
def window(root,read,release,model,owned,log,clock=time.monotonic):
    """Read and release callbacks must use bounded I/O. Keep a lease after failed cleanup."""
    lease=root/'.model-lease'
    with exclusive(root):
        if not owned or not model or lease.exists():
            raise RuntimeError('unverified ownership or abandoned model lease')
        log.update(cleanup=False,readings=[],peak_memory=0,peak_swap=0)
        def observe():
            item=read()
            log['readings'].append(dict(item,at=utc()))
            for key in ('memory','swap'):
                log['peak_'+key]=max(log['peak_'+key],item[key])
            return item
        def sample(in_flight=False):
            item=observe()
            if not ready(item,model,in_flight):
                log['guard']=item
                raise RuntimeError('pressure, model or request guard. See resources.json')
            return item
        with lease.open('x') as f:
            f.write(model)
        try:
            sample()
            yield sample
        finally:
            deadline=clock()+60
            last=observe()
            # The native client has been stopped. A cancelled stream may take time
            # to drain. Never POST while any collector, queue or loader is busy.
            while last['models']==[model] and single(last) and clock()<deadline:
                time.sleep(.5)
                last=observe()
            if not quiet(last) or last['models'] not in ([],[model]):
                raise RuntimeError('competing activity, manual cleanup required')
            if last['models']:
                release(model,timeout=10)
                last=observe()
                while last['models']==[model] and quiet(last) and clock()<deadline:
                    time.sleep(.5)
                    last=observe()
            if last['models'] or not quiet(last) or last.get('model_bytes',0):
                raise RuntimeError('cleanup unverified')
            log['cleanup']=True
            log['memory_delta']=last['memory']-log['readings'][0]['memory']
            log['swap_delta']=last['swap']-log['readings'][0]['swap']
            lease.unlink()
