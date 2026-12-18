"""Exercise the live Jobs backend with current Si220 defaults and variants."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from live import build, submit


def check(item):
    name, params = item
    start = time.monotonic()
    result = build(name, params)
    elapsed = time.monotonic() - start
    start = time.monotonic()
    hit = submit(name, params)
    lookup = time.monotonic() - start
    assert hit["cached"] and hit["cell_id"] == result["cell_id"], hit
    assert "submission_id" not in hit
    if not result["cached"]:
        assert result["submission_id"] and result["ray_job_id"]
    print(
        name,
        result["cell_id"],
        "cache" if result["cached"] else "job",
        round(elapsed, 3),
        round(lookup, 3),
        flush=True,
    )


if __name__ == "__main__":
    names = [
        line.split(" |")[0]
        for line in Path("docs/coverage.md").read_text().splitlines()
        if " |" in line and not line.startswith("PCell")
    ]
    variants = json.loads(Path("tests/regression/variants.json").read_text())
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(check, [(name, {}) for name in names] + list(variants.items())))
