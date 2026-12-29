"""Shapes lab: 3D solids built to the student's own measurements, with exact formulas.

Volumes and surface areas are calculated with the standard school formulas, so the numbers are exact
(rounded to 2 decimal places), not AI-generated.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

from vidya_shared.errors import AppError

LIMITS = (0.5, 20.0)

SHAPES = {
    "cube": {"title": "Cube", "params": {"a": "side"}, "defaults": {"a": 3}},
    "cuboid": {"title": "Cuboid", "params": {"l": "length", "b": "breadth", "h": "height"}, "defaults": {"l": 5, "b": 3, "h": 2}},
    "cylinder": {"title": "Cylinder", "params": {"r": "radius", "h": "height"}, "defaults": {"r": 2, "h": 5}},
    "cone": {"title": "Cone", "params": {"r": "radius", "h": "height"}, "defaults": {"r": 3, "h": 4}},
    "sphere": {"title": "Sphere", "params": {"r": "radius"}, "defaults": {"r": 3}},
    "hemisphere": {"title": "Hemisphere", "params": {"r": "radius"}, "defaults": {"r": 3}},
}


def _round(x: float) -> float:
    return round(x + 0.0, 2)


def validate(shape: str, raw: dict[str, float | None]) -> dict[str, float]:
    if shape not in SHAPES:
        raise AppError("unknown_shape", f"Unknown shape '{shape}'. Choose one of: {', '.join(SHAPES)}.", 404)
    out = {}
    for p, name in SHAPES[shape]["params"].items():
        v = raw.get(p)
        v = SHAPES[shape]["defaults"][p] if v is None else v
        if not (LIMITS[0] <= v <= LIMITS[1]):
            raise AppError("bad_dimension", f"The {name} must be between {LIMITS[0]} and {LIMITS[1]}.", 422)
        out[p] = float(v)
    return out


def properties(shape: str, d: dict[str, float]) -> list[dict]:
    """Returns [{name, formula, value}] using NCERT formulas."""
    pi = math.pi
    if shape == "cube":
        a = d["a"]
        rows = [("Volume", "a³", a ** 3), ("Total surface area", "6a²", 6 * a * a), ("Lateral surface area", "4a²", 4 * a * a),
                ("Diagonal", "√3 a", math.sqrt(3) * a)]
    elif shape == "cuboid":
        l, b, h = d["l"], d["b"], d["h"]
        rows = [("Volume", "l × b × h", l * b * h), ("Total surface area", "2(lb + bh + hl)", 2 * (l * b + b * h + h * l)),
                ("Lateral surface area", "2h(l + b)", 2 * h * (l + b)), ("Diagonal", "√(l² + b² + h²)", math.sqrt(l * l + b * b + h * h))]
    elif shape == "cylinder":
        r, h = d["r"], d["h"]
        rows = [("Volume", "πr²h", pi * r * r * h), ("Curved surface area", "2πrh", 2 * pi * r * h),
                ("Total surface area", "2πr(r + h)", 2 * pi * r * (r + h))]
    elif shape == "cone":
        r, h = d["r"], d["h"]
        sl = math.hypot(r, h)
        rows = [("Slant height", "l = √(r² + h²)", sl), ("Volume", "⅓πr²h", pi * r * r * h / 3),
                ("Curved surface area", "πrl", pi * r * sl), ("Total surface area", "πr(l + r)", pi * r * (sl + r))]
    elif shape == "sphere":
        r = d["r"]
        rows = [("Volume", "⁴⁄₃πr³", 4 / 3 * pi * r ** 3), ("Surface area", "4πr²", 4 * pi * r * r)]
    else:  # hemisphere
        r = d["r"]
        rows = [("Volume", "⅔πr³", 2 / 3 * pi * r ** 3), ("Curved surface area", "2πr²", 2 * pi * r * r),
                ("Total surface area", "3πr²", 3 * pi * r * r)]
    return [{"name": n, "formula": f, "value": _round(v)} for n, f, v in rows]


# ---------------------------------------------------------------- geometry
def _mat(color: str, alpha: float = 1.0):
    c = color.lstrip("#")
    rgba = [int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)] + [alpha]
    return PBRMaterial(baseColorFactor=rgba, metallicFactor=0.0, roughnessFactor=0.45,
                       alphaMode="BLEND" if alpha < 1 else "OPAQUE", doubleSided=alpha < 1)


def _paint(m, color, alpha=1.0):
    m.visual = trimesh.visual.TextureVisuals(material=_mat(color, alpha))
    return m


def _rod(p1, p2, color="#facc15", r=None):
    p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
    r = r or max(0.025, np.linalg.norm(p2 - p1) * 0.012)
    return _paint(trimesh.creation.cylinder(radius=r, segment=[p1, p2], sections=12), color)


def _revolve(profile):
    """Revolve a (radius, height) profile around the vertical axis (glTF Y-up)."""
    m = trimesh.creation.revolve(np.asarray(profile, float), sections=72)
    m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))  # Z-up -> Y-up
    return m


def build(shape: str, d: dict[str, float]) -> tuple[bytes, list[dict]]:
    """Returns (glb bytes, hotspots). Results are cached, so moving a slider back and forth does not rebuild meshes."""
    data, hot = _build_cached(shape, tuple(sorted(d.items())))
    return data, [dict(h) for h in hot]


@lru_cache(maxsize=256)
def _build_cached(shape: str, dims: tuple) -> tuple[bytes, tuple]:
    data, hot = _build(shape, dict(dims))
    return data, tuple(hot)


def _build(shape: str, d: dict[str, float]) -> tuple[bytes, list[dict]]:
    """Units: 1 unit in the model = 1 unit the student entered."""
    body_color, alpha = "#f59e0b", 0.55
    meshes, hot = [], []

    def hs(hid, label, insight, pos, normal):
        hot.append({"id": hid, "label": label, "insight": insight,
                    "position": [round(float(x), 3) for x in pos], "normal": [round(float(x), 3) for x in normal]})

    if shape in ("cube", "cuboid"):
        l, b, h = (d["a"],) * 3 if shape == "cube" else (d["l"], d["b"], d["h"])
        m = trimesh.creation.box(extents=(l, h, b))
        m.apply_translation((0, h / 2, 0))
        meshes.append(_paint(m, body_color, alpha))
        meshes.append(_rod((-l / 2, 0, b / 2), (l / 2, 0, b / 2)))
        meshes.append(_rod((l / 2, 0, b / 2), (l / 2, h, b / 2)))
        meshes.append(_rod((l / 2, 0, b / 2), (l / 2, 0, -b / 2)))
        if shape == "cube":
            hs("side", f"Side a = {l:g}", "All 12 edges of a cube are this same length.", (0, 0, b / 2), (0, -0.3, 1))
        else:
            hs("length", f"Length l = {l:g}", "The longest edge along the bottom front.", (0, 0, b / 2), (0, -0.3, 1))
            hs("height", f"Height h = {h:g}", "How tall the cuboid stands.", (l / 2, h / 2, b / 2), (1, 0, 1))
            hs("breadth", f"Breadth b = {b:g}", "The edge going back, from front to back.", (l / 2, 0, 0), (1, -0.3, 0))
        hs("face", "Faces", f"A {shape} has 6 flat faces, 12 edges and 8 corners.", (0, h, 0), (0, 1, 0))
    elif shape == "cylinder":
        r, h = d["r"], d["h"]
        meshes.append(_paint(_revolve([[0, 0], [r, 0], [r, h], [0, h]]), body_color, alpha))
        meshes.append(_rod((0, h, 0), (r, h, 0)))
        meshes.append(_rod((0, 0, 0), (0, h, 0), color="#38bdf8"))
        hs("radius", f"Radius r = {r:g}", "From the centre of the circle to its edge.", (r / 2, h, 0), (0, 1, 0.4))
        hs("height", f"Height h = {h:g}", "The straight distance between the two circles.", (0, h / 2, 0), (0, 0, 1))
        hs("curved", "Curved surface", "Unroll it and it becomes a rectangle of length 2πr and height h.", (0, h * 0.6, r), (0, 0, 1))
    elif shape == "cone":
        r, h = d["r"], d["h"]
        meshes.append(_paint(_revolve([[0, 0], [r, 0], [0, h]]), body_color, alpha))
        meshes.append(_rod((0, 0, 0), (r, 0, 0)))
        meshes.append(_rod((0, 0, 0), (0, h, 0), color="#38bdf8"))
        meshes.append(_rod((r, 0, 0), (0, h, 0), color="#f472b6"))
        hs("radius", f"Radius r = {r:g}", "The radius of the circular base.", (r / 2, 0, 0), (0, -0.2, 1))
        hs("height", f"Height h = {h:g}", "Straight up from the centre of the base to the tip.", (0, h / 2, 0), (0, 0, 1))
        hs("slant", f"Slant height l = {math.hypot(r, h):.2f}", "Along the sloping side. By Pythagoras, l² = r² + h².",
           (r / 2, h / 2, 0), (1, 0.4, 0.3))
    elif shape in ("sphere", "hemisphere"):
        r = d["r"]
        if shape == "sphere":
            m = trimesh.creation.icosphere(subdivisions=4, radius=r)
            m.apply_translation((0, r, 0))
            base = r
        else:
            prof = [[0, 0]] + [[r * math.cos(t), r * math.sin(t)] for t in np.linspace(0, math.pi / 2, 40)]
            m = _revolve(prof)
            base = 0
        meshes.append(_paint(m, body_color, alpha))
        meshes.append(_rod((0, base, 0), (r, base, 0)))
        hs("radius", f"Radius r = {r:g}", "Every point on the surface is this far from the centre.", (r / 2, base, 0), (0, 0.3, 1))
        if shape == "hemisphere":
            hs("flat", "Flat circular face", "Half of a sphere, with a flat circle of area πr² at the bottom.", (0, 0, r * 0.6), (0, -1, 0.3))
        else:
            hs("centre", "Centre", "The middle point. Any line from here to the surface is a radius.", (0, base, 0), (0, 0, 1))

    scene = trimesh.Scene()
    for i, m in enumerate(meshes):
        scene.add_geometry(m, node_name=f"{shape}_{i}")
    return scene.export(file_type="glb"), hot
