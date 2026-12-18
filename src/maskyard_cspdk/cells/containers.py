from maskyard import Cell
from maskyard import settings as maskyard_settings
from maskyard.typing import deg, um

from ..geometry import box, port
from ..tech import SectionName, pdk


def rect(
    size,
    layer,
    port_type=None,
    port_inclusion=0,
    port_orientations=(180, 90, 0, -90),
    centered=True,
    auto_rename_ports=True,
):
    w, h = size
    if min(size) <= 0:
        raise ValueError("Invalid rectangle size")
    x, y = (0, 0) if centered else (w / 2, h / 2)
    c = pdk.create_cell()
    a, b = w / 2, h / 2
    box(c, layer, x - a, y - b, x + a, y + b)
    if port_type and port_orientations:
        for i, d in enumerate(port_orientations, 1):
            u, v = {180: (-1, 0), 90: (0, 1), 0: (1, 0), 270: (0, -1)}[d % 360]
            label = (
                ("e" if port_type == "electrical" else "o") + str(i)
                if auto_rename_ports
                else f"e{d}"
            )
            port(
                c,
                label,
                "metal_routing" if layer == "PAD" else layer,
                h if u else w,
                x + u * (a - port_inclusion),
                y + v * (b - port_inclusion),
                d,
                layer,
                port_type,
            )
    return c


@pdk.pcell(ray=True)
def pad(
    size: tuple[float, float] = (90.0, 90.0),
    layer: str = "PAD",
    port_inclusion: um = 0.0,
    port_orientation: deg = 0.0,
) -> Cell:
    c = rect(size, layer, "electrical", port_inclusion)
    port(
        c,
        "pad",
        "pad",
        size[1] if port_orientation % 180 == 0 else size[0],
        0,
        0,
        port_orientation,
        layer,
        "pad",
    )
    return c


@pdk.pcell(ray=True)
def die(size: tuple[float, float] = (11470.0, 4900.0)) -> Cell:
    return rect(size, "FLOORPLAN")


@pdk.pcell(ray=True)
def die_half() -> Cell:
    return rect((5500.0, 4900.0), "FLOORPLAN")


@pdk.pcell(ray=True)
def compass(
    size: tuple[float, float] = (4, 2),
    layer: str = "PAD",
    port_type: str | None = None,
    port_inclusion: um = 0.0,
    port_orientations: tuple[int, ...] | None = (180, 90, 0, -90),
    auto_rename_ports: bool = True,
) -> Cell:
    return rect(**locals())


@pdk.pcell(ray=True)
def rectangle(
    size: tuple[float, float] = (4, 2),
    layer: str = "PAD",
    centered: bool = False,
    port_type: str | None = None,
    port_orientations: tuple[int, ...] | None = (180, 90, 0, -90),
) -> Cell:
    return rect(**locals())


def get_component_pcell(name):
    from ..registry import cells

    if name not in cells or name.startswith(("pack_", "add_")):
        raise ValueError("Expected a non-container component")
    return cells[name]


def fiber_parts(component, grating_coupler, cross_section, component_settings):
    from ..routing import resolve

    core, gc = resolve(
        (get_component_pcell(component), component_settings or {}),
        (get_component_pcell(grating_coupler), {"cross_section": cross_section}),
    )
    if len([p for p in core.ports if p.port_type == "optical"]) != 2:
        raise ValueError("Expected two horizontal optical ports")
    return core, gc


def grating_at(c, gc, x, y, d, name, connection):
    from ..routing import expose, place

    anchor = gc.get_port(connection)
    if anchor.orientation != 180:
        raise ValueError("Expected west-facing grating input")
    ref = place(c, gc, x + d * anchor.dy, y - d * anchor.dx, d % 4)
    expose(c, ref, "o2", name)


