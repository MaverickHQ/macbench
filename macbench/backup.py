"""Copy a settled journal plus referenced evidence only. Never copy host authority."""
import json
import re
import sqlite3
from pathlib import Path
from .commands import verified_rows
from .journal import Journal
from .proof import sha
from .protocol import digest, check


def inventory(root):
    result={}
    for file in root.rglob('*'):
        check(not file.is_symlink(),6)
        if file.is_file():
            result[str(file.relative_to(root))]=sha(file.read_bytes())
    return result


def backup(journal,dest):
    check(not dest.exists() and journal.root.resolve() not in dest.resolve().parents,4)
    with journal.transaction() as db:
        campaigns=[json.loads(row[0]) for row in db.execute('SELECT body FROM campaigns')]
        check(all(c['state'] in ('stopped','finished') and c['release']=='hold'
                  and c['plan']['mode']=='offline' for c in campaigns),4)
        dest.mkdir(mode=0o700)
        copy=sqlite3.connect(dest/'journal.db')
        try:
            db.backup(copy)
        finally:
            copy.close()
        for c in campaigns:
            for slot in c['slots']:
                if 'attempt_id' not in slot:
                    continue
                aid=slot['attempt_id']
                check(re.fullmatch('a_[a-f0-9]{32}',aid),6)
                (dest/aid).mkdir()
                for name in ('receipt.json','result.json'):
                    src=journal.root/aid/name
                    check(src.resolve()==journal.root.resolve()/aid/name and src.is_file(),6)
                    (dest/aid/name).write_bytes(src.read_bytes())
            verified_rows(Journal(dest),c)
    return digest(inventory(dest))


def restore(saved,proof,dest,migrate=None):
    check(not dest.exists() and saved.resolve() not in dest.resolve().parents,4)
    check(digest(inventory(saved))==proof,6)
    backup(Journal(saved),dest)
    result=Journal(dest)
    if migrate:
        with result.transaction(True) as db:
            migrate(db)
    with result.transaction() as db:
        check(db.execute('PRAGMA integrity_check').fetchone()[0]=='ok',6)
    return result
