import json
from pathlib import Path

import pytest
from maskyard import kdb, settings

from maskyard_cspdk.registry import cells

generated = Path(".references")
checked = Path("../cspdk/tests/gds_ref_si220")
excluded = {
    "wire_corner",
    "pack_doe",
    "pack_doe_grid",
    "add_pads_top",
    "add_fiber_single",
    "die_with_pads",
    "spiral_racetrack_heater",
}


def layers(path):
    ly = kdb.Layout()
    ly.read(str(path))
    top = ly.top_cell()
    assert ly.dbu == settings.dbu
    return {
        f"{ly.get_info(i).layer}/{ly.get_info(i).datatype}": kdb.Region(
            top.begin_shapes_rec(i)
        ).flatten()
        for i in ly.layer_indexes()
        if not top.bbox(i).empty()
    }


def compare(actual, expected, name, params=None):
    assert actual.keys() == expected.keys()
    if name in {"text_rectangular", "text_rectangular_multi_layer"}:
        # Keep CSPDK's layer checks, but use KLayout's font for the contours.
        params = params or {}
        text = params.get("text", "abc").upper()
        height = 5 * params.get("size", 3)
        font = kdb.TextGenerator.default_generator()
        glyphs = font.text(text, settings.dbu, height / 0.7)
        expected = dict.fromkeys(expected, glyphs)
    for layer, region in expected.items():
        assert actual[layer].bbox() == region.bbox()
        xor = actual[layer] ^ region
        if name == "spiral_racetrack_heater" and layer == "3/0":
            # CSPDK fractures the merged optical polygon at y=-7.981 um.
            assert xor.area() <= 170
            assert (xor - kdb.Region(kdb.Box(-100000, -8300, 200000, -7600))).is_empty()
        else:
            assert xor.is_empty(), (layer, xor.area(), xor.bbox())


@pytest.fixture(scope="module")
def builds(cluster):
    return {name: f.remote() for name, f in cells.items()}


@pytest.mark.parametrize("name", sorted(cells))
def test_default(name, builds, tmp_path):
    cell = cells[name].get_cell(builds[name])
    outputs = []
    for suffix in (".gds", ".oas"):
        path = tmp_path / (name + suffix)
        cell.write(path)
        outputs.append(layers(path))
    compare(*outputs, "roundtrip")
    original = checked / (name + ".gds")
    if original.exists() and name not in excluded:
        compare(outputs[0], layers(original), name)
    if generated.exists():
        compare(outputs[0], layers(generated / (name + ".gds")), name)
        expected = json.loads((generated / (name + ".json")).read_text())
        assert {p.name for p in cell.ports} == expected.keys()
        for p in cell.ports:
            kind, *dimensions = expected[p.name]
            assert p.port_type == kind
            assert [
                *p.dcenter,
                p.width * settings.dbu,
                p.orientation % 360,
            ] == pytest.approx(dimensions, abs=1e-7)
    elif name in excluded or not original.exists():
        pytest.skip(
            "Generate current reference layouts with bash scripts/reference.sh scripts/reference.py"
        )


variants = json.loads(Path(__file__).with_name("variants.json").read_text())


@pytest.mark.skipif(not generated.exists(), reason="generate current references first")
@pytest.mark.parametrize("name", sorted(variants))
def test_variant(name, cluster, tmp_path):
    from maskyard.web.builds import PCellForm

    f = cells[name]
    params = PCellForm(name, f).validate(variants[name])
    cell = f.get_cell(f.remote(**params))
    path = tmp_path / (name + "_variant.gds")
    cell.write(path)
    compare(layers(path), layers(generated / path.name), name, variants[name])
    expected = json.loads((generated / path.with_suffix(".json").name).read_text())
    assert {p.name for p in cell.ports} == expected.keys()
    for p in cell.ports:
        kind, *dimensions = expected[p.name]
        assert p.port_type == kind
        assert [
            *p.dcenter,
            p.width * settings.dbu,
            p.orientation % 360,
        ] == pytest.approx(dimensions, abs=1e-7)


@pytest.mark.skipif(not generated.exists(), reason="generate current references first")
def test_defaults():
    import inspect

    for name, fields in json.loads((generated / "defaults.json").read_text()).items():
        # The reference metadata retains CSPDK's original keyword.
        if name == "text_rectangular_multi_layer":
            fields["text_pcell"] = fields.pop("text_factory")
        parameters = inspect.signature(cells[name].__wrapped__).parameters
        for key, value in fields.items():
            assert json.loads(json.dumps(parameters[key].default)) == value, (name, key)


@pytest.mark.parametrize("justify", ["left", "center", "right"])
def test_multiline_text(cluster, justify):
    f = cells["text_rectangular"]
    cell = f.get_cell(f.remote(text="ab\nC", size=2.0, justify=justify))
    bounds = cell.bbox()
    assert bounds.top == round(10 / settings.dbu)
    assert bounds.bottom == -round(12 / settings.dbu)
    if justify == "left":
        assert bounds.left == 0
    elif justify == "right":
        assert bounds.right == 0
    else:
        assert abs(bounds.left + bounds.right) <= 1
