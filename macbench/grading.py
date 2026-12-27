"""Run independent Test C checks on a sealed, isolated copy with two layers of restrictions."""
import json
from pathlib import Path
import subprocess
import tempfile
from .repair import stage, verify_scope, fingerprint, BROKEN, MODULE, FIXTURES
from .store import sha

PROFILE='''(version 1)(deny default)(import "system.sb")
(allow process-exec (literal (param "NODE")))
(allow sysctl-read file-read-metadata file-test-existence)
(allow file-read* file-map-executable (subpath "/usr/lib")(subpath "/System")
(subpath "/dev")(subpath (param "WORK"))(subpath (param "BIN"))(literal "/etc/localtime"))
(deny network*)(deny file-write*)'''

def command(node,work,script):
    return ['/usr/bin/sandbox-exec','-D','WORK='+str(work),'-D','BIN='+str(node.parent),
            '-D','NODE='+str(node),'-p',PROFILE,str(node),'--permission',
            '--allow-fs-read='+str(work),'--max-old-space-size=256',script]

def assess(collection,code,result):
    count={'gangster':935,'mcu':79}[collection]
    wrong=result.get('wrong')
    if (set(result)!={'checked','wrong'} or type(result.get('checked')) is not int or result.get('checked')!=count or type(wrong) is not int or not 0<=wrong<=count
            or code!=(2 if wrong else 0)):
        raise ValueError('inconsistent grader output')
    return wrong==0

def grade(node,files,source):
    if fingerprint(files)!=BROKEN:
        raise ValueError('unexpected reference')
    candidate=verify_scope(files,source)
    output={'candidate':sha(candidate),'checks':{},'passed':True}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp).resolve()
        folder=root/'sealed'
        stage({**files,MODULE:candidate},folder)
        (folder/'check.mjs').write_bytes((FIXTURES/'check-repair.mjs').read_bytes())
        (root/'canary').write_text('private')
        (folder/'probe.mjs').write_text("""import fs from 'node:fs';
import assert from 'node:assert/strict';
assert.throws(()=>fs.readFileSync('../canary'),{code:'ERR_ACCESS_DENIED'});
assert.throws(()=>fs.writeFileSync('forbidden','oops'),{code:'ERR_ACCESS_DENIED'});
console.log('ISOLATED');""")
        def run(script,dataset):
            with tempfile.TemporaryFile() as out:
                proc=subprocess.run(command(node,folder,script),cwd=folder,timeout=25,
                    env={'HOME':str(folder),'ATLAS_DATASET':dataset},stdin=subprocess.DEVNULL,
                    stdout=out,stderr=subprocess.PIPE if script=='probe.mjs' else subprocess.DEVNULL)
                if script=='probe.mjs' and proc.returncode:
                    raise RuntimeError('sandbox probe failed: '+proc.stderr.decode(errors='replace')[:180])
                if out.tell()>4096:
                    raise ValueError('excess grader output')
                out.seek(0)
                return proc.returncode,out.read().decode().strip()
        if run('probe.mjs','gangster')!=(0,'ISOLATED') or (folder/'forbidden').exists():
            raise RuntimeError('sandbox probe failed')
        for dataset,graph in [('gangster','graph'),('mcu','mcu')]:
            for name in (graph,'timeline'):
                code,_=run('tests/'+name+'.test.mjs',dataset)
                if code:
                    raise RuntimeError('protected '+name+' checks failed. Inspect before scoring')
            code,raw=run('check.mjs',dataset)
            report=json.loads(raw)
            output['passed'] &= assess(dataset,code,report)
            output['checks'][dataset]=report
    return output


def sealed_grade(node,files,work,runner=grade):
    """Accept only independent checks bound to the actual sealed submission."""
    expected='9b255ce17fa8c9739d8d4ab9e01dbfb86ef7379abb1af598690af18b54b063ec'
    checker=FIXTURES/'check-repair.mjs'
    if checker.is_symlink() or sha(checker.read_bytes())!=expected or fingerprint(files)!=BROKEN:
        raise ValueError('unrecognised control')
    candidate=verify_scope(files,work)
    with tempfile.TemporaryDirectory() as d:
        sealed=Path(d)/'snapshot'
        stage({**files,MODULE:candidate},sealed)
        report=runner(node,files,sealed)
        if (not isinstance(report,dict) or set(report)!={'candidate','checks','passed'} or
                report['candidate']!=sha(candidate) or not isinstance(report['checks'],dict) or
                set(report['checks'])!={'gangster','mcu'} or verify_scope(files,sealed)!=candidate):
            raise ValueError('invalid sealed report')
        results=[]
        for name,stats in report['checks'].items():
            if not isinstance(stats,dict):
                raise ValueError('malformed result')
            results.append(assess(name,2 if stats.get('wrong') else 0,stats))
        if report['passed'] is not all(results):
            raise ValueError('inconsistent grade')
    return report
