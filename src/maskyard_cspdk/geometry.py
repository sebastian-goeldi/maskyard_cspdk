"""Path sampling and extrusion in micrometres."""

import math

import numpy as np
from maskyard import kdb, settings

from .tech import pdk, persistent_section, section


def polygon(cell, layer, points):
    cell.shapes(pdk.layer(layer)).insert(
        kdb.DPolygon([kdb.DPoint(float(x), float(y)) for x, y in points]).to_itype(
            settings.dbu
        )
    )


def box(cell, layer, x0, y0, x1, y1):
    cell.shapes(pdk.layer(layer)).insert(
        kdb.DBox(x0, y0, x1, y1).to_itype(settings.dbu)
    )


def port(c, label, name, width, x, y, angle, layer="WG", kind="optical"):
    return c.attach_port(
        label,
        persistent_section(name, width, layer),
        port_type=kind,
        trans=kdb.DCplxTrans(1, angle, False, float(x), float(y)),
    )


def extrude(c, layer, points, width, end=0):
    points = np.asarray(points)
    dx, dy = np.diff(points, axis=0).T
    a = np.unwrap(np.arctan2(dy, dx))
    a = np.pad(a, 1, mode="edge")
    mid = (a[:-1] + a[1:]) / 2
    normal = (
        np.column_stack((-np.sin(mid), np.cos(mid))) / np.cos(np.diff(a) / 2)[:, None]
    )
    normal[0] = [0, 1 if dx[0] >= 0 else -1]
    normal[-1] = [-math.sin(math.radians(end)), math.cos(math.radians(end))]
    half = normal * width / 2
    polygon(c, layer, np.vstack((points + half, (points - half)[::-1])))


def path(points, name, width, end=0, follow=False):
    xs, w = section(name, width)
    c = pdk.create_cell()
    extrude(c, xs.layer, points, w, end)
    if xs.heater:
        extrude(c, "HEATER", points, 2.5, end)
    if xs.slab:
        if follow:
            extrude(c, "SLAB", points, w + 2 * xs.slab, end)
        else:
            b = c.bbox()
            box(
                c,
                "SLAB",
                b.left * settings.dbu - xs.slab,
                b.bottom * settings.dbu - (0 if int(end) == -90 else xs.slab),
                b.right * settings.dbu + xs.slab,
                b.top * settings.dbu
                + (xs.slab if int(end) in (0, 180, -180, -90) else 0),
            )
    c.info["length"] = round(
        float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum()), 3
    )
    c.info["width"] = w
    for i, (xy, angle) in enumerate(((points[0], 180), (points[-1], end)), 1):
        optical = xs.layer == "WG"
        port(
            c,
            ("o" if optical else "e") + str(i),
            name,
            w,
            *xy,
            angle,
            xs.layer,
            "optical" if optical else "electrical",
        )
    return c


def arc(radius, angle, p=0, npoints=None, effective=True):
    if radius <= 0 or not 0 < abs(angle) <= 360 or not 0 <= p <= 1:
        raise ValueError("Invalid bend")
    n = (
        npoints
        if npoints is not None
        else max(int(abs(angle) * radius / 14.4), math.ceil(abs(angle) / 5) + 1)
    )
    if n < 2:
        raise ValueError("Need at least two samples")
    a = math.radians(abs(angle))
    if p == 0:
        t = np.linspace(0, a, n)
        z = radius * (np.sin(t) + 1j * (1 - np.cos(t)))
    else:
        from scipy.special import fresnel

        # Integrate the linear curvature ramp, append a constant-curvature arc,
        # then reflect the first half about the bend bisector.
        count = max(2, round(2 * p * n / (1 + p)))
        s = math.sqrt(p * a)
        y, x = fresnel(np.linspace(0, s / math.sqrt(math.pi), count))
        ramp = math.sqrt(math.pi) * (x + 1j * y)
        t = np.linspace(p * a / 2, a / 2, max(1, n - count))
        half = np.r_[
            ramp[:-1], ramp[-1] + 1j * (np.exp(1j * t[0]) - np.exp(1j * t)) / s
        ]
        z = np.r_[half, half[-1] + np.exp(1j * a) * np.conj(half[-1] - half[-2::-1])]
        scale = abs(z[-1]) / (2 * math.sin(a / 2)) if effective else 1 / s
        z *= radius / scale
    return np.column_stack((z.real, np.sign(angle) * z.imag))


def bend(
    radius,
    angle,
    p,
    npoints,
    width,
    cross_section,
    allow_min_radius_violation,
    follow=False,
):
    xs, w = section(cross_section, width)
    r = (xs.radius or w) if radius is None else radius
    if r < xs.minimum and not allow_min_radius_violation:
        raise ValueError("Below minimum radius")
    curve = arc(r, angle, p, npoints)
    c = path(curve, cross_section, w, angle, follow)
    if not c.bbox().area():
        raise ValueError("Empty bend on layout grid")
    c.info["radius"] = r
    return c


def s_curve(size, cross_section, width, allow_min_radius_violation):
    dx, dy = size
    t = np.linspace(0, 1, 99)
    x = dx * (1.5 * t - 1.5 * t**2 + t**3)
    y = dy * t * t * (3 - 2 * t)
    if not allow_min_radius_violation:
        u, v = np.gradient(x), np.gradient(y)
        curvature = (
            abs(u * np.gradient(v) - v * np.gradient(u)) / (u * u + v * v) ** 1.5
        )
        if curvature.max() * section(cross_section, width)[0].minimum > 1:
            raise ValueError("Below minimum radius")
    return path(np.column_stack((x, y)), cross_section, width)


def draw(c, points, layer):
    if isinstance(points, kdb.DPolygon):
        c.shapes(pdk.layer(layer)).insert(points.to_itype(settings.dbu))
    elif isinstance(points, kdb.Region):
        for poly in points.each():
            c.shapes(pdk.layer(layer)).insert(poly)
    else:
        polygon(c, layer, points)


def offset(points, distance):
    x, y = np.diff(points, axis=0).T
    angle = np.unwrap(np.arctan2(y, x))
    a = np.pad(angle, 1, mode="edge")
    mid = (a[:-1] + a[1:]) / 2
    return (
        points
        + distance
        * np.column_stack((np.sin(mid), -np.cos(mid)))
        / np.cos(np.diff(a) / 2)[:, None]
    )


def concatenate(start, *segments):
    pieces = [np.array(start)]
    for segment in segments:
        if np.isscalar(segment):
            segment = np.array([[0, 0], [segment, 0]])
        vector = pieces[-1][-1] - (
            pieces[-1][-2] if len(pieces[-1]) > 1 else pieces[-2][-1]
        )
        dx, dy = np.round(vector / np.linalg.norm(vector))
        pieces.append(segment[1:] @ np.array([[dx, dy], [-dy, dx]]) + pieces[-1][-1])
    return np.vstack(pieces)


def dbu(value):
    return math.floor(value / settings.dbu + 0.5)


def snap(value):
    return dbu(value) * settings.dbu
