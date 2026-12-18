"""Adapted from CSPDK Si220 under MIT. See LICENSE-CSPDK."""

import math

import numpy as np
from maskyard import Cell, kdb, settings
from maskyard.typing import deg, um

from ..geometry import dbu, draw, port, snap
from ..geometry import offset as path_offset
from ..routing import expose, place
from ..tech import GRATING_TEMPLATES, SECTIONS, TECH, SectionName, pdk
from ..validation import check_min


def _check_rectangular_teeth(
    starts: np.ndarray,
    tooth: float,
    half_height: float,
    trench_min: float,
    gap_min: float,
    design_rules: str,
    long_limits: tuple[float, float] | None,
) -> None:
    """Check the snapped trench widths and the narrowest gap on the etched mask."""
    height = 2 * snap(half_height)
    if long_limits and height > 20.0:
        trench_min, gap_min = long_limits
    check_min("tooth width", min(tooth, height), trench_min, design_rules)
    if len(starts) > 1:
        gap = snap(float(np.min(np.diff(starts))) - tooth)
        check_min("gap between teeth", gap, gap_min, design_rules)


def rectangular(
    period: um | None = None,
    n_periods: int | None = None,
    length_taper: um = 350.0,
    wavelength: um | None = None,
    cross_section: SectionName = "strip_cband",
    fill_factor: float = 0.5,
    width_grating: um = 10.0,
    length_grating: um = 42.0,
    grating_offset: um | None = None,
    grating_overhang: um = 0.5,
    length_straight: um | None = None,
    slab_taper_start: um | None = None,
) -> Cell:
    r"""A grating coupler with straight and parallel teeth (Run-50 standard GC).

    With the defaults it is the Run-50 template cell of the band and type of
    ``cross_section`` rotated by 180 degrees: a ``length_taper`` linear taper from the
    waveguide to a ``width_grating`` wide waveguide (GDS 3) of length
    ``length_grating``, with ``n_periods`` etched teeth (GDS 6) that overhang the
    waveguide by ``grating_overhang`` on each side. Rib gratings start with a
    ``length_straight`` input waveguide and are surrounded by the slab (GDS 5) of the
    rib cross-section.

    ```text
              length_taper    length_grating
           |<------------>|<---------------->|
                         _____________________
                     ___/| | | | | | | | |    |
           o1 ______/    | | | | | | | | |    |  width_grating
                    \___ | | | | | | | | |    |
                        \|_|_|_|_|_|_|_|_|____|
                         <> grating_offset
    ```

    Args:
        period: grating period in um. None: 0.63 (C-band) or 0.5 (O-band).
        n_periods: number of etched teeth. None: 60 (C-band) or 80 (O-band).
        length_taper: length of the taper from the waveguide to the grating.
        wavelength: centre wavelength in um, stored in ``info``. None: band centre.
        cross_section: a cross section or its name or a function generating a cross section.
        fill_factor: etched fraction of each period (tooth width / period).
        width_grating: width of the waveguide (GDS 3) under the grating.
        length_grating: length of the wide waveguide section. Must cover the
            offset and all etched teeth.
        grating_offset: distance from the end of the taper to the first tooth.
            None: 0.342 (C-band) or 1.875 (O-band).
        grating_overhang: how far the teeth (GDS 6) extend past the waveguide on each
            side. The Cornerstone deck needs more than 0.2 um.
        length_straight: input waveguide before the taper. None: 5 um for rib, 0 for
            strip.
        slab_taper_start: x where the slab starts to widen (rib only). None: the
            template value, ``length_straight`` (C-band) or ``length_straight - 0.042``
            (O-band), limited to the input port at x = 0. The slab taper ends
            at the miter point of the slab offset.
    """
    band = cross_section.split("_")[-1]
    defaults = GRATING_TEMPLATES[
        band, "rib" if bool(SECTIONS[cross_section].slab) else "strip"
    ]
    period = defaults.period if period is None else period
    n_periods = defaults.n_periods if n_periods is None else n_periods
    if wavelength is None:
        wavelength = 1.55 if band == "cband" else 1.31
    if grating_offset is None:
        grating_offset = defaults.grating_offset
    if length_straight is None:
        length_straight = defaults.length_straight
    if slab_taper_start is None:
        shift = defaults.slab_taper_start - defaults.length_straight
        slab_taper_start = max(0.0, length_straight + shift)

    if not isinstance(n_periods, int | np.integer) or n_periods < 1:
        raise ValueError("n_periods must be a positive integer")
    if period <= 0 or not 0 < fill_factor < 1:
        raise ValueError("period must be positive and fill_factor between 0 and 1")
    if length_taper <= 0 or width_grating <= 0:
        raise ValueError("length_taper and width_grating must be positive")
    if min(length_straight, grating_offset, grating_overhang) < 0:
        raise ValueError(
            "length_straight, grating_offset and grating_overhang must be non-negative"
        )

    xs = SECTIONS[cross_section]
    w1 = xs.width / 2
    w2 = width_grating / 2
    x_taper = length_straight + length_taper
    x_end = x_taper + length_grating
    tooth = snap(period * fill_factor)
    x_first = x_taper + grating_offset
    # Compare the actual tooth and silicon edges on the layout grid.
    x_last = snap(x_first + (n_periods - 1) * period) + tooth
    c = pdk.create_cell()
    if dbu(x_last) > dbu(x_end):
        raise ValueError("length_grating must cover all etched teeth")

    draw(
        c,
        [
            (0, -w1),
            (length_straight, -w1),
            (x_taper, -w2),
            (x_end, -w2),
            (x_end, w2),
            (x_taper, w2),
            (length_straight, w1),
            (0, w1),
        ],
        layer=xs.layer,
    )

    # The slab keeps a constant offset from the waveguide; the wide end of its taper
    # is the miter point of the offset taper and waveguide edges.
    half_angle = math.atan((w2 - w1) / length_taper) / 2
    for layer, offset in zip(["SLAB"] if xs.slab else [], [xs.slab]):
        x_miter = x_taper - offset * math.tan(half_angle)
        if not 0 <= slab_taper_start <= x_miter:
            raise ValueError("slab_taper_start must lie between o1 and the slab miter")
        s1 = w1 + offset
        s2 = w2 + offset
        draw(
            c,
            [
                (0, -s1),
                (slab_taper_start, -s1),
                (x_miter, -s2),
                (x_end + offset, -s2),
                (x_end + offset, s2),
                (x_miter, s2),
                (slab_taper_start, s1),
                (0, s1),
            ],
            layer=layer,
        )

    y_tooth = w2 + grating_overhang
    starts = np.array([snap(x_first + i * period) for i in range(n_periods)])
    _check_rectangular_teeth(
        starts,
        tooth,
        y_tooth,
        TECH.grating_trench_min,
        TECH.grating_gap_min,
        TECH.design_rules,
        TECH.grating_long_limits,
    )
    for x0 in starts:
        draw(
            c,
            [
                (x0, -y_tooth),
                (x0 + tooth, -y_tooth),
                (x0 + tooth, y_tooth),
                (x0, y_tooth),
            ],
            layer="GRA",
        )

    port(c, "o1", cross_section, xs.width, 0, 0, 180)
    port(
        c,
        "o2",
        "fiber",
        2 * y_tooth,
        round((x_first + x_last) / (2 * settings.dbu)) * settings.dbu,
        0,
        0,
        "GRA",
        "vertical_te",
    )
    c.info.data.update(
        polarization="te",
        wavelength=wavelength,
        fiber_angle=10.0,
        period=period,
        n_periods=n_periods,
    )
    return c


