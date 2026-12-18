"""Adapted from CSPDK Si220 under MIT. See LICENSE-CSPDK."""

from maskyard import Cell, kdb, settings
from maskyard.typing import um

from ..geometry import draw, port
from ..tech import SECTIONS, SectionName, pdk

CROSSING_PROFILES: dict[tuple[str, str], tuple[tuple[float, float], ...]] = {
    ("cband", "strip"): (
        (4.62, 0.225),
        (4.235, 0.219),
        (3.85, 0.3),
        (3.465, 0.6),
        (3.08, 0.667),
        (2.695, 0.685),
        (2.31, 0.709),
        (1.925, 0.8),
        (1.54, 0.794),
        (1.155, 0.924),
        (0.924, 0.924),
    ),
    ("oband", "strip"): (
        (4.235, 0.2),
        (3.85, 0.3),
        (3.465, 0.6),
        (3.08, 0.584),
        (2.695, 0.584),
        (2.31, 0.653),
        (1.925, 0.714),
        (1.54, 0.85),
        (1.155, 0.925),
        (0.962, 0.962),
    ),
    ("cband", "rib"): (
        (9.62, 0.225),
        (4.62, 0.225),
        (4.235, 0.4),
        (3.85, 0.452),
        (3.465, 0.7),
        (3.08, 0.672),
        (2.695, 0.658),
        (2.31, 0.654),
        (1.925, 0.7),
        (1.54, 0.725),
        (1.155, 0.825),
        (0.844, 0.844),
    ),
    ("oband", "rib"): (
        (9.62, 0.2),
        (4.62, 0.2),
        (4.235, 0.36),
        (3.85, 0.5),
        (3.465, 0.595),
        (3.08, 0.603),
        (2.695, 0.6),
        (2.31, 0.689),
        (1.925, 0.728),
        (1.54, 0.725),
        (1.155, 0.825),
        (0.845, 0.845),
    ),
}


def build(cross_section, length_straight):
    """Draw four equal arms from a distance and half-width profile."""
    xs = SECTIONS[cross_section]
    profile = CROSSING_PROFILES[
        cross_section.split("_")[-1], "rib" if xs.slab else "strip"
    ]
    layer = xs.layer
    if length_straight < 0:
        raise ValueError("length_straight must be non-negative")
    end, half_width = profile[0]
    if length_straight:
        end += length_straight
        profile = ((end, half_width), *profile)

    # One quarter: down the left side of the south arm to the corner, then out
    # along the bottom side of the west arm. Rotating it by -90 deg three times
    # gives the other quarters.
    quarter = [(-hw, -d) for d, hw in profile]
    quarter += [(-d, -hw) for d, hw in reversed(profile[:-1])]
    points = []
    for _ in range(4):
        points += quarter
        quarter = [(y, -x) for x, y in quarter]

    c = pdk.create_cell()
    draw(c, points, layer=layer)
    for i, (x, y, orientation) in enumerate(
        ((-end, 0, 180), (0, end, 90), (end, 0, 0), (0, -end, 270)), 1
    ):
        port(c, f"o{i}", cross_section, xs.width, x, y, orientation)
    if xs.slab:
        core = kdb.Region(c.shapes(pdk.layer(layer)))
        draw(c, core.sized(round(5 / settings.dbu)) & kdb.Region(core.bbox()), "SLAB")
    return c


@pdk.pcell(ray=True)
def crossing(
    cross_section: SectionName = "strip_cband", length_straight: um = 0.0
) -> Cell:
    return build(**locals())


@pdk.pcell(ray=True)
def crossing_rib(
    cross_section: SectionName = "rib_cband", length_straight: um = 0.0
) -> Cell:
    return build(**locals())
