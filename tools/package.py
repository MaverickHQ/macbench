"""Offline PEP 517 wheel builder. Package only explicitly reviewed inputs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
READER=('__init__','__main__','board','adapters','analysis','cli','commands','journal','planner',
        'profiles','proof','protocol','readiness','measure','results','sample','signals','verdict')
OPERATOR=('backup','engine','host','control','resources','store','consent','pilot','operator','transport','device','grading','repair')
VERSION='1.4.1.post1'


def build(role,output):
    if role not in ('reader','operator'):
        raise ValueError('invalid distribution')
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    name='macbench' if role=='reader' else 'macbench_operator'
    stem=name+'-'+VERSION
    info=stem+'.dist-info/'
    paths=['macbench/'+m+'.py' for m in READER+(OPERATOR if role=='operator' else ())]
    paths+=['macbench/interactive/'+m+'.py' for m in ('__init__','__main__','omlx')]
    paths += ['macbench/study/'+m+'.py' for m in ('__init__','cli','context','records','paper','report')]
    paths += ['macbench/study/checkpoints.json']
    if role=='operator':
        paths += ['macbench/study/'+m+'.py' for m in ('bridge','operator','machine','diagnostics')]
    paths+=['profiles/sample.json','profiles/broken.json','profiles/studies.json']
    if role=='operator':
        paths+=['fixtures/repair.txt','fixtures/check-repair.mjs']
    files={}
    for rel in paths:
        source=ROOT/rel
        if source.resolve()!=source or not source.is_file():
            raise ValueError('invalid package source '+rel)
        key='macbench/'+rel if rel.startswith(('profiles/','fixtures/')) else rel
        files[key]=source.read_bytes()
    # Installed module and console command expose the same dispatcher. Keep
    # the original checkout's benchmark-only entry point pinned for replay.
    files['macbench/__main__.py']=files['macbench/interactive/__main__.py']
    inventory={k:hashlib.sha256(data).hexdigest() for k,data in files.items()}
    files['macbench/distribution.json']=json.dumps(dict(role=role,schema=1,version=VERSION,
        files=inventory,dependencies=[]),sort_keys=True).encode()
    files[info+'WHEEL']=b'Wheel-Version: 1.0\nGenerator: macbench\nRoot-Is-Purelib: true\nTag: py3-none-any\n'
    files[info+'licenses/LICENSE']=(ROOT/'LICENSE').read_bytes()
    files[info+'METADATA']=(f'Metadata-Version: 2.4\nName: {name.replace("_","-")}\nVersion: {VERSION}\n'
                            'Author: MaverickHQ\nLicense-Expression: MIT\nLicense-File: LICENSE\n'
                            'Requires-Python: >=3.9\n\n').encode()
    files[info+'entry_points.txt']=b'[console_scripts]\nmacbench = macbench.interactive:main\n'
    records=[]
    for key,body in files.items():
        encoded=base64.urlsafe_b64encode(hashlib.sha256(body).digest()).decode().rstrip('=')
        records.append(f'{key},sha256={encoded},{len(body)}\n')
    files[info+'RECORD']=(''.join(records)+info+'RECORD,,\n').encode()
    path=output/(stem+'-py3-none-any.whl')
    with zipfile.ZipFile(path,'w') as archive:
        for key,data in files.items():
            archive.writestr(zipfile.ZipInfo(key),data)
    return path


def build_wheel(wheel_directory,config_settings=None,metadata_directory=None):
    return build('reader',wheel_directory).name


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('role',choices=['reader','operator'])
    parser.add_argument('--out',default='.local/wheels')
    args=parser.parse_args()
    print(build(args.role,args.out))
