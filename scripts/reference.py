"""Run from project root in the isolated CSPDK environment."""

import ast
import inspect
import json
from pathlib import Path

from cspdk.si220 import PDK

PDK.activate()
tests = Path("../cspdk/tests")
module = ast.parse((tests / "test_si220_unified_regressions.py").read_text())
skip = next(
    ast.literal_eval(n.value)
    for n in module.body
    if isinstance(n, ast.Assign) and n.targets[0].id == "skip_test"
)
out = Path(".references")
out.mkdir(exist_ok=True)
with Path("docs/coverage.md").open("w") as file:
    print(
        "# Public Si220 registry\n\nPCell | Upstream skipped | Checked-in GDS\n---|---|---",
        file=file,
    )
    for name in sorted(PDK.cells):
        print(
            f"{name} | {'yes' if name in skip else ''} | {'yes' if (tests / 'gds_ref_si220' / f'{name}.gds').exists() else ''}",
            file=file,
        )
    print(
        "\nOther upstream exclusions",
        ", ".join(sorted(skip - set(PDK.cells))),
        file=file,
    )

    print(
        "\nThe registry has 79 PCells. Of the 76 upstream GDS files, 75 share a registry name. The historical coupler_strip is absent from the current registry. See the README for comparison rules.",
        file=file,
    )


def save(name, cell):
    cell.write_gds(out / f"{name}.gds", with_metadata=False)
    (out / f"{name}.json").write_text(
        json.dumps(
            {
                p.name: [p.port_type, *p.dcenter, p.dwidth, p.orientation]
                for p in cell.ports
            }
        )
    )


defaults = {}
for name, pcell in PDK.cells.items():
    save(name, pcell())
    defaults[name] = {
        p.name: p.default
        for p in inspect.signature(pcell).parameters.values()
        if p.default is not inspect.Parameter.empty
    }
(out / "defaults.json").write_text(json.dumps(defaults, default=str))
for name, kwargs in json.loads(
    Path("tests/regression/variants.json").read_text()
).items():
    print(name, flush=True)
    save(name + "_variant", PDK.cells[name](**kwargs))
