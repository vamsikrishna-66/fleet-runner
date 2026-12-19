"""Allowlisted local test fixtures with reproducible fault injection."""
import json
import sys
import time

task, attempt = sys.argv[1:]
if task == "slow":
    time.sleep(6)
if task == "failure" or (task == "retry" and attempt == "1"):
    sys.exit("injected assertion failure")
sample = {"attempt": int(attempt), "task": task, "symbols": ["λ", None, False]}
assert json.loads(json.dumps(sample)) == sample
print("JSON round trip passed")
