"""Build two hierarchical circuits concurrently on a local Ray cluster."""

import os
from pathlib import Path

import ray


def main():
    output = Path("example-output").resolve()
    output.mkdir(exist_ok=True)
    os.environ["MASKYARD_DATABASE_URL"] = f"sqlite:///{output / 'circuits.db'}"

    # Load Si220 settings before Maskyard.
    from maskyard_cspdk.registry import cells  # isort: skip

    from maskyard.engine import session_context

    ray.init(
        address="local",
        num_cpus=3,
        include_dashboard=False,
        object_store_memory=128000000,
    )
    try:
        jobs = {
            "mzi": cells["mzi"].remote(delta_length=20.0),
            "ring_single": cells["ring_single"].remote(length_x=6.25),
        }
        with session_context():
            for name, ref in jobs.items():
                circuit = cells[name].get_cell(ref)
                print(
                    name,
                    len(circuit.instances),
                    "instances",
                    [p.name for p in circuit.ports],
                )
                for extension in ("gds", "oas"):
                    circuit.write(output / f"{name}.{extension}")
    finally:
        ray.shutdown()


if __name__ == "__main__":
    main()