@pdk.pcell(ray=True)
def add_fiber_single(
    component: str = "straight",
    grating_coupler: str = "grating_coupler_elliptical",
    gc_port_name: str = "o1",
    cross_section: SectionName = "strip_cband",
    input_port_names: tuple[str, ...] | None = None,
    pitch: um = 70.0,
    with_loopback: bool = True,
    loopback_spacing: um = 100.0,
    fanout_length: um | None = None,
    straight_separation: um = 6.0,
    component_settings: dict[str, float | int | str | bool] | None = None,
) -> Cell:
    from ..routing import line_bank, place
    from .waveguides import straight

    core, gc = fiber_parts(
        component, grating_coupler, cross_section, component_settings
    )
    first, second = core.get_port("o1"), core.get_port("o2")
    if first.dy != second.dy or first.orientation != 180 or second.orientation != 0:
        raise ValueError("Expected inline ports")
    flip = input_port_names == ("o2",)
    span = second.dx - first.dx
    if pitch <= 0:
        raise ValueError("Fiber pitch must be positive")
    from ..tech import SECTIONS

    xs = SECTIONS[cross_section]
    extent = xs.radius + xs.width / 2
    fanout = 2 * extent + 1 if fanout_length is None else fanout_length
    lead = fanout + 2 * extent + gc.get_port(gc_port_name).dx + straight_separation
    lines = line_bank(
        straight, cross_section, [lead] + ([2 * lead + span] if with_loopback else [])
    )
    c = pdk.create_cell()
    place(
        c,
        core,
        first.dy if flip else -first.dy,
        -second.dx if flip else first.dx,
        1 if flip else 3,
    )
    for d, y, name in (
        (1, 0, "o2" if flip else "o1"),
        (-1, -span, "o1" if flip else "o2"),
    ):
        place(c, lines[lead], 0, y, d % 4)
        grating_at(c, gc, 0, y + d * lead, d, name, gc_port_name)
    if with_loopback:
        x = loopback_spacing + gc.bbox().right * maskyard_settings.dbu + xs.width / 2
        place(c, lines[2 * lead + span], x, -span - lead, 1)
        grating_at(c, gc, x, -span - lead, -1, "loopback1", gc_port_name)
        grating_at(c, gc, x, lead, 1, "loopback2", gc_port_name)
    return c


@pdk.pcell(ray=True)
def add_fiber_array(
    component: str = "straight",
    grating_coupler: str = "grating_coupler_elliptical",
    gc_port_name: str = "o1",
    cross_section: SectionName = "strip_cband",
    pitch: um = 127.0,
    straight_separation: um = 6.0,
    fanout_length: um | None = None,
    component_settings: dict[str, float | int | str | bool] | None = None,
    with_loopback: bool = True,
) -> Cell:
    from ..routing import line_bank, place, route
    from ..tech import SECTIONS
    from .waveguides import bend_euler, straight

    core, gc = fiber_parts(
        component, grating_coupler, cross_section, component_settings
    )
    a, b = core.get_port("o1"), core.get_port("o2")
    if a.orientation != 180 or b.orientation != 0:
        raise ValueError("Expected west and east ports")
    mid = (a.dx + b.dx) / 2
    radius = SECTIONS[cross_section].radius
    extent = radius + SECTIONS[cross_section].width / 2
    fanout = extent + 1 if fanout_length is None else fanout_length
    y = (
        core.bbox().bottom * maskyard_settings.dbu
        - fanout
        - 2 * extent
        - gc.get_port(gc_port_name).dx
        - straight_separation
    )
    dx = (pitch - b.dx + a.dx) / 2 - radius
    back = gc.bbox().width() * maskyard_settings.dbu + 5
    across = 3 * pitch - 6 * radius
    turn = bend_euler.remote(cross_section=cross_section)
    lengths = [dx, a.dy - y - radius, b.dy - y - radius]
    lines = line_bank(
        straight, cross_section, lengths + ([back, across] if with_loopback else [])
    )
    curve = bend_euler.get_cell(turn)
    c = pdk.create_cell()
    place(c, core)
    for p, s in [(a, -1), (b, 1)]:
        route(
            c,
            p.dx,
            p.dy,
            2 if s < 0 else 0,
            [dx, "L" if s < 0 else "R", p.dy - y - radius],
            curve,
            lines,
        )
        grating_at(c, gc, mid + s * pitch / 2, y, -1, p.name, gc_port_name)
    if with_loopback:
        for s, i in [(-1, 1), (1, 2)]:
            grating_at(
                c, gc, mid + s * 1.5 * pitch, y, -1, f"loopback{i}", gc_port_name
            )
        route(
            c,
            mid - 1.5 * pitch,
            y,
            1,
            ["R", "R", back, "L", across, "L", back, "R", "R"],
            curve,
            lines,
        )
    return c


