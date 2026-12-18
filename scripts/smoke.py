"""Verify live HTTPS cache, authenticated Ray Jobs, tasks, exports and retry."""

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from live import build, request, submit, wait_for_build

token_path = os.getenv("RAY_AUTH_TOKEN_PATH")
token = os.getenv("RAY_AUTH_TOKEN") or (
    Path(token_path).read_text().strip() if token_path else sys.stdin.readline().strip()
)
assert token


def dashboard(path):
    req = Request(
        "http://127.0.0.1:8265" + path, headers={"Authorization": "Bearer " + token}
    )
    with urlopen(req, timeout=10) as result:
        return json.load(result)


def check_metrics():
    def grafana(path):
        with urlopen("http://127.0.0.1:3000/api/" + path, timeout=5) as response:
            return json.load(response)

    for attempt in range(45):
        try:
            assert dashboard("/api/prometheus_health")["result"]
            info = dashboard("/api/grafana_health")["data"]
            uid = info["dashboardUids"]["default"]
            assert grafana(f"dashboards/uid/{uid}")["dashboard"]["panels"]
            source = grafana("datasources/name/Prometheus")["uid"]
            query = f"datasources/proxy/uid/{source}/api/v1/query?query="
            samples = grafana(query + "ray_node_cpu_utilization")["data"]["result"]
            if any(
                row["metric"].get("SessionName") == info["sessionName"]
                for row in samples
            ):
                return
        except OSError:
            if attempt == 44:
                raise
        time.sleep(2)
    raise AssertionError("No CPU metrics for the current Ray session")


check_metrics()
assert b"ring_single" in request("/build")
assert b"Build history" in request("/builds")
try:
    submit("straight", {"cross_section": "unknown"})
except HTTPError as exc:
    assert exc.code == 422
else:
    raise AssertionError("Invalid cross-section accepted")
failed = build("straight", {"length": -2}, "failed")
retry = json.loads(request("/api/builds/" + failed["id"] + "/retry", {}))
assert wait_for_build(retry, "failed")["submission_id"] != failed["submission_id"]
ring = build("ring_single", {"length_x": 6.25})
cached = submit("ring_single", {"length_x": 6.25, "gap": 0.27})
assert cached["cached"] and "submission_id" not in cached
assert cached["cell_id"] == ring["cell_id"]
for suffix in ("", "/layout", "/layout/geometry", "/download/gds", "/download/oas"):
    assert request(f"/cells/{ring['cell_id']}" + suffix)
via = build("via_stack_heater_mtop", {})
for name, record, state in [
    ("straight", failed, "FAILED"),
    ("ring_single", ring, "FINISHED"),
    ("via_stack_heater_mtop", via, "FINISHED"),
]:
    if record["cached"]:
        continue
    path = "/api/jobs/" + record["submission_id"]
    info = dashboard(path)
    assert info["status"] == ("SUCCEEDED" if state == "FINISHED" else "FAILED")
    assert info["job_id"] == record["ray_job_id"]
    assert dashboard(path + "/logs")["logs"]
    for _ in range(40):
        tasks = dashboard(
            "/api/v0/tasks?filter_keys=job_id&filter_predicates=%3D&filter_values="
            + info["job_id"]
        )["data"]["result"]["result"]
        if any(
            t["worker_id"]
            and t["name"] == "maskyard_cspdk." + name
            and t["state"] == state
            and t["job_id"] == info["job_id"]
            for t in tasks
        ):
            break
        time.sleep(0.5)
    else:
        raise AssertionError(f"Missing worker event for {name}")
print("Verified HTTPS builds, exports and Ray Jobs for ring", ring["cell_id"])
