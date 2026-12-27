"""No model, oMLX server, credentials or client installation required."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from macbench import interactive
from macbench.interactive import MODELS, omlx

ROOT = Path(__file__).resolve().parents[1]
KEY = 'test-key-only'


class Interactive(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.project = self.home / 'project with spaces'
        self.project.mkdir()
        stack.enter_context(patch.dict(os.environ, {
            'HOME': str(self.home), 'PATH': '/usr/bin:/bin', 'ANTHROPIC_API_KEY': 'unused',
            'ANTHROPIC_AUTH_TOKEN': 'unused', 'ANTHROPIC_BASE_URL': 'https://example.invalid',
            'OPENAI_API_KEY': 'unused', 'CLAUDE_CODE_USE_VERTEX': '1',
            'OPENCODE_CONFIG_CONTENT': 'unused', 'CODEX_HOME': '/unused',
        }, clear=True))
        self.conn = stack.enter_context(patch.object(omlx.http.client, 'HTTPConnection'))
        self.response = self.conn.return_value.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = json.dumps({
            'data': [{'id': value} for value in list(MODELS.values()) + ['team/model-4bit']]
        }).encode()
        self.which = stack.enter_context(patch.object(interactive.shutil, 'which', return_value='/clients/cli'))
        self.exec = stack.enter_context(patch.object(os, 'execve'))
        self.chdir = stack.enter_context(patch.object(os, 'chdir'))
        self.out = io.StringIO()
        stack.enter_context(contextlib.redirect_stdout(self.out))
        stack.enter_context(contextlib.redirect_stderr(self.out))

    def settings(self, host='127.0.0.1', port=8123, fallback=False, key=KEY):
        folder = self.home / '.omlx'
        folder.mkdir(exist_ok=True)
        (folder/'settings.json').write_text(json.dumps(dict(
            server=dict(host=host, port=port), auth=dict(api_key=key), model=dict(model_fallback=fallback))))

    def test_aliases_and_project_without_settings(self):
        for client in interactive.CLIENTS:
            for alias, model in MODELS.items():
                self.assertEqual(interactive.main([client,alias,str(self.project),'--offline']),0)
                self.assertIn(f'{client} · {model} · {self.project}',self.out.getvalue())
        self.assertEqual(interactive.main(['--model','team/model-4bit','--offline']),0)
        self.assertIn('claude · team/model-4bit · '+str(Path.cwd()),self.out.getvalue())
        self.which.assert_not_called()
        self.conn.assert_not_called()
        self.exec.assert_not_called()
        self.assertEqual(list(self.home.iterdir()),[self.project])

    def test_reject_invalid_invocations(self):
        for args in ([],['glimmer','--offline','--check'],['--model','a','-m','b'],
                     ['glimmer','x','y'],['bad id'],['../site'],['glimmer',str(self.home/'absent')]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                interactive.main(['claude',*args])
            self.assertEqual(exc.exception.code,2)
        self.conn.assert_not_called()
        self.exec.assert_not_called()

    def test_check_only(self):
        self.settings()
        self.assertEqual(interactive.main(['claude','-m','glimmer','--check']),0)
        self.conn.assert_called_once_with('127.0.0.1',8123,timeout=8)
        self.conn.return_value.request.assert_called_once_with('GET','/v1/models',headers={'Authorization':'Bearer '+KEY})
        self.conn.return_value.close.assert_called_once()
        self.exec.assert_not_called()
        self.chdir.assert_not_called()
        self.assertNotIn(KEY,self.out.getvalue())
        self.assertFalse((self.home/'.macbench').exists())

    def test_fail_closed(self):
        self.assertEqual(interactive.main(['claude','glimmer']),3)
        for options in (dict(host='remote.invalid'),dict(host='0.0.0.0'),dict(port=0),
                        dict(port=True),dict(fallback=True),dict(key='')):
            self.settings(**options)
            self.assertEqual(interactive.main(['codex','glimmer']),3)
        self.settings()
        self.which.return_value=None
        self.assertEqual(interactive.main(['opencode','cascade']),3)
        self.conn.assert_not_called()
        self.exec.assert_not_called()

    def test_server_errors_do_not_leak_or_redirect(self):
        self.settings()
        for status,body in [(302,b''),(401,KEY.encode()),(200,b'not json'),(200,b'{}'),(200,b'{"data":[]}')]:
            self.response.status=status
            self.response.read.return_value=body
            self.assertEqual(interactive.main(['opencode','glimmer']),3)
        self.conn.return_value.request.side_effect=OSError(KEY)
        self.assertEqual(interactive.main(['claude','glimmer']),3)
        self.assertNotIn(KEY,self.out.getvalue())
        self.exec.assert_not_called()

    def handoff(self,client,model):
        self.settings()
        interactive.main([client,model,str(self.project)])
        self.chdir.assert_called_with(self.project)
        exe,cmd,env=self.exec.call_args.args
        self.assertEqual(exe,cmd[0])
        self.assertNotIn(KEY,str(cmd)+self.out.getvalue())
        self.assertNotIn('unused',str(env))
        self.assertEqual(os.environ['OPENAI_API_KEY'],'unused')
        return cmd,env

    def test_claude_manual_and_local(self):
        cmd,env=self.handoff('claude','glimmer')
        self.assertIn('--bare',cmd)
        self.assertIn('--strict-mcp-config',cmd)
        self.assertIn('manual',cmd)
        self.assertEqual(env['ANTHROPIC_API_KEY'],KEY)
        self.assertEqual(env['ANTHROPIC_BASE_URL'],'http://127.0.0.1:8123')
        self.assertNotIn('CLAUDE_CODE_USE_VERTEX',env)
        for tier in ('HAIKU','SONNET','OPUS'):
            self.assertEqual(env['ANTHROPIC_DEFAULT_'+tier+'_MODEL'],MODELS['glimmer'])

    def test_codex_responses_and_separate_state(self):
        cmd,env=self.handoff('codex','cascade')
        self.assertIn('model_providers.omlx.wire_api="responses"',cmd)
        self.assertIn('model_providers.omlx.base_url="http://127.0.0.1:8123/v1"',cmd)
        self.assertIn('workspace-write',cmd)
        self.assertIn('on-request',cmd)
        self.assertEqual(env['OMLX_API_KEY'],KEY)
        _,other=self.handoff('codex','glimmer')
        self.assertNotEqual(other['CODEX_HOME'],env['CODEX_HOME'])

    def test_opencode_uses_an_environment_reference(self):
        cmd,env=self.handoff('opencode','team/model-4bit')
        self.assertIn('--standalone',cmd)
        self.assertEqual(env['OMLX_API_KEY'],KEY)
        path=Path(env['XDG_CONFIG_HOME'])/'opencode/opencode.json'
        self.assertNotIn(KEY,path.read_text())
        data=json.loads(path.read_text())
        self.assertEqual(data['model'],'omlx/team/model-4bit')
        self.assertEqual(data['providers']['omlx']['env'],['OMLX_API_KEY'])
        self.assertEqual(data['providers']['omlx']['settings']['baseURL'],'http://127.0.0.1:8123/v1')
        self.assertFalse(path.stat().st_mode & 0o077)

    def test_checkout_entry_from_unrelated_directory(self):
        command = [sys.executable, '-IB', str(ROOT/'bin/macbench')]
        for args in (['--version'],['doctor','--target','reader','--json'],['claude','glimmer','.','--offline']):
            call=subprocess.run([*command,*args],cwd=self.project,text=True,capture_output=True,timeout=10)
            self.assertEqual(call.returncode,0,call.stderr)
            if '--json' in args:
                self.assertEqual(json.loads(call.stdout)['data']['loads'],0)
            if '--offline' in args:
                self.assertIn(str(self.project),call.stdout)
        self.assertFalse((self.home/'.macbench').exists())
