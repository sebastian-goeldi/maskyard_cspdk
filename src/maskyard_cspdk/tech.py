"""Si220 dimensions and layers adapted from CSPDK (see LICENSE-CSPDK)."""

from dataclasses import dataclass
from typing import Literal, NamedTuple

import maskyard as m
from maskyard.engine import get_session
from maskyard.models.enclosure import get_or_create_enclosure
from sqlmodel import select

LAYERS = {
    "WG": (3, 0),
    "WG_DF": (4, 0),
    "SLAB": (5, 0),
    "FLOORPLAN": (99, 0),
    "HEATER": (39, 0),
    "GRA": (6, 0),
    "GRA_EBL": (60, 0),
    "LBL": (100, 0),
    "PAD": (41, 0),
    "LASER_CONTACT": (43, 2),
    "LASER_TRENCH": (47, 2),
    "LASER_AREA": (143, 1),
    "LASER_WG": (144, 1),
    "LASER_EXCLUSION": (151, 1),
    "PD_AREA": (140, 1),
    "PD_ACTIVE": (147, 1),
    "PD_EXCLUSION": (150, 1),
    "GRAPHENE1": (161, 2),
    "GRAPHENE2": (162, 2),
    "GRAPHENE_CONTACT1": (163, 2),
    "GRAPHENE_CONTACT2": (164, 2),
    "GRAPHENE_PAD1": (165, 2),
    "GRAPHENE_PAD2": (166, 2),
    "GRAPHENE_EXCLUSION": (169, 1),
    "LABEL_INSTANCE": (101, 0),
    "routing_error_marker": (1000, 0),
}


class _GratingTemplate(NamedTuple):
    """Run 50 rectangular grating dimensions in µm (components PDF pp. 6, 37)."""

    period: float
    n_periods: int
    grating_offset: float
    length_straight: float = 0.0
    slab_taper_start: float = 0.0
    length_taper: float = 350.0
    fill_factor: float = 0.5
    width_grating: float = 10.0
    length_grating: float = 42.0
    grating_overhang: float = 0.5


GRATING_TEMPLATES = {
    ("cband", "strip"): _GratingTemplate(0.63, 60, 0.342),
    ("cband", "rib"): _GratingTemplate(0.63, 60, 0.342, 5.0, 5.0),
    ("oband", "strip"): _GratingTemplate(0.5, 80, 1.875),
    ("oband", "rib"): _GratingTemplate(0.5, 80, 1.875, 5.0, 4.958),
}


# Foundry defaults, keyed by (ports, band, rib): (MMI length, gap between the
# access tapers at the MMI body). From the SOI220_{band}_TE_{kind}_{1x2,2x2}_MMI
# cells of references/october-2026/CORNERSTONE-MPW-Run-50-GDSII-Template.gds and
# the 50th-call Standard Components PDF (pp. 8, 9, 15, 16, 39, 40, 43, 44).
_MMI_DEFAULTS: dict[tuple[str, str, bool], tuple[float, float]] = {
    ("1x2", "cband", False): (31.8, 1.64),
    ("1x2", "cband", True): (32.7, 1.64),
    ("1x2", "oband", False): (40.1, 1.55),
    ("1x2", "oband", True): (40.8, 1.55),
    ("2x2", "cband", False): (42.5, 0.53),
    ("2x2", "cband", True): (44.8, 0.53),
    ("2x2", "oband", False): (53.5, 0.53),
    ("2x2", "oband", True): (55.0, 0.53),
}
# Rib MMIs end in a straight so the ports sit in a full rib cross-section.
_LENGTH_STRAIGHT_RIB = 5.0


class Tech:
    """Technology parameters."""

    radius = 10
    radius_strip = 10
    phase_shifter_length = 320.0
    radius_min = 5
    radius_rib = 25
    radius_ro = 25
    width = 0.45
    width_rib = 0.45
    width_cband = 0.45
    width_oband = 0.40
    width_ro = 0.45

    width_slab = 5
    width_heater = 2.5
    width_metal = 10

    gap_strip = 0.27
    gap_rib = 0.27

    length_coupler = 14.5
    length_coupler_rib = 20.0
    length_coupler_oband = 20.0

    # coupler S-bend extent: dx along the coupler, dy = port pitch
    dx_coupler = 10.0
    dy_coupler = 4.0
    dx_coupler_rib = 16.0
    dy_coupler_rib = 3.5

    # Design-rule minimums checked by the cells (cspdk._checks.check_min), in um:
    width_min = 0.35
    gap_min = 0.2  # waveguide gap
    pad_gap_min = 10.0  # heater contact pads and leads on GDS 41
    grating_trench_min = 0.2  # etch width on GDS 6
    grating_gap_min = 0.25  # unetched ridge between trenches
    grating_long_limits = (grating_trench_min, 0.35)  # width and gap above 20 um
    # Graphene layers: each value is both the minimum width and the minimum gap.
    graphene1_min = 3.0  # 161/2, 1st graphene channel
    graphene2_min = 0.4  # 162/2, 2nd graphene channel
    graphene_contact1_min = 1.5  # 163/2
    graphene_contact2_min = 0.425  # 164/2
    graphene_pad_min = 10.0  # 165/2 and 166/2
    graphene_pad_max = 200.0  # 165/2 and 166/2, maximum feature length
    design_rules = "CORNERSTONE 50th-call guideline, Table 6"