# Radial widths and intervening gaps measured along y=0 in
# SOI220_cband_TE_strip_apodized_GC_focusing_v1p0 (Run 50). Values in um,
# ordered from the waveguide outwards. Fifty trenches have 49 gaps.
# fmt: off
_FOCUSING_WIDTHS = (
    0.200, 0.200, 0.200, 0.200, 0.200, 0.200, 0.200, 0.200, 0.335, 0.312,
    0.200, 0.254, 0.246, 0.231, 0.250, 0.226, 0.231, 0.245, 0.246, 0.244,
    0.240, 0.236, 0.238, 0.226, 0.240, 0.237, 0.291, 0.338, 0.370, 0.378,
    0.389, 0.399, 0.411, 0.424, 0.441, 0.458, 0.473, 0.484, 0.495, 0.505,
    0.516, 0.527, 0.540, 0.555, 0.571, 0.587, 0.602, 0.617, 0.632, 0.647,
)
_FOCUSING_GAPS = (
    0.531, 0.471, 0.495, 0.800, 0.438, 0.476, 0.406, 0.350, 0.815, 0.365,
    0.392, 0.365, 0.372, 0.368, 0.374, 0.378, 0.366, 0.366, 0.365, 0.367,
    0.367, 0.370, 0.382, 0.369, 0.365, 0.365, 0.365, 0.382, 0.387, 0.384,
    0.380, 0.376, 0.375, 0.375, 0.381, 0.384, 0.384, 0.381, 0.376, 0.372,
    0.368, 0.365, 0.365, 0.365, 0.365, 0.366, 0.366, 0.365, 0.366,
)
# fmt: on


