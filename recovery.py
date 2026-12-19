"""Linux integration test using a private disposable Redis and real worker processes."""
import os
import signal
import subprocess
import tempfile
import time
import socket
import secrets
from redis import RedisError


def until(predicate, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except RedisError:
            pass
        time.sleep(0.1)
    raise TimeoutError(predicate)


with tempfile.TemporaryDirectory() as folder:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    password = secrets.token_hex(16)
    os.environ["REDIS_URL"] = f"redis://:{password}@127.0.0.1:{port}"
    from queue_store import db, submit, history, ack

    def start():
        return subprocess.Popen(["redis-server", "--dir", folder, "--port", port, "--bind", "127.0.0.1",
                                 "--requirepass", password, "--appendonly", "yes",
                                 "--appendfsync", "always", "--loglevel", "warning"])

    pool = None
    server = start()
    try:
        until(db.ping)
        slow = submit("slow")
        pool = subprocess.Popen([os.getenv("POOL", "./pool")], start_new_session=True)
        until(lambda: db.hget(slow, "state") == "running")
        token = db.hget(slow, "token")
        os.killpg(pool.pid, signal.SIGKILL)
        pool.wait()
        server.terminate()
        server.wait()
        server = start()
        until(db.ping)
        assert db.hget(slow, "state") == "running"
        retry, failure = submit("retry"), submit("failure")
        pool = subprocess.Popen([os.getenv("POOL", "./pool")], start_new_session=True)
        until(lambda: db.hget(slow, "attempt") == "2")
        assert ack(args=[slow, token, "ok", "stale"]) == 0
        until(lambda: db.hget(slow, "state") == "passed")
        assert db.hmget(retry, "state", "attempt") == ["passed", "2"]
        assert db.hmget(failure, "state", "attempt") == ["failed", "3"]
        assert any("lease expired" in e for e in db.lrange(slow+":events", 0, -1))
        assert not db.zcard("fleet:leases") and not db.llen("fleet:ready")
        assert all("token" not in row for row in history())
        print("PASS restart, lease recovery, stale acknowledgement, retries and final failure")
    finally:
        if pool and pool.poll() is None:
            os.killpg(pool.pid, signal.SIGTERM)
            pool.wait()
        server.terminate()
        server.wait()
