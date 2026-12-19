import subprocess
import sys
import time
import uuid
from redis import RedisError
from queue_store import claim, ack


def run(slot):
    while True:
        try:
            token = uuid.uuid4().hex
            job = claim(args=[slot, token])
            if not job:
                time.sleep(0.3)
                continue
            key, task, attempt = job
            print(slot, key, task, attempt, flush=True)
            try:
                proc = subprocess.run([sys.executable, "checks.py", task, str(attempt)],
                                      capture_output=True, text=True, timeout=9)
                status = "ok" if proc.returncode == 0 else "error"
                detail = (proc.stdout + proc.stderr).strip()[-500:]
            except subprocess.TimeoutExpired:
                status, detail = "error", "test timed out"
            accepted = ack(args=[key, token, status, detail])
            print(key, status, detail, "ack", accepted, flush=True)
        except RedisError as error:
            print(slot, error, file=sys.stderr, flush=True)
            time.sleep(1)


if __name__ == "__main__":
    run(sys.argv[1])
