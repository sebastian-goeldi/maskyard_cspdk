"""Adapted from CSPDK Si220 under MIT. See LICENSE-CSPDK."""

import math

from maskyard import Cell, settings
from maskyard.typing import deg, um

from ..geometry import dbu, draw, port
from ..routing import expose, place, resolve
from ..tech import SECTIONS, TECH, SectionName, pdk
from ..validation import check_min


@pdk.pcell(ray=True)
def heater(
    length: um = 200.0,
    width: um = 2.0,
    lead_length: um = 50.0,
    lead_width: um = 50.0,
    pad_size: tuple[float, float] = (100.0, 100.0),
    pad_pitch: um = 120.0,
    pad_taper_length: um = 30.0,
    layer_heater: str = "HEATER",
    layer_pad: str = "PAD",
) -> Cell:
    """Return a heater filament with a contact pad at each end.

    Drawn like the Cornerstone ``Heater`` cell, which the defaults reproduce. The
    filament runs along x from 0 to ``length``, centred on y = 0, so it sits on a
    waveguide placed on the x axis. At each end a lead fans out from the filament
    (``width`` wide) to ``lead_width`` over ``lead_length``; it is drawn on both
    the heater and the pad layer so the two overlap. A taper of
    ``pad_taper_length`` then widens the lead to the pad. As on the foundry cell,
    a disc of radius ``width / 2`` sits on the inner corner where each lead
    leaves the filament. The two contacts on GDS 41, including the leads,
    must stay at least 10 um apart.

    Args:
        length: filament length (um).
        width: filament width (um).
        lead_length: length of the lead from the filament to the pad taper (um).
        lead_width: width of the lead at the pad taper (um).
        pad_size: pad width and height (um).
        pad_pitch: distance between the pad centres (um), centred on the filament.
        pad_taper_length: length of the taper from the lead to the pad (um); 0
            puts the pad directly on the lead and requires their edges to overlap.
        layer_heater: filament layer.
        layer_pad: pad layer.
    """
    pad_width, pad_height = pad_size
    if min(width, lead_width, lead_length, pad_width, pad_height) <= 0:
        raise ValueError("Heater width, lead dimensions and pad size must be positive")
    if pad_taper_length < 0:
        raise ValueError("pad_taper_length must be non-negative")

    # The gap varies linearly along each lead and taper, so its minimum is
    # at the filament, at the lead-to-taper junction or at the pads.
    gap = min(length - 2 * width, length - width - lead_width, pad_pitch - pad_width)
    if layer_pad == "PAD":
        check_min(
            "gap between heater contacts", gap, TECH.pad_gap_min, TECH.design_rules
        )
    elif gap <= 0:
        raise ValueError("Heater contacts must be separate")

    y_stub = width / 2
    y_lead = y_stub + lead_length
    y_pad = y_lead + pad_taper_length
    radius = width / 2

    c = pdk.create_cell()
    draw(
        c,
        [(0, -y_stub), (0, y_stub), (length, y_stub), (length, -y_stub)],
        layer=layer_heater,
    )
    for sign, x_end, pin, name in ((1, 0.0, "l", "e1"), (-1, length, "r", "e2")):
        x_lead = x_end + sign * width / 2
        x_pad = length / 2 - sign * pad_pitch / 2
        if dbu(y_pad) == dbu(y_lead):
            left = max(x_lead - lead_width / 2, x_pad - pad_width / 2)
            right = min(x_lead + lead_width / 2, x_pad + pad_width / 2)
            if dbu(left) >= dbu(right):
                raise ValueError(
                    "Heater pad and lead must overlap without a pad taper. "
                    "Adjust pad_pitch or increase pad_taper_length."
                )
        lead = [
            (x_end, y_stub),
            (x_end + sign * width, y_stub),
            (x_lead + sign * lead_width / 2, y_lead),
            (x_lead - sign * lead_width / 2, y_lead),
        ]
        corner = (x_end + sign * width, y_stub)
        round_corner = [
            (
                corner[0] + radius * math.cos(math.radians(2.5 * i)),
                corner[1] + radius * math.sin(math.radians(2.5 * i)),
            )
            for i in range(144)
        ]
        draw(c, lead, layer=layer_heater)
        draw(c, round_corner, layer=layer_heater)
        draw(c, lead, layer=layer_pad)
        if pad_taper_length:
            draw(
                c,
                [
                    (x_lead - lead_width / 2, y_lead),
                    (x_lead + lead_width / 2, y_lead),
                    (x_pad + pad_width / 2, y_pad),
                    (x_pad - pad_width / 2, y_pad),
                ],
                layer=layer_pad,
            )
        draw(
            c,
            [
                (x_pad - pad_width / 2, y_pad),
                (x_pad - pad_width / 2, y_pad + pad_height),
                (x_pad + pad_width / 2, y_pad + pad_height),
                (x_pad + pad_width / 2, y_pad),
            ],
            layer=layer_pad,
        )

        port(
            c,
            name,
            "metal_routing",
            pad_width,
            x_pad,
            y_pad + pad_height,
            90,
            layer_pad,
            "electrical",
        )
    c.info["length"] = length
    return c


