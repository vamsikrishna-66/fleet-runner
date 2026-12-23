"""Exercise the real HTTP handler with a disposable Redis on a loopback port."""
import json
import os
import socket
import secrets
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from redis import RedisError


class DispatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        password = secrets.token_hex(16)
        server = subprocess.Popen([
            "redis-server", "--port", str(port), "--bind", "127.0.0.1", "--dir", temp.name,
            "--requirepass", password, "--save", "", "--loglevel", "warning",
        ])
        cls.addClassCleanup(server.wait, 5)
        cls.addClassCleanup(server.terminate)
        with patch.dict(os.environ, REDIS_URL=f"redis://:{password}@127.0.0.1:{port}"):
            from api import API
            import queue_store

        cls.store = queue_store
        # Never clear or exercise a preloaded connection to another database.
        if queue_store.db.connection_pool.connection_kwargs.get("password") != password:
            raise RuntimeError("Expected isolated test database")
        for _ in range(100):
            try:
                if queue_store.db.ping():
                    break
            except RedisError:
                time.sleep(0.02)
        else:
            raise RuntimeError("Redis startup failed")

        class QuietAPI(API):
            def log_message(self, *args):
                pass

        cls.http = ThreadingHTTPServer(("127.0.0.1", 0), QuietAPI)
        thread = threading.Thread(target=cls.http.serve_forever)
        thread.start()
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.http.shutdown)

    def setUp(self):
        self.store.db.flushdb()

    def post(self, task="smoke", key=None):
        client = HTTPConnection(*self.http.server_address, timeout=5)
        headers = {"X-Fleet": "1"}
        if key is not None:
            headers["Idempotency-Key"] = key
        try:
            client.request("POST", "/jobs/" + task, headers=headers)
            response = client.getresponse()
            return response.status, json.loads(response.read())
        finally:
            client.close()

    def test_concurrent_replay(self):
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(lambda _: self.post(key="build-1"), range(32)))
        self.assertEqual(len(set(replies)), 1)
        self.assertEqual(replies[0][0], 202)
        self.assertEqual(self.store.db.llen("fleet:ready"), 1)
        self.assertEqual(len(self.store.history()), 1)

    def test_replay_after_completion(self):
        original = self.post(key="build-2")
        self.store.claim(args=["w1", "secret"])
        self.assertNotIn("token", self.store.history()[0])
        self.store.ack(args=[original[1], "secret", "ok", "done"])
        self.assertEqual(original, self.post(key="build-2"))
        self.assertEqual(self.store.db.llen("fleet:ready"), 0)
        row = self.store.history()[0]
        self.assertEqual(row["state"], "passed")
        self.assertIn("passed done", row["events"][-1])

    def test_conflict(self):
        self.post(key="same")
        self.assertEqual(self.post("slow", "same")[0], 409)
        self.assertEqual(self.store.db.llen("fleet:ready"), 1)

    def test_bad_keys(self):
        for key in ["", "bad key", "x"*129]:
            self.assertEqual(self.post(key=key)[0], 400)
        self.assertEqual(self.store.history(), [])

    def test_unkeyed_and_history_limit(self):
        ids = [self.post()[1] for _ in range(51)]
        self.assertEqual(len(set(ids)), 51)
        self.assertEqual([r["id"] for r in self.store.history()], ids[:0:-1])
