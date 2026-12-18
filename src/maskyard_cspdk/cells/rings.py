from maskyard import Cell
from maskyard.typing import um

from ..routing import expose, place, resolve
from ..tech import SectionName, pdk, section


def racetrack(
    gap,
    radius,
    length_x,
    length_y,
    cross_section,
    length_extension,
    bend="bend_euler",
    p=0.5,
    gap_bot=None,
    gap_top=None,
    double=False,
    open_ring=False,
    straight="straight",
):
    from . import waveguides as wg

    _, w = section(cross_section, None)
    top = gap if gap_top is None else gap_top
    bottom = gap if gap_bot is None else gap_bot
    extension = (
        (radius + 3 if open_ring else 10)
        if length_extension is None
        else length_extension
    )
    if min(gap, top, bottom) < 0.2 or min(length_x, length_y, extension) < 0:
        raise ValueError("Invalid ring dimensions")
    if bend not in ("bend_euler", "bend_circular") or (bend == "bend_circular" and p):
        raise ValueError("Invalid bend or Euler fraction")
    if straight not in ("straight", "straight_strip", "straight_rib"):
        raise ValueError("Unknown bus straight")
    options = {"radius": radius, "cross_section": cross_section}
    if bend == "bend_euler":
        options["p"] = p

    def line(length):
        return getattr(wg, straight), {"length": length, "cross_section": cross_section}

    requests = [(getattr(wg, bend), options), line(length_x + 2 * extension)]
    if length_x:
        requests.append(line(length_x))
    if length_y and not open_ring:
        requests.append(line(length_y))
    curve, bus, *lines = resolve(*requests)
    c = pdk.create_cell()
    low = bottom + w
    high = low + 2 * radius + length_y
    for y, first, last in [(0, "o1", "o4" if open_ring else "o2")] + (
        [(high + w + top, "o3", "o4")] if double else []
    ):
        inst = place(c, bus, -length_x - extension, y)
        expose(c, inst, "o1", first)
        expose(c, inst, "o2", last)
    for y, flip in [(low, False)] + ([] if open_ring else [(high, True)]):
        if length_x:
            place(c, lines[0], -length_x, y)
        right = place(c, curve, 0, y, 0, flip)
        left = place(c, curve, -length_x, y, 2, not flip)
        if open_ring:
            expose(c, left, "o2", "o2")
            expose(c, right, "o2", "o3")
    if not open_ring and length_y:
        for x in (-length_x - radius, radius):
            place(c, lines[-1], x, low + radius, 1)
    return c


@pdk.pcell(ray=True)
def ring_single(
    gap: um = 0.27,
    radius: um = 10.0,
    length_x: um = 4.0,
    length_y: um = 0.6,
    cross_section: SectionName = "strip_cband",
    length_extension: um | None = None,
    bend: str = "bend_euler",
    p: float = 0,
) -> Cell:
    return racetrack(**locals())


@pdk.pcell(ray=True)
def ring_double(
    gap: um = 0.27,
    gap_top: um | None = None,
    gap_bot: um | None = None,
    radius: um = 10.0,
    length_x: um = 0.01,
    length_y: um = 0.01,
    cross_section: SectionName = "strip_cband",
    length_extension: um | None = None,
) -> Cell:
    return racetrack(double=True, **locals())


@pdk.pcell(ray=True)
def coupler_ring(
    length_x: um = 4,
    gap: um = 0.27,
    radius: um = 10,
    bend: str = "bend_euler",
    straight: str = "straight",
    cross_section: SectionName = "strip_cband",
    length_extension: um | None = 10,
) -> Cell:
    return racetrack(
        open_ring=True, length_y=0, p=0.5 if bend == "bend_euler" else 0, **locals()
    )
