"""Slice 08 synthetic-only local memory tests; no model, network or private ingestion."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import hashlib
import json
import os
import sqlite3
import unittest

from satelligence_memory import MemoryStore, MemoryDenied, CompletedTurn

NOW = 1_800_000_000

def turn(key="turn-a", conversation="chat-a", user="Remember cobalt and cedar",
         assistant="Cobalt and cedar are your synthetic code words."):
    return CompletedTurn(conversation, key, user, assistant, "lm-studio-local",
                         "mtech-local", "complete")

class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.root=Path(self.tmp.name).resolve()
        self.db=self.root/"memory.sqlite"
        self.now=NOW
        self.clock=lambda: self.now
        self.store=MemoryStore.enroll(self.db,clock=self.clock)
    def tearDown(self):
        self.tmp.cleanup()
    def reopen(self):
        return MemoryStore(self.db,clock=self.clock)
    def enable(self,workspace="workspace-a",days=7):
        return self.store.enable_from_host(workspace,days)
    def save(self,s,t=None,retain=True):
        return self.store.save_completed(s,t or turn(),retain=retain)
    def test_default_disabled_no_implicit_enrollment(self):
        with self.assertRaises(MemoryDenied):self.store.open_session_from_host("workspace-a")
        missing=self.root/"missing.sqlite"
        with self.assertRaises(MemoryDenied):MemoryStore(missing,clock=self.clock)
        self.assertFalse(missing.exists())
        with self.assertRaises(MemoryDenied):MemoryStore.enroll(self.db,clock=self.clock)
    def test_explicit_retention_and_provenance(self):
        s=self.enable()
        for v in (False,None,1,"yes"):
            with self.subTest(v=v),self.assertRaises(MemoryDenied):
                self.save(s,retain=v)
        r=self.save(s)
        self.assertEqual(r["source"]["conversationId"],"chat-a")
        self.assertEqual(r["source"]["turnId"],"turn-a")
        self.assertEqual(r["source"]["provider"],"lm-studio-local")
        self.assertEqual(r["source"]["model"],"mtech-local")
        self.assertEqual(r["createdAt"],NOW)
        self.assertEqual(r["expiresAt"],NOW+7*86400)
        self.assertEqual(len(r["sha256"]),64)
        self.assertTrue(r["untrustedData"])
        self.assertEqual(self.store.search(s,"cobalt")["items"][0]["record"],r)
        self.assertEqual(self.store.history(s,"chat-a")["items"],[r])
    def test_durable_reopen_revokes_previous_session(self):
        s=self.enable();r=self.save(s)
        new=self.reopen()
        current=new.open_session_from_host("workspace-a")
        self.assertNotEqual(current.epoch,s.epoch)
        with self.assertRaises(MemoryDenied):self.store.search(s,"cobalt")
        with self.assertRaises(MemoryDenied):self.store.save_completed(s,turn("b"),retain=True)
        self.assertEqual(new.search(current,"cobalt")["items"][0]["record"],r)
    def test_cross_workspace_and_database_isolation(self):
        a=self.enable();self.save(a)
        b=self.enable("workspace-b");self.save(b,turn(user="amber",assistant="amber"))
        self.assertEqual(self.store.search(b,"cobalt")["items"],[])
        self.assertEqual(self.store.search(a,"amber")["items"],[])
        self.assertEqual(self.store.history(b,"chat-a")["items"][0]["user"],"amber")
        forged=replace(a,workspace="workspace-b")
        with self.assertRaises(MemoryDenied):self.store.export_from_host(forged)
        other=MemoryStore.enroll(self.root/"other.sqlite",clock=self.clock)
        other.enable_from_host("workspace-a",7)
        with self.assertRaises(MemoryDenied):other.search(a,"cobalt")
    def test_only_complete_local_text_turns(self):
        s=self.enable()
        for change in ({"status":"incomplete"},{"status":"failed"},{"status":"cancelled"},
                       {"provider":"cloud"},{"model":"http://outside"},
                       {"user":""},{"assistant":"\0"},{"assistant":"\ud800"},
                       {"assistant":"x"*8193},{"conversation_id":"../other"},{"turn_id":"bad/id"}):
            with self.subTest(change=repr(change)),self.assertRaises(MemoryDenied):
                self.save(s,replace(turn(),**change))
        self.assertEqual(self.store.search(s,"cobalt")["items"],[])
    def test_idempotence_conflict_and_no_ttl_extension(self):
        s=self.enable();first=self.save(s)
        self.now+=100
        self.assertEqual(self.save(s),first)
        with self.assertRaises(MemoryDenied):
            self.save(s,turn(assistant="Changed answer"))
        self.assertEqual(len(self.store.history(s,"chat-a")["items"]),1)
    def test_retention_expiry_and_policy_shortening(self):
        s=self.enable(days=10);self.save(s)
        self.now+=86400
        s=self.enable(days=2)
        self.assertEqual(self.store.history(s,"chat-a")["items"][0]["expiresAt"],NOW+2*86400)
        s=self.enable(days=20)
        self.assertEqual(self.store.history(s,"chat-a")["items"][0]["expiresAt"],NOW+2*86400)
        self.now=NOW+2*86400
        self.assertEqual(self.store.search(s,"cobalt")["items"],[])
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM turns").fetchone()[0],0)
    def test_clock_rollback_denies_reads_and_retention(self):
        s=self.enable();self.save(s)
        self.now+=100;self.store.search(s,"cobalt")
        self.now-=1
        with self.assertRaises(MemoryDenied):self.reopen().search(s,"cobalt")
        with self.assertRaises(MemoryDenied):self.save(s,turn("b"))
        # Erasure remains possible even when the clock cannot be trusted.
        self.assertEqual(self.store.disable_and_clear_from_host("workspace-a"),1)
        self.now=NOW+101
        with self.assertRaises(MemoryDenied):self.store.open_session_from_host("workspace-a")
    def test_deterministic_unicode_rank_and_query_not_persisted(self):
        s=self.enable()
        self.save(s,turn("a",user="CAFÉ Ｃｅｄａｒ",assistant="cobalt"))
        self.now+=1
        self.save(s,turn("b",user="cedar",assistant="cedar"))
        self.now+=1
        self.save(s,turn("c",user="cafeteria",assistant="no match"))
        result=self.store.search(s,"café cedar")
        self.assertEqual([x["record"]["source"]["turnId"] for x in result["items"]],["a","b"])
        self.assertEqual([x["score"] for x in result["items"]],[2,1])
        self.assertTrue(result["untrustedData"])
        query="UNSAVED_SEARCH_SENTINEL"
        self.store.search(s,query)
        self.assertNotIn(query.encode(),self.db.read_bytes())
    def test_bounded_search_history_and_export(self):
        s=self.enable()
        for i in range(4):
            self.save(s,turn(str(i),user="cobalt",assistant="z"*4000))
        result=self.store.search(s,"cobalt",limit=2,max_bytes=6000)
        self.assertEqual(result["matched"],4)
        self.assertEqual(len(result["items"]),1)
        self.assertEqual(result["omitted"],3)
        self.assertLessEqual(len(json.dumps(result,ensure_ascii=False,separators=(",",":")).encode()),6000)
        hist=self.store.history(s,"chat-a",limit=2,max_bytes=6000)
        self.assertEqual(len(hist["items"]),1)
        self.assertEqual(hist["omitted"],3)
        raw=self.store.export_from_host(s)
        self.assertEqual(len(json.loads(raw)["records"]),4)
        self.assertNotIn(str(self.root),raw.decode())
        with self.assertRaises(MemoryDenied):self.store.export_from_host(s,max_bytes=4096)
        for limit,budget in ((True,4096),(0,4096),(11,4096),(1,512),(1,65537)):
            with self.assertRaises(MemoryDenied):self.store.search(s,"cobalt",limit=limit,max_bytes=budget)
    def test_delete_turn_conversation_disable_and_reenroll(self):
        a=self.enable();b=self.enable("workspace-b")
        self.save(a);self.save(a,turn("b"));self.save(a,turn("c","chat-b"))
        self.save(b)
        self.assertTrue(self.store.delete_turn_from_host(a,"chat-a","turn-a"))
        self.assertFalse(self.store.delete_turn_from_host(a,"chat-a","turn-a"))
        self.assertEqual(self.store.delete_conversation_from_host(a,"chat-a"),1)
        self.assertEqual(self.store.disable_and_clear_from_host("workspace-a"),1)
        with self.assertRaises(MemoryDenied):self.store.search(a,"cobalt")
        new=self.enable()
        self.assertEqual(self.store.search(new,"cobalt")["items"],[])
        self.assertEqual(len(self.store.search(b,"cobalt")["items"]),1)
        with self.assertRaises(MemoryDenied):self.store.search(a,"cobalt")
    def test_invalid_policy_and_query(self):
        for ws,days in (("bad/path",7),("a",0),("a",91),("a",True)):
            with self.assertRaises(MemoryDenied):self.store.enable_from_host(ws,days)
        s=self.enable()
        for q in ("","...",True,"\0","x"*513," ".join("word"+str(i) for i in range(17))):
            with self.assertRaises(MemoryDenied):self.store.search(s,q)
    def test_workspace_quota_and_concurrent_duplicate(self):
        s=self.enable()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.reopen().save_completed(s,turn(),retain=True),range(4)))
        self.assertTrue(all(r==results[0] for r in results))
        for i in range(1,128):
            self.save(s,turn("t"+str(i)))
        with self.assertRaises(MemoryDenied):self.save(s,turn("overflow"))
        self.assertEqual(json.loads(self.store.export_from_host(s))["count"],128)
        self.assertTrue(self.store.delete_turn_from_host(s,"chat-a","turn-a"))
        self.save(s,turn("overflow"))
    def test_workspace_byte_cap_independent_of_turn_count(self):
        session=self.enable()
        for i in range(85):
            self.save(session,turn(str(i),user="x"*4096,assistant="y"*8192))
        with self.assertRaises(MemoryDenied):
            self.save(session,turn("overflow",user="x"*4096,assistant="y"*8192))
        self.assertEqual(json.loads(self.store.export_from_host(session))["count"],85)
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT sum(bytes) FROM turns").fetchone()[0],85*12288)
        self.assertTrue(self.store.delete_turn_from_host(session,"chat-a","0"))
        self.save(session,turn("overflow",user="x"*4096,assistant="y"*8192))

    def test_total_byte_cap_serialized_across_workspaces(self):
        a=self.enable();b=self.enable("workspace-b")
        with patch("satelligence_memory._MAX_TOTAL_BYTES",100):
            self.save(a,turn(user="x"*20,assistant="y"*40))
            self.save(b,turn(user="z"*20,assistant="q"*20))
            with self.assertRaises(MemoryDenied):
                self.save(b,turn("overflow",user="a",assistant="b"))
            self.assertEqual(self.store.disable_and_clear_from_host("workspace-a"),1)
            self.save(b,turn("overflow",user="a",assistant="b"))

    def test_denied_request_preserves_clock_and_prunes_expiry(self):
        old=self.enable(days=1);self.save(old)
        self.now+=86400
        with self.assertRaises(MemoryDenied):
            self.store.open_session_from_host("not-enabled")
        with closing(sqlite3.connect(self.db)) as c:
            self.assertEqual(c.execute("SELECT count(*) FROM turns").fetchone()[0],0)
        self.now-=1
        with self.assertRaises(MemoryDenied):
            self.store.search(old,"cobalt")

    def test_store_registry_cap(self):
        for i in range(16):self.enable("ws"+str(i))
        with self.assertRaises(MemoryDenied):self.enable("ws16")
        self.store.disable_and_clear_from_host("ws0")
        self.enable("ws16")
    def test_schema_drift_and_corrupt_record_fail_closed(self):
        s=self.enable();self.save(s)
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("UPDATE turns SET assistant='changed'");c.commit()
        with self.assertRaises(MemoryDenied):self.store.search(s,"cobalt")
        with self.assertRaises(MemoryDenied):self.store.export_from_host(s)
        # Deleting corrupt content remains possible without returning it.
        self.assertEqual(self.store.disable_and_clear_from_host("workspace-a"),1)
        with closing(sqlite3.connect(self.db)) as c:
            c.execute("CREATE TABLE unknown(id INTEGER)");c.commit()
        with self.assertRaises(MemoryDenied):self.reopen()
    def test_corrupt_retention_metadata_fails_closed(self):
        s=self.enable(days=7);self.save(s)
        for sql,params in (
            ("UPDATE turns SET expires=?", (NOW+8*86400,)),
            ("UPDATE turns SET created=?,expires=?", (NOW+10,NOW+86400)),
        ):
            with closing(sqlite3.connect(self.db)) as c:
                c.execute(sql,params);c.commit()
            with self.assertRaises(MemoryDenied):self.store.search(s,"cobalt")
            with self.assertRaises(MemoryDenied):self.store.export_from_host(s)
            with self.assertRaises(MemoryDenied):self.save(s)
            with closing(sqlite3.connect(self.db)) as c:
                c.execute("UPDATE turns SET created=?,expires=?",(NOW,NOW+7*86400));c.commit()
        self.assertEqual(self.store.search(s,"cobalt")["matched"],1)
        self.assertEqual(self.store.disable_session_and_clear_from_host(s),1)

    def test_storage_path_rejects_windows_stream_and_device_names(self):
        from satelligence_memory import _path
        for name in ("base:alternate.sqlite","NUL.sqlite","COM1.sqlite","LPT9.sqlite"):
            with self.subTest(name=name),self.assertRaises(MemoryDenied):
                _path(self.root/name)

    def test_interrupted_sqlite_write_recovers_prior_committed_record(self):
        import subprocess,sys
        s=self.enable();record=self.save(s)
        script=("import sqlite3,sys,os; c=sqlite3.connect(sys.argv[1]); "
                "c.execute('BEGIN IMMEDIATE'); c.execute('UPDATE turns SET assistant=?',('partial',)); "
                "os._exit(19)")
        p=subprocess.run([sys.executable,"-I","-S","-c",script,str(self.db)],timeout=10)
        self.assertEqual(p.returncode,19)
        self.assertEqual(self.reopen().search(s,"cobalt")["items"][0]["record"],record)

    def test_hardlinked_store_rejected(self):
        link=self.root/"link.sqlite"
        os.link(self.db,link)
        try:
            with self.assertRaises(MemoryDenied):self.reopen()
        finally:link.unlink()
    def test_retention_state_has_no_auto_private_ingestion(self):
        sentinel=self.root/"existing-chat.txt";sentinel.write_text("PRIVATE_NOT_IMPORTED")
        s=self.enable()
        self.assertEqual(json.loads(self.store.export_from_host(s))["count"],0)
        self.assertNotIn(b"PRIVATE_NOT_IMPORTED",self.db.read_bytes())

if __name__=="__main__":
    unittest.main(verbosity=2)
