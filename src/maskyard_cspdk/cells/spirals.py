from maskyard import Cell, settings
from maskyard.typing import um

from ..routing import expose, line_bank, place, resolve, route, select_pcell
from ..tech import SECTIONS, SectionName, pdk


def coil(length, cross_section, spacing, n_loops):
    from . import waveguides as wg

    if spacing <= 0 or length < 0 or n_loops < 0:
        raise ValueError("Invalid spiral dimensions")
    r = SECTIONS[cross_section].radius
    initial = ["L", "L", spacing, "L", length + 2 * r + spacing]
    chains = [[length], initial]
    for j, chain in enumerate(chains):
        for i in range(n_loops // 2):
            for k in (1, 3):
                v = spacing * (k + 4 * i + 2 * j)
                chain.extend(["L", v, "L", length + 2 * r + v])
    ref = wg.bend_euler.remote(cross_section=cross_section)
    lines = line_bank(
        wg.straight, cross_section, [l for chain in chains for l in chain if l != "L"]
    )
    curve = wg.bend_euler.get_cell(ref)
    c = pdk.create_cell()
    place(c, curve, 0, 0, 2, True)
    for i, (x, y, heading) in enumerate([(0, 0, 0), (-r, r, 1)]):
        last = route(c, x, y, heading, chains[i], curve, lines)
        expose(c, last, "o2", f"o{i + 1}")
    return c


def track(
    min_radius,
    straight_length,
    spacings,
    straight,
    bend,
    bend_s,
    cross_section,
    cross_section_s,
    extra_90_deg_bend,
    allow_min_radius_violation,
):
    from . import waveguides as wg

    r = min_radius or SECTIONS[cross_section].radius
    if not spacings or min(spacings) <= 0:
        raise ValueError("Spacings must be positive")
    turn = select_pcell(wg, bend)
    line = select_pcell(wg, straight)
    jobs = [
        (
            select_pcell(wg, bend_s),
            {
                "size": (straight_length, -2 * r + spacings[0]),
                "cross_section": cross_section_s or cross_section,
                "allow_min_radius_violation": allow_min_radius_violation,
            },
        ),
        (line, {"length": straight_length, "cross_section": cross_section}),
    ]
    jobs.extend(
        (
            turn,
            {
                "radius": r + sum(spacings[:i]),
                "angle": 180,
                "cross_section": cross_section,
            },
        )
        for i in range(len(spacings))
    )
    if extra_90_deg_bend:
        jobs.append(
            (turn, {"radius": r + sum(spacings), "cross_section": cross_section})
        )
    center, guide, *bends = resolve(*jobs)
    extra = bends.pop() if extra_90_deg_bend else None
    lead = None
    if extra and len(bends) % 2:
        lead = line.get_cell(
            line.remote(
                length=bends[-1].bbox().right * settings.dbu + spacings[-1],
                cross_section=cross_section,
            )
        )
    c = pdk.create_cell()
    middle = place(c, center)
    for name in ("o1", "o2"):
        point = middle.get_port(name)
        for curve in bends:
            for child in (curve, guide):
                inst = place(c, child, *point.dcenter, round(point.orientation / 90))
                point = inst.get_port("o2")
        if name == "o2" and extra:
            if lead:
                point = place(c, lead, *point.dcenter, 2).get_port("o2")
            inst = place(
                c,
                extra,
                *point.dcenter,
                round(point.orientation / 90),
                point.orientation == 0,
            )
        expose(c, inst, "o2", name)
    return c


def warmed(spacing, num, straight_length, cross_section):
    from .vias import via_stack_heater_mtop
    from .waveguides import bend_euler, straight

    r = SECTIONS[cross_section].radius + spacing * (num // 2 + 1)
    coil, turn, line, via = resolve(
        (
            spiral_racetrack,
            {
                "straight_length": straight_length,
                "spacings": (spacing,) * num,
                "cross_section": cross_section,
            },
        ),
        (bend_euler, {"angle": 180, "radius": r, "cross_section": "heater_metal"}),
        (straight, {"length": straight_length, "cross_section": "heater_metal"}),
        (via_stack_heater_mtop, {}),
    )
    c = pdk.create_cell()
    core = place(c, coil)
    for label in ("o1", "o2"):
        expose(c, core, label, label)
    center = coil.bbox().center()
    x = center.x * settings.dbu + r - turn.bbox().center().x * settings.dbu
    y = center.y * settings.dbu - r
    place(c, turn, x, y)
    for name, h in [("top", y + 2 * r), ("bot", y)]:
        place(c, line, x, h, 2)
        pad = place(c, via, x - straight_length - 10, h)
        for p in via.ports:
            expose(c, pad, p.name, name + "_" + p.name)
    return c


@pdk.pcell(ray=True)
def spiral(
    length: um = 100,
    cross_section: SectionName = "strip_cband",
    spacing: um = 3,
    n_loops: int = 6,
) -> Cell:
    return coil(**locals())


@pdk.pcell(ray=True)
def spiral_racetrack(
    min_radius: um | None = None,
    straight_length: um = 20.0,
    spacings: tuple[float, ...] = (2, 2, 3, 3, 2, 2),
    straight: str = "straight",
    bend: str = "bend_euler",
    bend_s: str = "bend_s",
    cross_section: SectionName = "strip_cband",
    cross_section_s: SectionName | None = None,
    extra_90_deg_bend: bool = False,
    allow_min_radius_violation: bool = False,
) -> Cell:
    return track(**locals())


@pdk.pcell(ray=True)
def spiral_racetrack_heater(
    spacing: um = 4.0,
    num: int = 8,
    straight_length: um = 100,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    return warmed(**locals())
