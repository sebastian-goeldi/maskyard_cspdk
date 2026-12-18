from maskyard import Cell
from maskyard.typing import um

from ..routing import expose, line_bank, place, resolve, route, select_pcell
from ..tech import SectionName, pdk


def circuit(
    delta_length,
    splitter,
    combiner,
    cross_section,
    bend="bend_euler",
    straight="straight",
    port_e1_splitter="o3",
    port_e0_splitter="o4",
    port_e1_combiner="o3",
    port_e0_combiner="o4",
    length_y=2.0,
    length_x=0.1,
    radius=None,
    npoints=None,
    heater_length=None,
    heater_pad_size=None,
    heater_pad_pitch=None,
):
    from . import couplers, heaters, mmis
    from . import waveguides as wg

    def junction(name):
        return select_pcell(mmis if name.startswith("mmi") else couplers, name), {
            "cross_section": cross_section
        }

    loop = heater_length is not None
    opts = {"radius": radius, "cross_section": cross_section}
    if loop:
        opts.update(npoints=npoints, allow_min_radius_violation=True)
    jobs = [
        junction(splitter),
        junction(combiner or splitter),
        (select_pcell(wg, bend), opts),
    ]
    if loop:
        jobs.append(
            (
                heaters.heater,
                {
                    "length": heater_length,
                    "pad_size": heater_pad_size,
                    "pad_pitch": heater_pad_pitch,
                    "pad_taper_length": 0,
                },
            )
        )
    split, combine, curve, *heater = resolve(*jobs)
    one = splitter.startswith("mmi1")
    upper, lower = (
        ("o3", "o2")
        if loop
        else (("o2", "o3") if one else (port_e1_splitter, port_e0_splitter))
    )
    a, b = split.get_port(upper), split.get_port(lower)
    sign = -1 if loop else 1
    x = sign * a.dx
    offset = (
        sign * (a.dy - b.dy)
        - combine.get_port(port_e1_combiner).dy
        + combine.get_port(port_e0_combiner).dy
    ) / 2
    up = length_y + (0 if loop else max(-delta_length / 2, 0))
    down = length_y + (delta_length / 2 if loop else max(delta_length / 2, 0))
    lines = line_bank(
        select_pcell(wg, straight),
        cross_section,
        [length_x, up, down, up + offset, down + offset],
    )
    c = pdk.create_cell()
    source = place(c, split, turns=2 if loop else 0)
    r = curve.get_port("o2").dx
    dest_x = x + (length_x if loop else 4 * r + length_x)
    dest = place(
        c,
        combine,
        dest_x + sign * combine.get_port(port_e1_combiner).dx,
        0,
        2 if not loop else 0,
        not loop,
    )
    for y, h, left, right in [
        (sign * a.dy, up, "L", "R"),
        (sign * b.dy, down, "R", "L"),
    ]:
        if loop:
            left = right
        route(
            c,
            x,
            y,
            2 if loop else 0,
            [left, h, right, length_x, right, h + offset, left],
            curve,
            lines,
        )
    expose(c, source, "o1", "o1")
    if not one:
        expose(c, source, "o2", "o2")
    expose(c, dest, "o1", "o2" if loop else ("o3" if one else "o4"))
    expose(c, dest, "o2", "o3" if loop or not one else "o2")
    if loop:
        filament = place(
            c, heater[0], x + (length_x - heater_length) / 2, sign * a.dy + 2 * r + up
        )
        for name in ("e1", "e2"):
            expose(c, filament, name, name)
    c.info["delta_length"] = delta_length
    return c


@pdk.pcell(ray=True)
def mzi(
    delta_length: um = 10,
    bend: str = "bend_euler",
    straight: str = "straight",
    splitter: str = "coupler",
    combiner: str | None = None,
    port_e1_splitter: str = "o3",
    port_e0_splitter: str = "o4",
    port_e1_combiner: str = "o3",
    port_e0_combiner: str = "o4",
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return circuit(**locals())


@pdk.pcell(ray=True)
def mzi_lattice(
    delta_length: um = 10.0,
    bend: str = "bend_euler",
    straight: str = "straight",
    splitter: str = "mmi1x2",
    combiner: str = "mmi2x2",
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return circuit(length_y=1.0, **locals())


@pdk.pcell(ray=True)
def mzi_heater_loop(
    delta_length: um = 160.0,
    length_x: um = 616.3,
    length_y: um = 35.0,
    radius: um = 30.0,
    npoints: int | None = 187,
    splitter: str = "mmi1x2",
    combiner: str = "mmi2x2",
    heater_length: um = 200.0,
    heater_pad_size: tuple[float, float] = (200.0, 100.0),
    heater_pad_pitch: um = 250.0,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return circuit(bend="bend_circular", **locals())
