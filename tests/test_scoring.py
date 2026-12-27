import json
import unittest
import tempfile
from pathlib import Path


class Evidence(unittest.TestCase):
    def test_deadline_grid(self):
        from macbench.verdict import classify, CAUSES
        for limit in (30,1200,1800):
            for offset in (-1,0,1):
                trial=dict(limit_ms=limit*1000,handoff_ms=limit*1000+offset,grading_ms=5000)
                for mode in ['native','offline']:
                    self.assertEqual(classify(dict(trial,mode=mode)), 'submitted' if offset<0 else 'timeout')
        for cause in ('qualification','interrupted','timeout','response_exhaustion','transport',
                      'model_rejection','execution','scope','isolation','grading','visual_review',
                      'rejected','accepted'):
            self.assertIn(cause,CAUSES)
            self.assertEqual(json.loads(json.dumps({'cause':cause}))['cause'],cause)
        self.assertEqual(classify({}),'unverified')

    def test_no_transferred_pass(self):
        from macbench.verdict import verdict
        t=dict(limit_ms=100,handoff_ms=90,attempt_id='a',submission='orig',visual=True)
        receipt=dict(submission='orig',attempt_id='a',passed=True)
        grades={key:receipt for key in ['scope','isolation','functional','regression','claims','owner']}
        logs=dict(attempt_id='a',continuous=True,events=[])
        self.assertEqual(verdict(t,grades,logs),'accepted')
        for name in grades:
            bad=dict(grades)
            bad[name]=dict(receipt,submission='other')
            self.assertNotEqual(verdict(t,bad,logs),'accepted')
        self.assertEqual(verdict(t,dict(grades,owner=None),logs),'visual_review')
        self.assertEqual(verdict(t,{},logs),'grading')
        self.assertEqual(verdict(dict(t,handoff_ms=100),grades,logs),'timeout')

    def test_preplan_abort_and_drift(self):
        from macbench.proof import export, verify, diagnostic
        from macbench.protocol import Problem
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            rows=[dict(key='a',repetition=1,outcome='skipped',reason='qualification')]
            target=root/'archive'
            proof=export(target,rows)
            self.assertEqual(verify(target,proof),rows)
            (target/'report.csv').unlink()
            with self.assertRaises(Problem):
                verify(target,proof)
            self.assertEqual(diagnostic(target,proof,root/'new')['rows'],rows)
            self.assertFalse((target/'report.csv').exists())
            (target/'rows.json').write_text('[]')
            with self.assertRaises(Problem):
                verify(target,proof)
            self.assertFalse(diagnostic(target,proof,root/'other')['verified'])
            with self.assertRaises(Problem):
                diagnostic(target,proof,root/'new')

    def test_unmatched_conditions(self):
        from macbench.analysis import compare, counts
        left=dict(profile={'id':'sample-good','digest':'a','model':'good','harness':'fixture'},
                  inputs={'prompt':'same','grader':'v1'},task={'id':'order'},timeout_ms=30000)
        right=dict(left,profile=dict(left['profile'],id='sample-broken',model='broken',digest='b'))
        def pair(other):
            items=[dict(v,key=k,repetition=r,exclusion='planned' if k=='broken' and r==2 else None)
                   for k,v in [('good',left),('broken',other)] for r in [1,2]]
            c=dict(plan=dict(slots=items,mode='offline',policy={'cache':'cold'},factor='model'),
                   slots=[dict(outcome=x) for x in ['accepted','accepted','rejected','excluded']])
            return compare(c,c,'good','broken','model')
        result=pair(right)
        self.assertEqual(result['matched'],1)
        self.assertEqual(result['pairs'][1]['reason'],'planned')
        for field in ('prompt','grader'):
            self.assertEqual(pair(dict(right,inputs=dict(right['inputs'],**{field:'different'})))['matched'],0)
        self.assertEqual(pair(dict(right,profile=dict(right['profile'],harness='other')))['matched'],0)
        self.assertEqual(counts([dict(included='True',outcome='skipped')]),(1,0,0,0))

    def test_intervention_coverage(self):
        from macbench.verdict import verdict
        t=dict(limit_ms=100,handoff_ms=90,attempt_id='a',submission='orig',visual=False)
        receipt=dict(submission='orig',attempt_id='a',passed=True)
        grades={key:receipt for key in ['scope','isolation','functional','regression','claims']}
        logs=dict(attempt_id='a',continuous=True,events=[])
        self.assertEqual(verdict(t,grades,logs),'accepted')
        self.assertEqual(verdict(t,grades,dict(logs,events=['assisted'])),'assisted')
        for gap in (None,dict(logs,continuous=False),dict(logs,attempt_id='b')):
            self.assertEqual(verdict(t,grades,gap),'unverified')
