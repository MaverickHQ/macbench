"""Deterministic redacted reports and independent replay. Never executes a bundle."""
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path
from .protocol import check, encode, digest, identifier, Problem

FIELDS=('key','repetition','outcome','reason','elapsed','first_edit','failed_calls','output_tokens',
        'reasoning_tokens','peak_memory','peak_swap','interventions')
FILES={'rows.json','report.csv','report.md','manifest.json'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate(rows):
    check(isinstance(rows,list),6)
    for r in rows:
        check(isinstance(r,dict) and set(r)<=set(FIELDS),6)
        check(identifier(r.get('key')) and type(r.get('repetition')) is int and r['repetition']>0,6)
        check(identifier(r.get('outcome')),6)
        check(all(r.get(k) is None or type(r[k]) in (int,float) and r[k]>=0 for k in FIELDS[4:]),6)
        check(r.get('reason') is None or isinstance(r['reason'],str),6)


def render(rows,fmt):
    validate(rows)
    def cell(v):
        value='unknown' if v is None else str(v)
        value=' '.join(value.splitlines())
        if fmt=='markdown':
            return value.replace('|','\\|').replace('<','&lt;')
        return "'"+value if value.lstrip().startswith(('=','+','-','@')) else value
    data=[list(FIELDS)]+[[cell(r.get(k)) for k in FIELDS] for r in rows]
    if fmt=='markdown':
        data.insert(1,['---']*len(FIELDS))
        return ''.join('| '+' | '.join(line)+' |\n' for line in data)
    buf=io.StringIO()
    csv.writer(buf,lineterminator='\n').writerows(data)
    return buf.getvalue()


def files(rows):
    body={'rows.json':encode(rows).encode(),'report.csv':render(rows,'csv').encode(),
          'report.md':render(rows,'markdown').encode()}
    manifest=dict(schema_version=1,semantic=digest(rows),inventory={n:sha(b) for n,b in body.items()})
    body['manifest.json']=encode(manifest).encode()
    return body


def export(target,rows):
    content=files(rows)
    check(not target.exists(),4)
    target.mkdir(mode=0o700)
    for name,data in content.items():
        (target/name).write_bytes(data)
    return sha(content['manifest.json'])


def source(root,proof):
    try:
        for name in ('manifest.json','rows.json'):
            check(not (root/name).is_symlink(),6)
        raw=(root/'manifest.json').read_bytes()
        check(sha(raw)==proof,6)
        rows=json.loads((root/'rows.json').read_bytes())
        check(files(rows)['manifest.json']==raw and encode(rows).encode()==(root/'rows.json').read_bytes(),6)
        return rows
    except (ValueError,OSError,TypeError) as exc:
        raise Problem(6) from exc


def verify(root,proof):
    rows=source(root,proof)
    check({p.name for p in root.iterdir()}==FILES,6)
    for name,data in files(rows).items():
        p=root/name
        check(p.is_file() and not p.is_symlink() and p.read_bytes()==data,6)
    return rows


def verify_bundle(path,proof):
    try:
        check(path.is_file() and path.stat().st_size<=32*1024**2 and sha(path.read_bytes())==proof,6)
        with zipfile.ZipFile(path) as archive:
            check(len(archive.infolist())==len(FILES) and set(archive.namelist())==FILES,6)
            check(sum(m.file_size for m in archive.infolist())<=32*1024**2,6)
            rows=json.loads(archive.read('rows.json'))
            check(all(archive.read(k)==v for k,v in files(rows).items()),6)
            return dict(verified=True,semantic=digest(rows),planned=len(rows))
    except (OSError,zipfile.BadZipFile,ValueError,TypeError,RuntimeError) as exc:
        raise Problem(6) from exc


def diagnostic(root,proof,dest):
    check(not dest.exists() and root.resolve() not in dest.resolve().parents,4)
    try:
        result=dict(diagnostic=True,verified=True,rows=source(root,proof))
    except Problem:
        result=dict(diagnostic=True,verified=False,rows=[])
    with dest.open('x') as f:
        f.write(encode(result))
    return result