@pdk.pcell(ray=True)
def add_pads_top(
    component: str = "straight_metal",
    port_names: tuple[str, ...] | None = None,
    cross_section: SectionName = "metal_routing",
    pad_port_name: str = "e1",
    pad: str = "pad",
    bend: str = "wire_corner",
    straight_separation: um = 15.0,
    pad_pitch: um = 100.0,
    port_type: str = "electrical",
    allow_width_mismatch: bool = True,
    fanout_length: um | None = 80.0,
    route_width: um = 0.0,
    component_settings: dict[str, float | int | str | bool] | None = None,
) -> Cell:
    from ..geometry import polygon
    from ..routing import expose, place, resolve
    from ..tech import SECTIONS

    core, contact = resolve(
        (get_component_pcell(component), component_settings or {}),
        (get_component_pcell(pad), {}),
    )
    if bend != "wire_corner":
        raise ValueError("Expected square corners")
    pins = (
        [core.get_port(n) for n in port_names]
        if port_names
        else [p for p in core.ports if p.port_type == port_type]
    )
    pins.sort(key=lambda p: p.dx)
    layer = SECTIONS[cross_section].layer
    half = (route_width or SECTIONS[cross_section].width) / 2
    h = (
        core.bbox().top * maskyard_settings.dbu
        + (
            fanout_length
            if fanout_length is not None
            else straight_separation * len(pins)
        )
        - 10
    )
    c = pdk.create_cell()
    place(c, core)
    for i, pin in enumerate(pins):
        if not allow_width_mismatch and pin.width != round(
            2 * half / maskyard_settings.dbu
        ):
            raise ValueError("Wire width mismatch")
        x = (
            core.bbox().center().x * maskyard_settings.dbu
            + (i - (len(pins) - 1) / 2) * pad_pitch
        )
        pad_pin = contact.get_port(pad_port_name)
        a = pad_pin.width * maskyard_settings.dbu / 2
        ref = place(
            c,
            contact,
            x,
            h + contact.bbox().height() * maskyard_settings.dbu / 2,
            round((270 - pad_pin.orientation) / 90) % 4,
        )
        expose(c, ref, pad_port_name, f"e{i + 1}")
        box(
            c,
            layer,
            min(x - half, pin.dx),
            pin.dy - half,
            max(x + half, pin.dx),
            pin.dy + half,
        )
        box(c, layer, x - half, pin.dy, x + half, h - 10)
        polygon(
            c, layer, [(x - half, h - 10), (x + half, h - 10), (x + a, h), (x - a, h)]
        )
    return c


def pack(
    doe,
    settings,
    do_permutations,
    function,
    grid=False,
    with_text=False,
    columns=0,
    spacing=5.0,
):
    from itertools import product

    from ..routing import expose, place, resolve
    from .text import text_rectangular

    if columns < 0 or spacing < 0:
        raise ValueError("Negative DOE spacing or column count")
    if function is not None and function not in (
        "add_fiber_single",
        "add_fiber_array",
        "add_pads_top",
    ):
        raise ValueError("Expected the name of a Si220 fiber or pad container")
    settings = settings or {"length": [5.0]}
    variants = [
        dict(zip(settings, values))
        for values in (product if do_permutations else zip)(*settings.values())
    ]
    if not variants or len(variants) > 1000:
        raise ValueError("Expected 1 to 1000 variants")
    pcell = get_component_pcell(doe or "straight")
    if function is not None:
        from ..registry import cells

        requests = [
            (cells[function], {"component": pcell.__name__, "component_settings": v})
            for v in variants
        ]
    else:
        requests = [(pcell, v) for v in variants]
    children = resolve(*requests)
    labels = (
        resolve(*[(text_rectangular, {"text": str(i)}) for i in range(len(children))])
        if with_text
        else []
    )
    c = pdk.create_cell()
    margin = spacing / 2 if grid else spacing + 0.05
    step = (
        max(child.bbox().width() for child in children) * maskyard_settings.dbu
        + 2 * margin
    )
    height = (
        max(child.bbox().height() for child in children) * maskyard_settings.dbu
        + 2 * margin
        + (18 if labels else 0)
    )
    columns = columns or max(1, round(len(children) ** 0.5))
    for i, child in enumerate(children):
        row, col = divmod(i, columns)
        b = child.bbox()
        x = col * step + margin - b.left * maskyard_settings.dbu
        y = row * height + margin - b.bottom * maskyard_settings.dbu
        ref = place(c, child, x, y)
        for p in child.ports:
            expose(c, ref, p.name, f"{i}_{p.name}")
        if labels:
            place(c, labels[i], x, y + b.top * maskyard_settings.dbu)
    c.info["doe_settings"] = variants
    return c


@pdk.pcell(ray=True)
def pack_doe(
    doe: str | None = None,
    settings: dict[str, list[float | int | str | bool]] | None = None,
    do_permutations: bool = False,
    function: str | None = None,
    columns: int = 0,
    spacing: um = 5.0,
) -> Cell:
    return pack(**locals())


@pdk.pcell(ray=True)
def pack_doe_grid(
    doe: str | None = None,
    settings: dict[str, list[float | int | str | bool]] | None = None,
    do_permutations: bool = False,
    function: str | None = None,
    with_text: bool = False,
    columns: int = 0,
    spacing: um = 5.0,
) -> Cell:
    return pack(grid=True, **locals())
