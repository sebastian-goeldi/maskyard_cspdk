from pathlib import Path

from maskyard_cspdk.registry import cells
from maskyard_cspdk.tech import SECTIONS
from maskyard_cspdk.web import app


def test_inventory():
    names = {
        row.split(" |")[0]
        for row in Path("docs/coverage.md").read_text().splitlines()
        if " |" in row and not row.startswith("PCell")
    }
    assert cells.keys() == names == app.state.pcell_forms.keys()
    assert SECTIONS["rib_oband"].minimum == 25
    assert SECTIONS["strip_cband"].width == 0.45


def test_text_pcell_label():
    fields = app.state.pcell_forms["text_rectangular_multi_layer"]
    assert next(p.label for p in fields if p.name == "text_pcell") == "Text PCell"
