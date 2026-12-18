"""Local HTTPS test client for a running Maskyard deployment."""

import json
import os
import ssl
import time
from pathlib import Path
from urllib.request import Request, urlopen

cert = os.environ.get("CERT_DIR")
tls = ssl.create_default_context(
    cafile=str(Path(cert) / "cert.pem") if cert else "cert.pem"
)


def request(path, params=None):
    body = None if params is None else json.dumps(params).encode()
    req = Request(
        "https://localhost:8443" + path,
        body,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, context=tls, timeout=20) as result:
        return result.read()


def wait_for_build(job, expected="succeeded"):
    for _ in range(240):
        status = json.loads(request("/api/builds/" + job["id"]))
        if status["status"] in ("failed", "succeeded"):
            assert status["status"] == expected, status
            return status
        time.sleep(0.5)
    raise TimeoutError(job)


def submit(name, params):
    return json.loads(request(f"/api/pcells/{name}/builds", params))


def build(name, params, expected="succeeded"):
    return wait_for_build(submit(name, params), expected)
