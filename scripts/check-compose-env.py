"""Run with uv run --no-project --with podman-compose==1.3.0 python scripts/check-compose-env.py."""

import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

defaults = {
    "RAY_CPUS": "4",
    "OBJECT_STORE_BYTES": "536870912",
    "RAY_SHM": "1gb",
    "DASHBOARD_URL": "http://localhost:8265",
}
custom = {
    "RAY_CPUS": "6",
    "OBJECT_STORE_BYTES": "268435456",
    "RAY_SHM": "2gb",
    "DASHBOARD_URL": "http://custom",
}

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    env_file = root / "test.env"
    # Capture the exact argv from the real entrypoint without starting a cluster.
    ray = root / "ray"
    ray.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    ray.chmod(0o700)
    for overrides in ({}, custom):
        expected = defaults | overrides
        env_file.write_text(
            "POSTGRES_PASSWORD=dummy\nRAY_AUTH_TOKEN=dummy2\n"
            + "".join(f"{k}={v}\n" for k, v in overrides.items())
        )
        # Run the full Compose normalization and interpolation pipeline. Only
        # the provider's engine version probe needs a stand-in for this check.
        config = subprocess.check_output(
            [
                "podman-compose",
                "--podman-path",
                "/usr/bin/echo",
                "--env-file",
                str(env_file),
                "-f",
                "compose.yaml",
                "config",
            ],
            env={"PATH": os.environ["PATH"], "HOME": tmp},
            text=True,
        )
        services = yaml.safe_load(config)["services"]
        worker = services["ray"]
        web = services["web"]["environment"]
        assert web["MASKYARD_BUILD_BACKEND"] == "ray_jobs"
        assert web["MASKYARD_RAY_JOBS_ADDRESS"] == "http://ray:8265"
        assert "RAY_ADDRESS" not in web
        assert worker["shm_size"] == expected["RAY_SHM"]
        assert (
            f"DASHBOARD_URL={expected['DASHBOARD_URL']}" in services["web"]["command"]
        )
        for service in ("web", "ray"):
            values = services[service]["environment"]
            assert (
                values["PGPASSWORD"]
                == services["db"]["environment"]["POSTGRES_PASSWORD"]
                == "dummy"
            )
            assert values["RAY_AUTH_TOKEN"] == "dummy2"
        assert services["pgadmin"]["environment"]["PGPASSWORD"] == "dummy"
        args = subprocess.check_output(
            worker["command"],
            env={"PATH": f"{tmp}:/usr/bin:/bin", **worker["environment"]},
            text=True,
        ).splitlines()
        assert f"--num-cpus={expected['RAY_CPUS']}" in args
        assert f"--object-store-memory={expected['OBJECT_STORE_BYTES']}" in args
        print(*args[-3:])
