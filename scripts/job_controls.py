"""Test shared requests, cancellation and explicit retry on an isolated deployment."""

import json
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

from live import request, submit, wait_for_build

length = 73 + secrets.randbelow(200000) / 1000
with ThreadPoolExecutor(4) as pool:
    requests = list(
        pool.map(lambda _: submit("mzi", {"delta_length": length}), range(4))
    )
owners = [r for r in requests if not r.get("shared_with")]
assert len(owners) == 1 and not owners[0]["cached"]
owner = owners[0]["id"]
assert all(r.get("shared_with", r["id"]) == owner for r in requests)
path = f"/api/builds/{owner}"
for _ in range(200):
    status = json.loads(request(path))
    if status["phase"] == "running":
        break
    time.sleep(0.05)
else:
    raise AssertionError("Build never ran")
request(path + "/cancel", {})
for r in requests:
    assert wait_for_build(r, "failed")["phase"] == "cancelled"
retry = wait_for_build(json.loads(request(path + "/retry", {})))
assert retry["id"] != owner
assert retry.get("submission_id") != status["submission_id"]
print("Verified shared job, cancellation and retry", retry["cell_id"])
