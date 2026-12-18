from maskyard import Cell, settings
from maskyard.typing import um

from ..geometry import box, snap
from ..routing import expose, place, resolve
from ..tech import SectionName, pdk, section


def build(length, gap, cross_section, rib_only=False):
    from .waveguides import bend_s, straight

    xs, w = section(cross_section, None)
    if gap < 0.2 or (rib_only and not xs.slab):
        raise ValueError("Check gap and rib selection")
    dx, dy = (16.0, 3.5) if xs.slab else (10.0, 4.0)
    if length is None:
        length = 14.5 if cross_section == "strip_cband" else 20.0
    pitch = round((gap + w) / settings.dbu)
    lower = (round(dy / settings.dbu) - pitch) // 2
    upper = round(dy / settings.dbu) - pitch - lower
    core, lo, hi = resolve(
        (straight, {"length": length, "cross_section": cross_section}),
        *(
            (bend_s, {"size": (dx, h * settings.dbu), "cross_section": cross_section})
            for h in (lower, upper)
        ),
    )
    c = pdk.create_cell()
    for y, arm, bottom in [(0, lo, True), (pitch * settings.dbu, hi, False)]:
        place(c, core, 0, y)
        expose(c, place(c, arm, 0, y, 2, not bottom), "o2", "o1" if bottom else "o2")
        expose(c, place(c, arm, length, y, 0, bottom), "o2", "o4" if bottom else "o3")
    if xs.slab:
        b = c.bbox().to_dtype(settings.dbu).enlarged(xs.slab)
        box(c, "SLAB", b.left, b.bottom, b.right, b.top)
    return c


@pdk.pcell(ray=True)
def ysplitter(
    cross_section: SectionName = "strip_cband",
    length: um = 40.0,
    output_pitch: um = 20.0,
) -> Cell:
    from .waveguides import bend_s

    xs, w = section(cross_section, None)
    if xs.slab or length <= 0 or output_pitch < w + 0.2:
        raise ValueError("Invalid Y-splitter dimensions")
    arm = bend_s.get_cell(
        bend_s.remote(
            size=(length, snap(output_pitch / 2)), cross_section=cross_section
        )
    )
    c = pdk.create_cell()
    upper = place(c, arm)
    expose(c, upper, "o1", "o1")
    expose(c, upper, "o2", "o2")
    expose(c, place(c, arm, mirror=True), "o2", "o3")
    return c


@pdk.pcell(ray=True)
def coupler(
    length: um | None = None, gap: um = 0.27, cross_section: SectionName = "strip_cband"
) -> Cell:
    return build(**locals())


@pdk.pcell(ray=True)
def coupler_rib(
    length: um | None = None, gap: um = 0.27, cross_section: SectionName = "rib_cband"
) -> Cell:
    return build(rib_only=True, **locals())
