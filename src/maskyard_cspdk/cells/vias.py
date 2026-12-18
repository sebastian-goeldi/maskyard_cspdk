from maskyard import Cell, VirtualCell, kdb

from ..geometry import port
from ..tech import pdk


@pdk.vpcell(ray=True)
def contact(size: tuple[float, float] = (20.0, 10.0)) -> VirtualCell:
    x, y = size
    if min(x, y) <= 0:
        raise ValueError("Contact dimensions must be positive")
    c = pdk.create_virtual_cell()
    for label in ("PAD", "HEATER"):
        c.shapes(pdk.layer(label)).insert(kdb.DBox(-x / 2, -y / 2, x / 2, y / 2))
    return c


@pdk.pcell(ray=True)
def via_stack_heater_mtop(size: tuple[float, float] = (20.0, 10.0)) -> Cell:
    from .vias import contact  # noqa: PLW0406 - import the handle inside the Ray worker

    child = contact.get_cell(contact.remote(size))
    c = pdk.create_cell()
    c.add_virtual_instance(child)
    x, y = size
    for i, (a, b, d, w) in enumerate(
        [(-x / 2, 0, 180, y), (0, y / 2, 90, x), (x / 2, 0, 0, y), (0, -y / 2, 270, x)],
        1,
    ):
        port(c, f"e{i}", "metal_routing", w, a, b, d, "PAD", "electrical")
    return c
