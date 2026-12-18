"""Batch submission and orthogonal instance placement."""

from maskyard import kdb, settings


def resolve(*requests):
    jobs = [(pcell, pcell.remote(**params)) for pcell, params in requests]
    return [pcell.get_cell(ref) for pcell, ref in jobs]


def place(parent, child, x=0, y=0, turns=0, mirror=False):
    return parent.add_instance(
        child,
        trans=kdb.Trans(
            turns, mirror, round(x / settings.dbu), round(y / settings.dbu)
        ),
    )


def expose(parent, inst, source, name):
    p = inst.get_port(source)
    parent.attach_port(
        name, p.cross_section, port_type=p.port_type, trans=p.dcplx_trans
    )


def route(parent, x, y, heading, steps, curve, lines):
    """Lay out a chain of quarter turns and straight lengths, returning its last instance."""
    for step in steps:
        if step in ("L", "R"):
            child = curve
        else:
            if not step:
                continue
            child = lines[step]
        inst = place(parent, child, x, y, heading % 4, step == "R")
        end = inst.get_port("o2")
        x, y = end.dcenter
        heading = round(end.orientation / 90)
    return inst


def line_bank(pcell, cross_section, lengths):
    lengths = sorted(set(lengths) - {0})
    children = resolve(
        *[(pcell, {"length": l, "cross_section": cross_section}) for l in lengths]
    )
    return dict(zip(lengths, children, strict=True))


def select_pcell(module, name):
    from maskyard.models.pdk import RemotePCell

    pcell = getattr(module, name, None)
    if not isinstance(pcell, RemotePCell) or name.startswith("_"):
        raise ValueError(f"Unknown PCell {name}")
    return pcell