@pdk.pcell(ray=True)
def grating_coupler_focusing_apodized(
    radius: um = 25.0,
    taper_angle: deg = 28.0,
    widths: tuple[float, ...] | None = None,
    gaps: tuple[float, ...] | None = None,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    """C-band focusing grating with the Run 50 apodization profile.

    The silicon fan opens west from o1. Its sides meet at a virtual focus
    east of the port. The trenches share this centre and extend one degree
    beyond each side of the fan. The fibre port o2 marks their bounding-box
    centre. Only the default geometry matches the foundry template.

    Args:
        radius: inner radius of the first trench from the focus in um.
        taper_angle: full opening angle of the silicon fan in degrees.
        widths: radial etch widths in um, starting nearest o1.
        gaps: unetched spacings in um, one between each pair of trenches.
        cross_section: C-band strip waveguide at o1.
    """
    if bool(SECTIONS[cross_section].slab) or cross_section.split("_")[-1] != "cband":
        raise ValueError("The focusing grating requires a C-band strip cross-section.")
    widths = _FOCUSING_WIDTHS if widths is None else widths
    gaps = _FOCUSING_GAPS if gaps is None else gaps
    if len(widths) != len(gaps) + 1:
        raise ValueError("Provide one gap between each pair of trench widths.")
    check_min("trench width", min(widths), TECH.grating_trench_min, TECH.design_rules)
    if gaps:
        check_min("grating gap", min(gaps), TECH.grating_gap_min, TECH.design_rules)

    xs = SECTIONS[cross_section]
    half = taper_angle / 2
    # The template joins the input to the radial fan at a 10 um radius.
    join_radius = 10.0
    if not 0 < half < 89 or join_radius * math.sin(math.radians(half)) <= xs.width / 2:
        raise ValueError(
            "The taper angle must open beyond the input and stay below 178 degrees."
        )
    if radius < join_radius:
        raise ValueError("The first trench must start at a radius of at least 10 um.")
    focus = snap(xs.width / (2 * math.tan(math.radians(half))))

    def arc(r: float, angle: float, points: int) -> np.ndarray:
        theta = np.deg2rad(np.linspace(-angle, angle, points))
        return np.column_stack((focus - r * np.cos(theta), r * np.sin(theta)))

    c = pdk.create_cell()
    for width, gap in zip(widths, (*gaps, 0.0), strict=True):
        # Offset the grid-snapped inner edge with miter joins. A second
        # concentric arc would give different vertices at the trench ends.
        inner = np.round(arc(radius, half + 1, 61) / settings.dbu) * settings.dbu
        outer = path_offset(inner, -width)
        draw(c, np.vstack((inner, outer[::-1])), layer="GRA")
        radius += width + gap

    lower, upper = arc(join_radius, half, 2)
    fan = arc(radius + 5, half, 29)  # 5 um of silicon beyond the final trench
    draw(
        c,
        np.vstack(((0, -xs.width / 2), lower, fan, upper, (0, xs.width / 2))),
        layer=xs.layer,
    )

    port(c, "o1", cross_section, xs.width, 0, 0, 0)
    centre = c.bbox(pdk.layer("GRA")).center()
    port(c, "o2", "fiber", 10, centre.x * settings.dbu, 0, 180, "GRA", "vertical_te")
    c.info.data.update(polarization="te", wavelength=1.55)
    return c


@pdk.pcell(ray=True)
def grating_coupler_rectangular(
    period: um | None = None,
    n_periods: int | None = None,
    length_taper: um = 350.0,
    wavelength: um | None = None,
    cross_section: SectionName = "strip_cband",
    fill_factor: float = 0.5,
    width_grating: um = 10.0,
    length_grating: um = 42.0,
    grating_offset: um | None = None,
    grating_overhang: um = 0.5,
    length_straight: um | None = None,
    slab_taper_start: um | None = None,
) -> Cell:
    return rectangular(**locals())


@pdk.pcell(ray=True)
def grating_coupler_rectangular_rib(
    period: um | None = None,
    n_periods: int | None = None,
    length_taper: um = 350.0,
    wavelength: um | None = None,
    *,
    cross_section: SectionName = "rib_cband",
    fill_factor: float = 0.5,
    width_grating: um = 10.0,
    length_grating: um = 42.0,
    grating_offset: um | None = None,
    grating_overhang: um = 0.5,
    length_straight: um | None = None,
    slab_taper_start: um | None = None,
) -> Cell:
    return rectangular(**locals())


@pdk.pcell(ray=True)
def grating_coupler_elliptical(
    wavelength: um = 1.55,
    grating_line_width: um = 0.35,
    cross_section: SectionName = "strip_cband",
) -> Cell:
    from .tapers import taper

    xs = SECTIONS[cross_section]
    n = 2.638
    projected = 1.443 * math.sin(math.radians(15))
    d = n * n - projected**2
    a, b, x = [snap(wavelength * f / d) for f in (n, math.sqrt(d), projected)]
    pitch = a + x
    width = pitch - grating_line_width
    if width < 0.2 or grating_line_width < 0.25:
        raise ValueError("Grating trenches or gaps too small")
    start = 25 * pitch - 16 + grating_line_width / 2
    stop = start + 16 + 30 * pitch + 3
    height = xs.width + 2 * math.tan(math.radians(15)) * stop
    guide = taper.get_cell(
        taper.remote(
            length=stop + 0.2 - start,
            width1=xs.width,
            width2=height,
            cross_section=cross_section,
        )
    )
    c = pdk.create_cell()
    expose(c, place(c, guide, start), "o1", "o1")
    t = np.deg2rad(np.arange(-19.5, 20.5))
    base = np.column_stack((a * np.cos(t) + x, b * np.sin(t)))
    for i in range(26, 57):
        curve = np.floor(base * i / settings.dbu + 0.5) * settings.dbu

        def spike(j, k, curve=curve):
            v = curve[j] - curve[k]
            return curve[j] + v * width / (3 * np.linalg.norm(v))

        points = np.vstack(
            (
                spike(0, 1),
                path_offset(curve, -width / 2),
                spike(-1, -2),
                path_offset(curve, width / 2)[::-1],
            )
        )
        draw(c, np.round(points / settings.dbu) * settings.dbu, "GRA")
    teeth = kdb.Region(c.shapes(pdk.layer("GRA")))
    cuts = teeth & kdb.Region(kdb.Box(0, 0, teeth.bbox().right, 1))
    port(
        c,
        "o2",
        "fiber",
        10,
        cuts.bbox().center().x * settings.dbu,
        0,
        0,
        xs.layer,
        "vertical_te",
    )
    c.info.data.update(period=pitch, wavelength=wavelength, polarization="te")
    return c
