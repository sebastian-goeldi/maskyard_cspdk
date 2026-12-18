from maskyard import Cell
from maskyard.typing import deg, um

from ..geometry import bend, path, s_curve
from ..tech import SectionName, pdk


def line(length, cross_section, width, npoints=2):
    if length < 0 or npoints < 2:
        raise ValueError("Invalid straight")
    return path([(0, 0), (length, 0)], cross_section, width)


@pdk.pcell(ray=True)
def straight(
    length: um = 10,
    cross_section: SectionName = "strip_cband",
    width: um | None = None,
    npoints: int = 2,
) -> Cell:
    return line(**locals())


@pdk.pcell(ray=True)
def straight_strip(
    length: um = 10,
    cross_section: SectionName = "strip_cband",
    width: um | None = None,
    npoints: int = 2,
) -> Cell:
    return line(**locals())


@pdk.pcell(ray=True)
def straight_rib(
    length: um = 10, cross_section: SectionName = "rib_cband", width: um | None = None
) -> Cell:
    return line(**locals())


@pdk.pcell(ray=True)
def straight_metal(
    length: um = 10,
    cross_section: SectionName = "metal_routing",
    width: um | None = None,
) -> Cell:
    return line(**locals())


@pdk.pcell(ray=True)
def bend_euler(
    radius: um | None = None,
    angle: deg = 90,
    p: float = 0.5,
    width: um | None = None,
    cross_section: SectionName = "strip_cband",
    allow_min_radius_violation: bool = False,
) -> Cell:
    return bend(npoints=None, **locals())


@pdk.pcell(ray=True)
def bend_circular(
    radius: um | None = None,
    angle: deg = 90,
    npoints: int | None = None,
    width: um | None = None,
    cross_section: SectionName = "strip_cband",
    allow_min_radius_violation: bool = False,
) -> Cell:
    return bend(p=0, follow=True, **locals())


@pdk.pcell(ray=True)
def bend_metal(
    radius: um | None = None,
    angle: deg = 90,
    width: um | None = None,
    cross_section: SectionName = "metal_routing",
) -> Cell:
    return bend(p=0, npoints=None, allow_min_radius_violation=True, **locals())


@pdk.pcell(ray=True)
def bend_s(
    size: tuple[float, float] = (11, 1.8),
    cross_section: SectionName = "strip_cband",
    width: um | None = None,
    allow_min_radius_violation: bool = False,
) -> Cell:
    return s_curve(**locals())


@pdk.pcell(ray=True)
def bend_s_metal(
    size: tuple[float, float] = (11, 1.8),
    cross_section: SectionName = "metal_routing",
    width: um | None = None,
    allow_min_radius_violation: bool = True,
) -> Cell:
    return s_curve(**locals())


def corner(cross_section, width, radius, layer=None, with_corner90_ports=True, mode=0):
    from ..geometry import box, extrude, polygon, port
    from ..tech import section

    xs, w = section(cross_section, width)
    layer = layer or xs.layer
    r = radius or w
    a = w / 2
    b = w * 2**0.5
    c = pdk.create_cell()
    pins = [(0, 0, 180, w), (r, r, 90, w)]
    if mode == 0:
        box(c, layer, -a, -a, a, a)
        pins = [(-a, 0, 180, w), (0, a, 90, w)]
    elif mode == 1:
        polygon(c, layer, [(0, -a), (r + a, r), (r + a, r + b), (-b, -a)])
        if not with_corner90_ports:
            pins = [(-b / 2, -a, 270, b), (r + a, r + b / 2, 0, b)]
    else:
        extrude(c, layer, [(0, 0), (r / 2, 0), (r, r / 2), (r, r)], w, 90)
    for i, (x, y, d, pin_width) in enumerate(pins, 1):
        port(c, f"e{i}", cross_section, pin_width, x, y, d, layer, "electrical")
    return c


@pdk.pcell(ray=True)
def wire_corner(
    cross_section: SectionName = "metal_routing",
    width: um | None = None,
    radius: um | None = None,
) -> Cell:
    return corner(mode=0, **locals())


@pdk.pcell(ray=True)
def wire_corner45(
    cross_section: SectionName = "metal_routing",
    radius: um = 10,
    width: um | None = None,
    layer: str | None = None,
    with_corner90_ports: bool = True,
) -> Cell:
    return corner(mode=1, **locals())


@pdk.pcell(ray=True)
def wire_corner45_straight(
    width: um | None = None,
    radius: um | None = None,
    cross_section: SectionName = "metal_routing",
) -> Cell:
    return corner(mode=2, **locals())