def filament(c, x0, x1, y, width, layer, taper, via, cross_section, orientations):
    from ..geometry import box

    box(c, layer, x0, y - width / 2, x1, y + width / 2)
    if via is None:
        return
    for prefix, x, s, d in zip(("l", "r"), (x0, x1), (-1, 1), orientations):
        if d is None and cross_section.endswith("cband"):
            d = 90
        x_pad = x + s * taper
        draw(
            c,
            [(x, y - width / 2), (x, y + width / 2), (x_pad, y + 5), (x_pad, y - 5)],
            layer,
        )
        ref = place(c, via, x_pad + s * 10, y)
        for p in via.ports:
            if d is None or p.orientation == d % 360:
                expose(c, ref, p.name, prefix + "_" + p.name)


def heated(
    length,
    length_undercut_spacing,
    length_undercut,
    length_straight,
    length_straight_input,
    with_undercut,
    port_orientation1,
    port_orientation2,
    cross_section,
):
    from ..geometry import box
    from .vias import via_stack_heater_mtop
    from .waveguides import straight

    period = length_undercut + length_undercut_spacing
    if period <= 0 or length < 2 * length_straight_input:
        raise ValueError("Invalid undercut dimensions")
    count = int((length - 2 * length_straight_input) // period)
    edge = (length - count * period) / 2
    if not 0 <= length_straight <= edge:
        raise ValueError("Invalid lead length")
    wg, via = resolve(
        (straight, {"length": length, "cross_section": cross_section}),
        (via_stack_heater_mtop, {}),
    )
    c = pdk.create_cell()
    guide = place(c, wg)
    for label in ("o1", "o2"):
        expose(c, guide, label, label)
    if with_undercut:
        offset = 2 + SECTIONS[cross_section].width / 2
        for i in range(count):
            x = edge + i * period
            for s in (-1, 1):
                box(c, "SLAB", x, s * offset, x + length_undercut, s * (offset + 6.5))
    filament(
        c,
        length_straight,
        length - length_straight,
        0,
        2.5,
        "HEATER",
        5,
        via,
        cross_section,
        (port_orientation1, port_orientation2),
    )
    return c


def meander(
    length,
    heater_width,
    spacing,
    cross_section,
    layer_heater,
    via_stack,
    n,
    port_orientation1,
    port_orientation2,
    radius,
):
    from ..routing import line_bank, route, select_pcell
    from . import vias
    from . import waveguides as wg

    if not n or n % 2 != 1 or n < 1:
        raise ValueError("Expected an odd positive row count")
    r = radius or SECTIONS[cross_section].radius
    w = round(length / n / (2 * settings.dbu)) * (2 * settings.dbu)
    requests = [(wg.bend_euler, {"radius": r, "cross_section": cross_section})]
    if via_stack:
        requests.append((select_pcell(vias, via_stack), {}))
    curve, *via = resolve(*requests)
    extras = [1.5 * r * i for i in range(n)]
    lines = line_bank(wg.straight, cross_section, [w, 15.0, spacing, 2 * r, *extras])
    c = pdk.create_cell()
    for i in range(n):
        place(c, lines[w], 0, i * spacing)
    for i in range(1, n, 2):
        for x, y, d, e in [
            (w, (i - 1) * spacing, 0, extras[i - 1]),
            (0, (i + 1) * spacing, 2, extras[n - i - 1]),
        ]:
            route(c, x, y, d, [e, "R", "L", "L", spacing, "L", 2 * r, e], curve, lines)
    expose(c, place(c, lines[15], -15), "o1", "o1")
    expose(c, place(c, lines[15], w, (n - 1) * spacing), "o2", "o2")
    filament(
        c,
        0,
        w,
        spacing * (n // 2),
        heater_width,
        layer_heater,
        10,
        via[0] if via else None,
        cross_section,
        (port_orientation1, port_orientation2),
    )
    return c


@pdk.pcell(ray=True)
def straight_heater_metal(
    length: um = 320.0,
    length_undercut_spacing: um = 6.0,
    length_undercut: um = 30.0,
    length_straight: um = 0.1,
    length_straight_input: um = 15.0,
    with_undercut: bool = False,
    port_orientation1: int | None = None,
    port_orientation2: int | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return heated(**locals())


@pdk.pcell(ray=True)
def straight_heater_meander(
    length: um = 320.0,
    heater_width: um = 2.5,
    spacing: um = 2,
    cross_section: SectionName = "strip_cband",
    layer_heater: str = "HEATER",
    via_stack: str | None = "via_stack_heater_mtop",
    n: int | None = 3,
    port_orientation1: deg | None = None,
    port_orientation2: deg | None = None,
    radius: um | None = None,
) -> Cell:
    return meander(**locals())
