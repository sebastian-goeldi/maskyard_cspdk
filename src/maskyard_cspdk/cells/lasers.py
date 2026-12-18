"""Run 50 laser placement adapted from CSPDK Si220."""

from maskyard import Cell, settings
from maskyard.typing import um

from ..geometry import arc, box, concatenate, extrude, polygon, port
from ..routing import expose, place, resolve
from ..tech import pdk


def site(tip_length, half, replace=False, grating_height=None):
    from .containers import die, die_half
    from .grating_couplers import grating_coupler_focusing_apodized as focusing
    from .mmis import mmi1x2

    if not 0 < tip_length <= 2000:
        raise ValueError("Tip must fit in the trench")
    requests = [(die_half if half else die, {})]
    if replace or grating_height is not None:
        requests.append((focusing, {}))
    if grating_height is not None:
        requests.append((mmi1x2, {}))
    frame, *children = resolve(*requests)
    c = pdk.create_cell()
    place(c, frame)
    f = frame.bbox().left * settings.dbu + 2000
    output = f + 278.61
    for layer, left, bottom, right, top in [
        ("LASER_TRENCH", -2000, -750, 0, 750),
        ("LASER_EXCLUSION", -2275, -1000, 278.61, 1000),
        ("LASER_AREA", -1000, -89.012, 0, 160.988),
        ("LASER_WG", -1000, -1, 0, 1),
        ("LASER_CONTACT", -1631.831, 333.702, -300.091, 582.354),
        ("LASER_CONTACT", -1631.831, -521.49, -300.091, -272.838),
        ("LASER_CONTACT", -1631.344, -272.838, -1530.208, 140),
        ("LASER_CONTACT", -1530.208, 20, -50, 140),
        ("LASER_CONTACT", -1530.208, -126, -50, -20),
    ]:
        box(c, layer, f + left, bottom, f + right, top)
    # Probe polarity labels, 70 um high, rotated clockwise.
    for glyph in [
        [
            (42, -238),
            (28, -224),
            (28, -210),
            (42, -210),
            (42, -217),
            (49, -224),
            (56, -217),
            (56, -196),
            (0, -196),
            (0, -182),
            (70, -182),
            (70, -224),
            (56, -238),
        ],
        [
            (0, 182),
            (0, 196),
            (42, 224),
            (0, 224),
            (0, 238),
            (70, 238),
            (70, 224),
            (28, 196),
            (70, 196),
            (70, 182),
        ],
    ]:
        polygon(c, "LASER_CONTACT", [(f - 1285 + x, y) for x, y in glyph])
    if grating_height is None:
        port(c, "o1", "strip_cband", 0.45, output, 0, 0)
    else:
        gc, mmi = children
        comb = place(c, mmi, output - 20, 1.57, 2)
        expose(c, comb, "o1", "o1")
        output = comb.get_port("o2").dx
        span = grating_height - 63.14
        if span <= 0 or grating_height + gc.bbox().top * settings.dbu > 2450:
            raise ValueError("Invalid grating height")
        expose(c, place(c, gc, output - 60, grating_height), "o2", "o2")
        route = concatenate(arc(30, -90, 0.5, 187), span, arc(30, 90, 0.5, 187))
        extrude(c, "WG", route + [output - 60, grating_height], 0.45)
    tip = f - tip_length
    polygon(
        c,
        "WG",
        [
            (tip, -0.11),
            (tip, 0.11),
            (f, 0.11),
            (output, 0.225),
            (output, -0.225),
            (f, -0.11),
        ],
    )
    if replace:
        gc = place(c, children[0], tip - 100)
        if gc.bbox().left < frame.bbox().left:
            raise ValueError("Grating outside die")
        expose(c, gc, "o2", "o2")
        polygon(
            c,
            "WG",
            [(tip - 100, -0.225), (tip - 100, 0.225), (tip, 0.11), (tip, -0.11)],
        )
    return c


@pdk.pcell(ray=True)
def laser_half(tip_length: um = 100.0) -> Cell:
    return site(half=True, replace=False, **locals())


@pdk.pcell(ray=True)
def laser_half_or_gc(tip_length: um = 100.0) -> Cell:
    return site(half=True, replace=True, **locals())


@pdk.pcell(ray=True)
def laser_half_with_gc(tip_length: um = 100.0, grating_height: um = 800.0) -> Cell:
    return site(half=True, replace=False, **locals())


@pdk.pcell(ray=True)
def laser_full(tip_length: um = 100.0) -> Cell:
    return site(half=False, replace=False, **locals())


@pdk.pcell(ray=True)
def laser_full_or_gc(tip_length: um = 100.0) -> Cell:
    return site(half=False, replace=True, **locals())


@pdk.pcell(ray=True)
def laser_full_with_gc(tip_length: um = 100.0, grating_height: um = 800.0) -> Cell:
    return site(half=False, replace=False, **locals())