TECH = Tech()

pdk = m.Pdk(name="maskyard_cspdk", layers=LAYERS)
CONNECTIVITY = [("PAD", "PAD")]
TRANSITIONS = {"WG": "taper", "PAD": "taper_metal"}


@dataclass(frozen=True)
class Section:
    width: float
    radius: float
    minimum: float
    layer: str = "WG"
    slab: float = 0
    heater: bool = False


SectionName = Literal[
    "strip_cband",
    "strip_oband",
    "rib_cband",
    "rib_oband",
    "strip_heater_metal",
    "metal_routing",
    "heater_metal",
]


class LayerLevel(NamedTuple):
    mask: str
    material: str
    zmin: float
    thickness: float
    sidewall_angle: float = 0


LAYER_STACK = {
    "core": LayerLevel("WG - GRA", "Si", 0, 0.220, 10),
    "grating": LayerLevel("WG & GRA", "Si", 0, 0.150, 10),
    "slab": LayerLevel("SLAB", "Si", 0, 0.100, 10),
    "heater": LayerLevel("HEATER", "TiN", 1.220, 0.150),
    "metal": LayerLevel("PAD", "Al", 1.370, 0.220),
}

SECTIONS = {
    "strip_cband": Section(0.45, 10, 5),
    "strip_oband": Section(0.40, 10, 5),
    "rib_cband": Section(0.45, 25, 25, slab=5),
    "rib_oband": Section(0.40, 25, 25, slab=5),
    "strip_heater_metal": Section(0.45, 10, 5, heater=True),
    "metal_routing": Section(10, 0, 0, "PAD"),
    "heater_metal": Section(2.5, 0, 0, "HEATER"),
}


def section(name, width):
    xs = SECTIONS.get(name)
    if xs is None:
        raise ValueError(f"Unknown cross-section {name}")
    w = xs.width if width is None else width
    if w <= 0 or (xs.layer == "WG" and w < TECH.width_min):
        raise ValueError("Invalid section width")
    return xs, w


def persistent_section(name, width, layer_name):
    session = get_session()
    xs = SECTIONS.get(name)
    dbw = round(width / m.settings.dbu)
    key = f"maskyard_cspdk.{name}.{layer_name}.{dbw}"
    model = m.SymmetricCrossSection
    found = session.exec(select(model).where(model.canonical_name == key)).first()
    if found:
        return found

    if session.get_bind().dialect.name == "postgresql":
        from sqlalchemy import text
        from sqlalchemy.dialects.postgresql import insert

        # Serialize first registration of shared layer, enclosure and section rows.
        session.execute(text("SELECT pg_advisory_xact_lock(220, 1)"))
    else:
        from sqlalchemy.dialects.sqlite import insert

    def layer(label):
        number, dt = LAYERS[label]
        session.execute(
            insert(m.Layer)
            .values(name=label, layer=number, datatype=dt)
            .on_conflict_do_nothing()
        )
        return session.exec(
            select(m.Layer).where(m.Layer.layer == number, m.Layer.datatype == dt)
        ).one()

    main = layer(layer_name)
    definition = {}
    if xs and xs.slab:
        slab = layer("SLAB")
        definition["bboxes"] = [
            {
                "layer": slab.layer,
                "datatype": slab.datatype,
                "offset": round(xs.slab / m.settings.dbu),
            }
        ]
    if xs and xs.heater:
        heater = layer("HEATER")
        definition["bands"] = [
            {
                "layer": heater.layer,
                "datatype": heater.datatype,
                "d_min": None,
                "d_max": (round(2.5 / m.settings.dbu) - dbw) // 2,
            }
        ]
    enc = get_or_create_enclosure(session, main_layer=main, definition=definition)
    return m.get_or_create_cross_section(
        session, canonical_name=key, width=dbw, layer=main, enclosure=enc
    )
