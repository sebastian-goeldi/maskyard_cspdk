from maskyard import Cell, kdb, settings
from maskyard.typing import um

from ..geometry import box, draw, port
from ..routing import place
from ..tech import pdk


def site(lead_length, lead_width, length_taper=None, input_extension=0):
    from .grating_couplers import grating_coupler_rectangular as grating

    if lead_length < 0 or not 2 <= lead_width <= 202 or input_extension < 0:
        raise ValueError("Invalid lead or extension")
    lead_width = round(lead_width / (2 * settings.dbu)) * (2 * settings.dbu)
    gc = (
        None
        if length_taper is None
        else grating.get_cell(grating.remote(length_taper=length_taper))
    )
    c = pdk.create_cell()
    box(c, "PD_AREA", -287, -416, 287, 416)
    box(c, "PD_EXCLUSION", -537, -666, 537, 666)
    draw(c, kdb.DPolygon.ellipse(kdb.DBox(-150, -150, 150, 150), 144), "PD_ACTIVE")
    if gc is not None:
        teeth = gc.bbox(pdk.layer("GRA"))
        x = ((teeth.left + teeth.right + 1) // 2) * settings.dbu
        end = 537 + input_extension
        if x > end:
            raise ValueError("Taper too long")
        place(c, gc, x, 0, 2)
        box(c, "WG", x, -0.225, end, 0.225)
        port(c, "o1", "strip_cband", 0.45, end, 0, 0)
    for label, w, a, b, s in [("e1", 202, 187, 325, 1), ("e2", 300, -201, -315, -1)]:
        box(c, "PAD", -w / 2, a, w / 2, b)
        end = b + s * lead_length
        if lead_length:
            box(c, "PAD", -lead_width / 2, b, lead_width / 2, end)
        port(
            c,
            label,
            "metal_routing",
            lead_width if lead_length else w,
            0,
            end,
            90 * s,
            "PAD",
            "electrical",
        )
    return c


@pdk.pcell(ray=True)
def photodiode(lead_length: um = 0.0, lead_width: um = 10.0) -> Cell:
    return site(**locals())


@pdk.pcell(ray=True)
def photodiode_integrated(
    length_taper: um = 350.0,
    input_extension: um = 0.0,
    lead_length: um = 0.0,
    lead_width: um = 10.0,
) -> Cell:
    return site(**locals())
