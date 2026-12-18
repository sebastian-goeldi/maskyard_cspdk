"""Adapted from CSPDK Si220 under MIT. See LICENSE-CSPDK."""

import math

from maskyard import Cell, kdb, settings
from maskyard.typing import um

from ..geometry import draw, port, snap
from ..tech import _MMI_DEFAULTS, SECTIONS, TECH, SectionName, pdk
from ..validation import check_min


def _side_slab(
    x_body: float,
    x_port: float,
    direction: int,
    y_outer: float,
    width: float,
    width_taper: float,
    length_taper: float,
    offset: float,
    dbu: float,
) -> list[tuple[float, float]]:
    """Slab outline next to the access tapers on one side of the MMI body.

    The slab follows the outermost taper edge at ``offset``: the normal offset of
    the edge is taken at the corner of the body slab and continued with the taper
    slope until it meets the slab of the port straight, as the foundry draws it.
    Everything between the outermost tapers is slab.
    """
    slope = (width_taper - width) / 2 / length_taper
    x_corner = x_body + direction * offset
    edge = y_outer + width_taper / 2 - slope * offset
    y_corner = round((edge + offset * math.hypot(1, slope)) / dbu) * dbu
    y_port = y_outer + width / 2 + offset
    if slope:
        x_vertex = (
            round((x_corner + direction * (y_corner - y_port) / slope) / dbu) * dbu
        )
    else:
        x_vertex = x_corner
    if direction * (x_vertex - x_port) > 0:
        x_vertex = x_port
    return [
        (x_port, -y_port),
        (x_port, y_port),
        (x_vertex, y_port),
        (x_corner, y_corner),
        (x_corner, -y_corner),
        (x_vertex, -y_port),
    ]


def _mmi(
    inputs: int,
    width: um | None,
    width_taper: float,
    length_taper: float,
    length_mmi: float,
    width_mmi: float,
    gap_mmi: float,
    length_straight: float,
    cross_section: SectionName,
    wg_layer: str,
    *,
    width_min: float,
    gap_min: float,
    design_rules: str,
) -> Cell:
    """An MMI with ``inputs`` (1 or 2) input and two output access tapers."""
    xs = SECTIONS[cross_section]
    width = xs.width if width is None else width
    if length_straight < 0:
        raise ValueError("length_straight cannot be negative.")
    if min(length_mmi, length_taper, width_taper, width) <= 0:
        raise ValueError(
            "MMI length, taper dimensions and port width must be positive."
        )
    check_min("MMI width", width, width_min, design_rules)
    check_min("MMI width_taper", width_taper, width_min, design_rules)
    if width_mmi < 2 * width_taper + gap_mmi - 1e-9:
        raise ValueError("width_mmi must accommodate both tapers and gap_mmi.")
    # An odd pitch in database units places the taper centres between grid
    # points. Keep the body edges at the requested gap but centre each access
    # waveguide on its snapped port before drawing either edge.
    check_min("gap_mmi", gap_mmi, gap_min, design_rules)
    y_body = (gap_mmi + width_taper) / 2
    y_port = snap(y_body)
    check_min("MMI access gap", 2 * y_port - width, gap_min, design_rules)
    ys_in = (0.0,) if inputs == 1 else (-y_port, y_port)
    ys_out = (y_port, -y_port)
    x_in = -length_taper - length_straight
    x_out = length_mmi + length_taper + length_straight
    # (x of the body edge, x of the ports, direction away from the body, port ys)
    sides = ((0.0, x_in, -1, ys_in), (length_mmi, x_out, 1, ys_out))

    c = pdk.create_cell()
    draw(
        c,
        [
            (0, -width_mmi / 2),
            (0, width_mmi / 2),
            (length_mmi, width_mmi / 2),
            (length_mmi, -width_mmi / 2),
        ],
        layer=wg_layer,
    )
    for x_body, x_port, direction, ys in sides:
        x_taper = x_body + direction * length_taper
        for y in ys:
            y_base = math.copysign(y_body, y) if y else 0.0
            draw(
                c,
                [
                    (x_body, y_base - width_taper / 2),
                    (x_body, y_base + width_taper / 2),
                    (x_taper, y + width / 2),
                    (x_taper, y - width / 2),
                ],
                layer=wg_layer,
            )
            if length_straight:
                draw(
                    c,
                    [
                        (x_taper, y - width / 2),
                        (x_taper, y + width / 2),
                        (x_port, y + width / 2),
                        (x_port, y - width / 2),
                    ],
                    layer=wg_layer,
                )

    dbu = settings.dbu
    for layer, offset in zip(["SLAB"] if xs.slab else [], [xs.slab]):
        slab = kdb.Region()
        body = kdb.DBox(
            -offset,
            -width_mmi / 2 - offset,
            length_mmi + offset,
            width_mmi / 2 + offset,
        )
        slab.insert(body.to_itype(dbu))
        for x_body, x_port, direction, ys in sides:
            outline = _side_slab(
                x_body,
                x_port,
                direction,
                max(abs(y) for y in ys),
                width,
                width_taper,
                length_taper,
                offset,
                dbu,
            )
            slab.insert(kdb.DPolygon([kdb.DPoint(*p) for p in outline]).to_itype(dbu))
        clip = kdb.DBox(x_in, body.bottom, x_out, body.top).to_itype(dbu)
        draw(c, (slab & kdb.Region(clip)).merged(), layer=layer)

    for _, x_port, direction, ys in sides:
        for y in ys:
            port(
                c,
                f"o{len(c.ports) + 1}",
                cross_section,
                width,
                x_port,
                y,
                180 if direction < 0 else 0,
            )
    return c


