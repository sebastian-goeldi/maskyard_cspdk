from maskyard.models.pdk import RemotePCell

from .cells import (
    containers,
    couplers,
    crossings,
    die_with_pads,
    graphene,
    grating_couplers,
    heaters,
    lasers,
    mmis,
    mzis,
    photodiodes,
    rings,
    spirals,
    tapers,
    text,
    vias,
    waveguides,
)

families = [
    containers,
    couplers,
    crossings,
    die_with_pads,
    graphene,
    grating_couplers,
    heaters,
    lasers,
    mmis,
    mzis,
    photodiodes,
    rings,
    spirals,
    tapers,
    text,
    vias,
    waveguides,
]
cells = {
    name: value
    for module in families
    for name, value in vars(module).items()
    if isinstance(value, RemotePCell)
    and value.__wrapped__.__module__ == module.__name__
}
