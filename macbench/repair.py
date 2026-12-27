"""Prepare isolated controls from the fixed local Atlas commit. No working-tree edits."""
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from .store import sha,encode

SOURCE='7e46a2824d0c633f4c255d06f708e8f17f43c2b3'
MODULE='dist/timeline.js'
ROOT=Path(__file__).resolve().parents[1]
FIXTURES=(Path(__file__).parent if Path(__file__).with_name('distribution.json').is_file() else ROOT)/'fixtures'

def original(repo):
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args],timeout=15)
    names=git('ls-tree','-r','--name-only',SOURCE).decode().splitlines()
    if len(names)!=28:
        raise ValueError('Atlas manifest drift')
    return {name:git('show',SOURCE+':'+name) for name in names}

def regressed(files):
    old=b'return resuming&&year<maxYear?year:start;'
    if files[MODULE].count(old)!=1:
        raise ValueError('unexpected timeline module')
    return {**files,MODULE:files[MODULE].replace(old,b'return year<maxYear?year:start;')}

def stage(files,work):
    work.mkdir(mode=0o700)
    for name,value in files.items():
        if Path(name).is_absolute() or '..' in Path(name).parts:
            raise ValueError('invalid fixture path')
        target=work/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(value)

def verify_scope(files,work):
    if work.is_symlink() or not work.is_dir():
        raise ValueError('invalid work directory')
    seen=set()
    for path in work.rglob('*'):
        info=path.lstat()
        name=path.relative_to(work).as_posix()
        if stat.S_ISDIR(info.st_mode):
            if not any(k.startswith(name+'/') for k in files):
                raise ValueError('extra directory')
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>4000000 or name not in files:
            raise ValueError('unexpected file or link')
        if name!=MODULE and files[name]!=path.read_bytes():
            raise ValueError('protected file changed')
        seen.add(name)
    if seen!=set(files):
        raise ValueError('missing files')
    return (work/MODULE).read_bytes()

def fingerprint(files):
    return sha(encode({k:sha(v) for k,v in files.items()}))

CLEAN='c92276675283ca82c6b47c3471d1af5c969c7c3c30975828e7f0a7a2a6cd6606'
BROKEN='34aab3882227bd97ac1b25d49d0246c68162e277ee0230ffd916f711319b5bd2'

def control_check(files):
    """Only run the two known controls here. Never run generated code unsandboxed."""
    import json
    import shutil
    if fingerprint(files) not in (CLEAN,BROKEN):
        raise ValueError('not a trusted control')
    node=Path(shutil.which('node') or '/missing-node').resolve()
    reports={}
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)/'work'
        stage(files,work)
        verify_scope(files,work)
        env={'PATH':str(node.parent)+':/usr/bin:/bin','HOME':temp}
        subprocess.run([node,'scripts/test.mjs'],cwd=work,env=env,timeout=40,
                       check=True,stdout=subprocess.DEVNULL)
        shutil.copyfile(FIXTURES/'check-repair.mjs',work/'check.mjs')
        for name in ('gangster','mcu'):
            run=subprocess.run([node,'check.mjs'],cwd=work,env=dict(env,ATLAS_DATASET=name),
                               timeout=15,capture_output=True,text=True)
            if run.returncode not in (0,2):
                raise RuntimeError('control grader error '+run.stderr[:200])
            reports[name]=json.loads(run.stdout)
            if bool(reports[name]['wrong'])!=(run.returncode==2):
                raise ValueError('unexpected verdict')
    return reports

def validate():
    import json
    base=original(ROOT.parent/'macbench-lab/lab/.tools/atlas-v1')
    bad=regressed(base)
    if (fingerprint(base),fingerprint(bad))!=(CLEAN,BROKEN):
        raise ValueError('fixture drift')
    with tempfile.TemporaryDirectory() as temp:
        works=[Path(temp)/client for client in ('claude','codex','opencode')]
        for work in works:
            stage(bad,work)
        (works[0]/MODULE).write_bytes(base[MODULE])
        results=[]
        for i,work in enumerate(works):
            candidate={**bad,MODULE:verify_scope(bad,work)}
            report=control_check(candidate)
            for test in report.values():
                if test['wrong']!=(0 if i==0 else test['checked']):
                    raise ValueError('unexpected fixture behaviour')
            results.append(dict(copy=work.name,control='fixed' if i==0 else 'broken',checks=report))
        print(json.dumps(results,indent=2))

if __name__=='__main__':
    validate()
