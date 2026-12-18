"""Layout labels rendered with KLayout's built-in font."""

from maskyard import Cell, kdb, settings
from maskyard.typing import um

from ..routing import place, resolve
from ..tech import pdk


@pdk.pcell(ray=True)
def text_rectangular(
    text: str = "abc", size: um = 3, justify: str = "left", layer: str = "LBL"
) -> Cell:
    generator = kdb.TextGenerator.default_generator()
    # Preserve the original five-pixel cap height and six-pixel line pitch.
    cap_height = generator.glyph(ord("H")).bbox().height() * generator.dbu()
    mag = 5 * size / cap_height
    labels = kdb.Region()
    for row, line in enumerate(text.upper().splitlines()):
        glyphs = generator.text(line, settings.dbu, mag)
        labels += glyphs.moved(0, -round(row * 6 * size / settings.dbu))

    c = pdk.create_cell()
    if not labels.is_empty():
        bounds = labels.bbox()
        anchor = {
            "left": bounds.left,
            "center": bounds.center().x,
            "right": bounds.right,
        }[justify]
        c.shapes(pdk.layer(layer)).insert(labels.moved(-anchor, 0))
    return c


@pdk.pcell(ray=True)
def text_rectangular_multi_layer(
    text: str = "abc",
    layers: tuple[str, ...] = ("WG", "SLAB"),
    text_pcell: str = "text_rectangular",
    size: um = 3,
    justify: str = "left",
) -> Cell:
    from ..registry import cells

    text_rectangular = cells["text_rectangular"]

    if text_pcell != "text_rectangular":
        raise ValueError("Expected rectangular font")
    children = resolve(
        *[
            (
                text_rectangular,
                {"text": text, "size": size, "justify": justify, "layer": l},
            )
            for l in layers
        ]
    )
    c = pdk.create_cell()
    for child in children:
        place(c, child)
    return c
