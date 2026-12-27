import unittest
import tempfile
from pathlib import Path
import lite
import packet
import judge
import freeze_lite

class Study(unittest.TestCase):
    def test_assets(self):
        import compose
        import hashlib
        import json
        self.assertEqual(compose.article(), (lite.HERE/'SUBSTACK.md').read_text())
        for name in ('01-outcomes','02-analysis','03-repair','04-summary'):
            image=lite.HERE/'figures'/(name+'.png')
            self.assertTrue(image.read_bytes().startswith(b'\x89PNG'))
            for page in ('PAPER.md','SUBSTACK.md'):
                self.assertIn('figures/'+image.name,(lite.HERE/page).read_text())
        tasks=json.loads((lite.HERE/'tasks.json').read_text())
        self.assertEqual(len(tasks),3)
        for t,ref in zip(tasks,lite.baseline.derive()['primary_a']):
            self.assertEqual(t['slot'],ref['slot'])
            self.assertEqual(hashlib.sha256(t['prompt'].encode()).hexdigest(),ref['prompt'])
            self.assertEqual(t['prompt_sha256'],ref['prompt'])
            self.assertEqual(t['fixture_sha256'],ref['fixture'])
            self.assertEqual(t['limit_s'],int(ref['limit_s']))

    def test_publication(self):
        import published
        rows=published.verify()
        self.assertEqual(len(rows),27)
        self.assertEqual(sum(x[4]=="blocked" for x in rows),2)
        self.assertEqual({(x[0],x[2]):int(x[6]) for x in rows if x[4]=="scored"},
                         {("codex","glm"):4,("codex","glimmer"):10,("opencode","glimmer"):9})
        self.assertEqual([x[2] for x in rows if x[3:5]==("L3","accepted")],["glimmer"]*3)

    def test_elapsed_and_recall(self):
        import measures
        import published
        times = list(measures.elapsed(published.verify()))
        self.assertEqual([t[1] for t in times],[8,8])
        self.assertEqual(str(sum(t[2] for t in times)), '5572.42')
        self.assertEqual(str(sum(t[4] for t in times)), '3312.56')
        recall = list(measures.direct(lite.baseline.derive()['direct_b']))
        self.assertEqual(recall[-1], (32768,155.967,39.083))

    def test_plan(self):
        freeze_lite.verify_plan()
        with self.assertRaises(ValueError):
            freeze_lite.check({"finished":2},{})

    def test_scope(self):
        rows=list(lite.rows(True))
        self.assertEqual(len(set(x[:4] for x in rows)),27)
        self.assertEqual(sum(p["budget_s"] for p in lite.campaigns()),198*60)
        self.assertEqual(sum(x[4]=="planned" for x in rows),18)
        self.assertIn("9 of 27",lite.render(rows,True))

    def test_stop(self):
        def state(status,cleanup):
            return lite.pending(dict(session=dict(cleanup=cleanup),rows=[dict(status=status)]))
        for status,cleanup in [("running","verified"),("planned","pending"),("awaiting_grade","verified")]:
            with self.assertRaises(ValueError):
                state(status,cleanup)
        self.assertFalse(state("review","verified"))
        self.assertTrue(state("planned","verified"))

    def test_grading(self):
        card=dict(answer="abc",judge="GPT-6 Codex session",rubric="lite-v1",
                  scores=dict.fromkeys(judge.RUBRIC,1),reasons=dict.fromkeys(judge.RUBRIC,"partial"))
        self.assertEqual(judge.validate(card,"abc"),5)
        with self.assertRaises(ValueError):
            judge.validate(card,"other")
        card["scores"]["scope"]=True
        with self.assertRaises(ValueError):
            judge.validate(card,"abc")

    def test_packet(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"trial"
            packet.prepare(path)
            self.assertIn("synthetic",(path/"manifest.json").read_text())
            self.assertFalse((path/"L3/check.mjs").exists())
            with self.assertRaises(FileExistsError):
                packet.prepare(path)

if __name__=="__main__":
    unittest.main()
