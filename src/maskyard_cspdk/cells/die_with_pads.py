from maskyard import Cell, settings
from maskyard.typing import um

from ..geometry import arc, box, concatenate, extrude
from ..routing import expose, place, resolve, select_pcell
from ..tech import SECTIONS, SectionName, pdk


def build(
    size,
    ngratings,
    npads,
    grating_pitch,
    pad_pitch,
    grating_coupler,
    cross_section,
    pad,
    layer_floorplan,
    edge_to_pad_distance,
    edge_to_grating_distance,
    with_loopback,
    pad_size,
    pad_offset_x,
    loopback_radius,
):
    from . import containers, grating_couplers

    jobs = [(select_pcell(containers, pad), {"size": pad_size} if pad_size else {})]
    if grating_coupler and ngratings:
        jobs.append(
            (
                select_pcell(grating_couplers, grating_coupler),
                {"cross_section": cross_section},
            )
        )
    contact, *gratings = resolve(*jobs)
    c = pdk.create_cell()
    w, h = size
    box(c, layer_floorplan, -w / 2, -h / 2, w / 2, h / 2)
    if gratings:
        gc = gratings[0]
        length = gc.bbox().width() * settings.dbu
        x = w / 2 - edge_to_grating_distance - length
        span = grating_pitch * (ngratings - 1)
        loop = with_loopback and ngratings > 1
        index = 1
        for side in (1, -1):
            for i in range(ngratings):
                inst = place(
                    c,
                    gc,
                    side * (x - gc.get_port("o1").dx),
                    side * (i * grating_pitch - span / 2),
                    0 if side == 1 else 2,
                )
                if not loop or i not in (0, ngratings - 1):
                    expose(c, inst, "o1", f"o{index}")
                    index += 1
        if loop:
            r = loopback_radius
            back = 10 + length + 70 - r
            u = arc(r, -180, npoints=373)
            q = arc(r, -90, npoints=187)
            points = concatenate(
                [(0, 0), (10, 0)], u, back, q, span + 2 * r, q, back, u, 10
            )
            for s in (1, -1):
                extrude(
                    c,
                    "WG",
                    points * [s, 1] + [-s * x, -span / 2],
                    SECTIONS[cross_section].width,
                    180 if s == 1 else 0,
                )
    y = h / 2 - edge_to_pad_distance - contact.bbox().height() * settings.dbu / 2
    for i in range(npads):
        x = pad_offset_x + (i - (npads - 1) / 2) * pad_pitch
        expose(c, place(c, contact, x, -y), "e2", f"e{i + 1}")
        expose(c, place(c, contact, x, y), "e4", f"e{2 * npads - i}")
    return c


@pdk.pcell(ray=True)
def die_with_pads(
    size: tuple[float, float] = (11470.0, 4900.0),
    ngratings: int = 16,
    npads: int = 31,
    grating_pitch: um = 250.0,
    pad_pitch: um = 300.0,
    grating_coupler: str | None = "grating_coupler_rectangular",
    cross_section: SectionName = "strip_cband",
    pad: str = "pad",
    layer_floorplan: str = "FLOORPLAN",
    edge_to_pad_distance: um = 50.0,
    edge_to_grating_distance: um = 420.0,
    with_loopback: bool = True,
    pad_size: tuple[float, float] | None = (150.0, 200.0),
    pad_offset_x: um = -115.0,
    loopback_radius: um = 30.0,
) -> Cell:
    return build(**locals())
