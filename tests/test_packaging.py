import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


class Packaging(unittest.TestCase):
    def test_reader_without_lab(self):
        from tools.package import build
        from macbench.proof import files,sha
        for role in ('reader','operator'):
            with tempfile.TemporaryDirectory(prefix='clean path ') as d:
                target=Path(d)
                wheel=build(role,target)
                with zipfile.ZipFile(wheel) as z:
                    names=z.namelist()
                    self.assertFalse(any('evidence/' in n or 'runs/' in n or '.local/' in n for n in names))
                    self.assertEqual('macbench/engine.py' in names,role=='operator')
                    z.extractall(target/'lib')
                env=dict(PYTHONPATH=str(target/'lib'),MACBENCH_HOME=str(target/'state'),PATH='')
                def cli(*args):
                    r=subprocess.run([sys.executable,'-B','-m','macbench',*args,'--json'],
                                     cwd=d,env=env,text=True,capture_output=True,timeout=10)
                    self.assertEqual(r.returncode,0,r.stderr+r.stdout)
                    return json.loads(r.stdout)['data']
                cli('--help')
                status=cli('release','status')
                self.assertEqual(status['allowed'],[])
                self.assertIsNone(status['checks']['host'])
                self.assertFalse(status['eligible'])
                self.assertEqual(cli('doctor','--target',role)['loads'],0)
                self.assertEqual(cli('run','--profile','sample-good','--task','order','--offline',
                                      '--request-id','demo')['accepted'],1)
                rows=cli('report','--campaign','latest')['rows']
                archive=target/'bundle.zip'
                with zipfile.ZipFile(archive,'w') as z:
                    for name,data in files(rows).items():
                        z.writestr(name,data)
                self.assertTrue(cli('verify','--bundle',str(archive),'--sha256',sha(archive.read_bytes()))['verified'])

    def test_rollback_copy(self):
        import sqlite3
        from macbench.journal import Journal, simple
        from macbench.backup import backup,restore
        from macbench.protocol import Problem
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            j=Journal(root/'original')
            c,_=j.create(simple('sample-good'),'request')
            c=j.execute(c['id'])
            original=j.path.read_bytes()
            saved=root/'saved'
            proof=backup(j,saved)
            def failure(db):
                db.execute('DELETE FROM campaigns')
                raise RuntimeError('migration failed')
            with self.assertRaises(RuntimeError):
                restore(saved,proof,root/'migration',failure)
            recovered=restore(saved,proof,root/'restored')
            self.assertEqual(recovered.read(request='request'),c)
            self.assertEqual(j.path.read_bytes(),original)
            with sqlite3.connect(recovered.path) as db:
                db.execute('PRAGMA user_version=999')
            with self.assertRaises(Problem):
                recovered.read(c['id'])
            with self.assertRaises(Problem):
                backup(recovered,root/'bad')
            self.assertEqual(j.read(c['id']),c)
