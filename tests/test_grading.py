from pathlib import Path
import sys
import tempfile
import unittest


class Clients(unittest.TestCase):
    def test_local_only_clients(self):
        from macbench.adapters import qualify_local
        from macbench.proof import sha
        binary=Path(sys.executable).resolve()
        for client,version,route in [('claude','2.1.358','/v1/messages'),('codex','0.180.0','/v1/responses'),
                                     ('opencode','2.6.6','/v1/chat/completions')]:
            pin=dict(client=client,path=str(binary),binary=sha(binary.read_bytes()),version=version,model='test')
            reply=dict(pin,isolated=True,writable=True,local=True,tools=['read','edit'],fallback=False,
                       relay='http://127.0.0.1:9001',requests=[dict(model='test',route=route,http=200,errors=0)])
            self.assertEqual(qualify_local(pin,reply),'pass')
            for delta in (dict(model='other'),dict(requests=[]),dict(local=None),dict(fallback=True),
                          dict(rail=False,relay='https://remote'),dict(tools=[]),dict(writable=False),
                          dict(version='1'),dict(binary='unknown'),dict(path='other'),
                          dict(requests=[dict(reply['requests'][0],model='other')])):
                with self.subTest(client=client,delta=delta):
                    self.assertTrue(qualify_local(pin,dict(reply,**delta)).startswith(client+':'))


    def test_strict_handoff(self):
        from macbench.results import classify,records
        grade=dict(candidate='a'*64,passed=True,checks=dict(gangster=dict(checked=935,wrong=0),
                                                        mcu=dict(checked=79,wrong=0)))
        event=dict(started=True,elapsed=1199.999,handoff=1199.999,grade=grade,submission='a'*64,
                   terminal='submitted',coverage=True,interventions=0,claims=True,isolated=True)
        self.assertTrue(classify(event)['unassisted'])
        for change in (dict(coverage=False),dict(interventions=None),dict(interventions=1),dict(claims=None)):
            self.assertFalse(classify(dict(event,**change))['unassisted'])
        for outcome,change in [('accepted',{}),('timeout',dict(handoff=1200,elapsed=1200,diagnostic=grade)),
                ('rejected',dict(grade=dict(grade,passed=False,checks=dict(grade['checks'],mcu=dict(checked=79,wrong=1))))),
                ('infrastructure',dict(terminal='infrastructure',handoff=None)),
                ('interrupted',dict(terminal='interrupted',handoff=None)),
                ('ungraded',dict(grade=None)),('skipped',dict(started=False,handoff=None,terminal='skipped'))]:
            e=dict(event,**change)
            self.assertEqual(classify(e)['outcome'],outcome)
            report=records(e)
            self.assertEqual(report,records(e))
            self.assertEqual(report['attempted'],int(e['started']))
            self.assertIn(outcome,report['csv'])