def build(inputs, cross_section, length_mmi, gap_mmi, length_straight, **kwargs):
    rib = bool(SECTIONS[cross_section].slab)
    length, gap = _MMI_DEFAULTS[f"{inputs}x2", cross_section.split("_")[-1], rib]
    return _mmi(
        inputs=inputs,
        cross_section=cross_section,
        length_mmi=length if length_mmi is None else length_mmi,
        gap_mmi=gap if gap_mmi is None else gap_mmi,
        length_straight=(5 if rib else 0)
        if length_straight is None
        else length_straight,
        wg_layer="WG",
        width_min=0.35,
        gap_min=0.2,
        design_rules=TECH.design_rules,
        **kwargs,
    )


@pdk.pcell(ray=True)
def mmi1x2(
    width: um | None = None,
    width_taper: um = 1.5,
    length_taper: um = 20.0,
    length_mmi: um | None = None,
    width_mmi: um = 6.0,
    gap_mmi: um | None = None,
    length_straight: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return build(1, **locals())


@pdk.pcell(ray=True)
def mmi1x2_rib(
    width: um | None = None,
    width_taper: um = 1.5,
    length_taper: um = 20.0,
    length_mmi: um | None = None,
    width_mmi: um = 6.0,
    gap_mmi: um | None = None,
    length_straight: um | None = None,
    *,
    cross_section: SectionName = "rib_cband",
) -> Cell:
    return build(1, **locals())


@pdk.pcell(ray=True)
def mmi2x2(
    width: um | None = None,
    width_taper: um = 1.5,
    length_taper: um = 20.0,
    length_mmi: um | None = None,
    width_mmi: um = 6.0,
    gap_mmi: um | None = None,
    length_straight: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return build(2, **locals())


@pdk.pcell(ray=True)
def mmi2x2_rib(
    width: um | None = None,
    width_taper: um = 1.5,
    length_taper: um = 20.0,
    length_mmi: um | None = None,
    width_mmi: um = 6.0,
    gap_mmi: um | None = None,
    length_straight: um | None = None,
    *,
    cross_section: SectionName = "rib_cband",
) -> Cell:
    return build(2, **locals())
