import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.TemporaryDirectory()
os.environ.setdefault("MASKYARD_DATABASE_URL", f"sqlite:///{_tmp.name}/test.db")
if os.getenv("RAY_ADDRESS", "").startswith("ray://"):
    os.environ.setdefault("MASKYARD_RAY_WORKING_DIR", str(Path("src").resolve()))
    os.environ.setdefault(
        "MASKYARD_PCELL_SOURCE_ROOT", os.environ["MASKYARD_RAY_WORKING_DIR"]
    )
import maskyard_cspdk  # noqa: F401


@pytest.fixture(scope="session")
def cluster():
    import ray

    options = {}
    if os.getenv("RAY_ADDRESS", "").startswith("ray://"):
        from maskyard.config import settings

        options["runtime_env"] = settings.ray_runtime_env()
        token = os.getenv("RAY_AUTH_TOKEN") or (
            Path(os.getenv("RAY_AUTH_TOKEN_PATH", Path.home() / ".ray/auth_token"))
            .read_text()
            .strip()
        )
        options["_metadata"] = [("authorization", "Bearer " + token)]
    elif not os.getenv("RAY_ADDRESS"):
        options.update(
            address="local",
            num_cpus=3,
            include_dashboard=False,
            object_store_memory=128000000,
        )
    ray.init(**options)
    yield ray
    ray.shutdown()
