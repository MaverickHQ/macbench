"""Test queued unload and lease reconciliation without oMLX or model operations."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock,patch

from macbench.host import Coordinator
from tools.abcbench import lifecycle,recovery


MODEL="fixture"
READY=dict(active=0,queued=0,loading=0,models=[],resident=0,foreign=0,host="mac",
           permission=True,ac=True,fresh=True,exclusive=True,settings_match=True,
           runtime="omlx",session="same",pressure="normal",local=True,
           timed=360,window=1980,warmup=300,grading=0,headroom=1,disk=11*2**30,available=2)
LOADED=dict(READY,models=[MODEL],resident=8)


class Cleanup(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.host=Coordinator("http://127.0.0.1:8000",Path(tmp.name))
        self.token=self.host.acquire(READY,MODEL,"omlx")
        self.lease=dict(token=self.token,target=recovery.TEMPORARY,source=recovery.ORIGINAL)
        self.io=NS(inflight=False,host="mac",session="same",owner=self.token,
                   read=Mock(return_value=dict(READY,owner=self.token)),
                   engine=Mock(),stop_owned=Mock(),confirmed=True,
                   confirm=Mock(return_value=dict(READY,owner=self.token)))
        self.machine=lifecycle.BatchMachine.__new__(lifecycle.BatchMachine)
        self.machine.host=self.host
        self.machine.device=self.io
        self.machine.model=MODEL
        self.machine.source=recovery.ORIGINAL
        self.machine.target=recovery.TEMPORARY
        self.current=recovery.TEMPORARY
        self.machine.profile=lambda:self.current
        def restore(before,after):
            self.assertEqual(before,self.current)
            self.current=after
        self.machine.change=Mock(side_effect=restore)
        # Keep the real coordinator and transactional store, remove real sleeps.
        cleanup=self.host.cleanup
        self.host.cleanup=lambda *a,**kw:cleanup(*a,sleep=lambda _:None,**kw)

    def retained(self):
        with self.host.store.transaction() as db:
            return db.execute("SELECT token FROM lease").fetchone() is not None

    def fail_original_unload(self):
        self.assertFalse(self.host.cleanup(self.token,lambda t:dict(LOADED,owner=self.token),
                         Mock(side_effect=RuntimeError("HTTP 202")),lambda t:None))
        self.assertTrue(self.retained())

    def test_transport_accepts_only_exact_acknowledgements(self):
        cfg=dict(server=dict(host="127.0.0.1",port=8000),auth=dict(api_key="fixture"))
        for status,body,model,ok in [(200,"ok",MODEL,True),(202,"unloading",MODEL,True),
                                      (202,"ok",MODEL,False),(200,"unloading",MODEL,False),
                                      (202,"unloading","another",False),(500,"ok",MODEL,False)]:
            with self.subTest(status=status,body=body,model=model),patch.object(
                    lifecycle,"read",return_value=cfg),patch.object(
                    lifecycle.http.client,"HTTPConnection") as connection:
                conn=connection.return_value
                resp=conn.getresponse.return_value
                resp.status=status
                resp.read.return_value=json.dumps(dict(status=body,model_id=model)).encode()
                if ok:
                    self.assertEqual(lifecycle.unload_once(MODEL,4),status)
                else:
                    with self.assertRaises(ValueError):
                        lifecycle.unload_once(MODEL,4)
                conn.request.assert_called_once()
                self.assertEqual(conn.request.call_args.args,("POST","/v1/models/fixture/unload"))
                conn.close.assert_called_once()

    def test_delayed_unload_completes_once(self):
        self.io.read.side_effect=[dict(s,owner=self.token) for s in [LOADED]*5+[READY]*3]
        with patch.object(lifecycle,"unload_once",return_value=202) as post,patch.object(
                lifecycle.time,"sleep"):
            self.assertTrue(self.machine.cleanup(self.token,True))
        post.assert_called_once()
        self.machine.change.assert_called_once_with(recovery.TEMPORARY,recovery.ORIGINAL)
        self.assertFalse(self.retained())

    def test_identity_change_while_pending_fails_closed(self):
        self.io.read.side_effect=[dict(s,owner=self.token) for s in
                                  [LOADED]*3+[dict(READY,session="other")]]
        with patch.object(lifecycle,"unload_once",return_value=202) as post:
            self.assertFalse(self.machine.cleanup(self.token,True))
        post.assert_called_once()
        self.assertTrue(self.retained())
        self.machine.change.assert_not_called()

    def test_drain_deadline_no_second_post(self):
        self.io.read.return_value=dict(LOADED,owner=self.token)
        with patch.object(lifecycle,"unload_once",return_value=202) as post,patch.object(
                lifecycle.time,"monotonic",side_effect=[0,1,2,63]):
            with self.assertRaises(ValueError):
                lifecycle.release_owned(self.io,MODEL,self.token,110)
        post.assert_called_once()

    def test_recovery_idempotent_no_unload(self):
        self.fail_original_unload()
        for _ in range(2):
            recovery.reconcile(self.machine,self.lease)
        self.io.engine.request.assert_not_called()
        self.machine.change.assert_called_once_with(recovery.TEMPORARY,recovery.ORIGINAL)
        self.assertFalse(self.retained())

    def test_reject_non_idle_changed_profile_and_session(self):
        self.fail_original_unload()
        for sample in (LOADED,dict(READY,foreign=1),dict(READY,session="later"),dict(READY,queued=1)):
            self.io.read.return_value=dict(sample,owner=self.token)
            with self.assertRaises(ValueError):
                recovery.reconcile(self.machine,self.lease)
        self.io.read.return_value=dict(READY,owner=self.token)
        self.current=dict(recovery.TEMPORARY,max_tokens=100)
        with self.assertRaises(ValueError):
            recovery.reconcile(self.machine,self.lease)
        self.machine.change.assert_not_called()
        self.assertTrue(self.retained())

    def test_reject_wrong_receipt(self):
        self.fail_original_unload()
        with self.assertRaises(ValueError):
            recovery.reconcile(self.machine,dict(self.lease,token="other"))
        self.assertTrue(self.retained())
        self.machine.change.assert_not_called()
