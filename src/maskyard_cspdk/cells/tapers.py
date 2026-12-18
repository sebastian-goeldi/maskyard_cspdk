from maskyard import Cell
from maskyard.typing import um

from ..geometry import box, polygon, port
from ..tech import SectionName, pdk, section


def linear(
    length,
    cross_section,
    width1=None,
    width2=None,
    w_slab1=None,
    w_slab2=None,
    ridge=False,
    multimode=False,
):
    xs, a = section(cross_section, width1)
    b = section(cross_section, width2 if width2 is not None or ridge else a)[1]
    if length <= 0:
        raise ValueError("Expected positive length")
    c = pdk.create_cell()

    def shape(layer, start, end):
        polygon(
            c,
            layer,
            [(0, -start / 2), (0, start / 2), (length, end / 2), (length, -end / 2)],
        )

    shape(xs.layer, a, b)
    if ridge:
        shape(
            "SLAB",
            a if w_slab1 is None else w_slab1,
            b + 10 if w_slab2 is None else w_slab2,
        )
    elif xs.slab:
        if multimode:
            shape("SLAB", a + 10, b + 10)
        else:
            box(c, "SLAB", -5, -max(a, b) / 2 - 5, length + 5, max(a, b) / 2 + 5)
    optical = xs.layer == "WG"
    for i, (w, x, d) in enumerate(((a, 0, 180), (b, length, 0)), 1):
        port(
            c,
            ("o" if optical else "e") + str(i),
            cross_section,
            w,
            x,
            0,
            d,
            xs.layer,
            "optical" if optical else "electrical",
        )
    return c


@pdk.pcell(ray=True)
def taper_rib_to_strip(
    length: um = 50.0,
    length_rib: um = 5.0,
    length_strip: um = 5.0,
    width: um | None = None,
    cross_section: SectionName = "rib_cband",
) -> Cell:
    xs, w = section(cross_section, width)
    if not xs.slab or length <= 0 or min(length_rib, length_strip) < 0:
        raise ValueError("Invalid rib transition")
    tip = length_rib + length
    end = tip + length_strip
    h = w / 2
    c = pdk.create_cell()
    box(c, "WG", 0, -h, end, h)
    polygon(
        c,
        "SLAB",
        [
            (0, -h - 5),
            (0, h + 5),
            (length_rib, h + 5),
            (tip, h),
            (tip, -h),
            (length_rib, -h - 5),
        ],
    )
    port(c, "o1", cross_section, w, 0, 0, 180)
    port(c, "o2", cross_section.replace("rib", "strip"), w, end, 0, 0)
    return c


@pdk.pcell(ray=True)
def taper(
    length: um = 10.0,
    width1: um | None = None,
    width2: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(**locals())


@pdk.pcell(ray=True)
def taper_metal(
    length: um = 10.0,
    width1: um = 10,
    width2: um | None = None,
    cross_section: SectionName = "metal_routing",
) -> Cell:
    return linear(**locals())


@pdk.pcell(ray=True)
def taper_mm2sm(
    length: um = 450.0,
    width_mm: um = 10.0,
    width: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(
        length,
        cross_section,
        width_mm,
        width if width is not None else section(cross_section, None)[1],
        multimode=True,
    )


@pdk.pcell(ray=True)
def trans_rib10(
    *,
    length: um = 10,
    width1: um | None = None,
    width2: um | None = None,
    w_slab1: um | None = None,
    w_slab2: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(ridge=True, **locals())


@pdk.pcell(ray=True)
def trans_rib20(
    *,
    length: um = 20,
    width1: um | None = None,
    width2: um | None = None,
    w_slab1: um | None = None,
    w_slab2: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(ridge=True, **locals())


@pdk.pcell(ray=True)
def trans_rib50(
    *,
    length: um = 50,
    width1: um | None = None,
    width2: um | None = None,
    w_slab1: um | None = None,
    w_slab2: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(ridge=True, **locals())


@pdk.pcell(ray=True)
def taper_strip_to_ridge(
    length: um = 10.0,
    width1: um | None = None,
    width2: um | None = None,
    w_slab1: um | None = None,
    w_slab2: um | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return linear(ridge=True, **locals())
