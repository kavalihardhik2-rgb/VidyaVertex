"""Mesh helpers for procedurally generated models, with three quality levels.

Same approach as tools/build_models.py (the existing 3D Explore models): simple shapes from trimesh, PBR colours,
exported as GLB. Meshes that share a colour are merged before export, which cuts draw calls in the browser.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

# Detail per quality level: icosphere subdivisions, cylinder sides, ring segments.
QUALITY = {
    "low": {"sub": 1, "sections": 8, "ring": 40},
    "balanced": {"sub": 2, "sections": 14, "ring": 72},
    "high": {"sub": 3, "sections": 24, "ring": 120},
}


class Builder:
    """Collects meshes for one quality level. Each mesh remembers its paint so equal paints can be merged."""

    def __init__(self, quality: str = "balanced"):
        self.q = QUALITY[quality]
        self.meshes: list[trimesh.Trimesh] = []

    def _add(self, m: trimesh.Trimesh, color: str, alpha=1.0, rough=0.55, metal=0.0, emissive=None):
        m.metadata["paint"] = (color, round(alpha, 3), rough, metal, emissive)
        self.meshes.append(m)
        return m

    def sphere(self, c, r, color, alpha=1.0, **kw):
        m = trimesh.creation.icosphere(subdivisions=self.q["sub"], radius=r)
        m.apply_translation(c)
        return self._add(m, color, alpha, **kw)

    def ellipsoid(self, c, radii, color, alpha=1.0, **kw):
        m = trimesh.creation.icosphere(subdivisions=self.q["sub"], radius=1.0)
        m.apply_scale(radii)
        m.apply_translation(c)
        return self._add(m, color, alpha, **kw)

    def rod(self, p1, p2, r, color, alpha=1.0, **kw):
        p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
        if np.linalg.norm(p2 - p1) < 1e-6:
            return None
        m = trimesh.creation.cylinder(radius=r, segment=[p1, p2], sections=self.q["sections"])
        return self._add(m, color, alpha, **kw)

    def cone(self, base, tip, r, color, **kw):
        base, tip = np.asarray(base, float), np.asarray(tip, float)
        axis = tip - base
        m = trimesh.creation.cone(radius=r, height=float(np.linalg.norm(axis)), sections=self.q["sections"])
        m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], axis / np.linalg.norm(axis)))
        m.apply_translation(base)
        return self._add(m, color, **kw)

    def ring(self, radius, tube, color, normal=(0, 1, 0), center=(0, 0, 0), alpha=1.0, **kw):
        m = trimesh.creation.torus(major_radius=radius, minor_radius=tube, major_sections=self.q["ring"],
                                   minor_sections=max(6, self.q["sections"] // 2))
        m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], unit(normal)))
        m.apply_translation(center)
        return self._add(m, color, alpha, **kw)

    def disc(self, center, radius, thickness, color, normal=(0, 0, 1), **kw):
        m = trimesh.creation.cylinder(radius=radius, height=thickness, sections=max(16, self.q["ring"] // 2))
        m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], unit(normal)))
        m.apply_translation(center)
        return self._add(m, color, **kw)

    def box(self, c, extents, color, alpha=1.0, transform=None, **kw):
        m = trimesh.creation.box(extents=extents)
        if transform is not None:
            m.apply_transform(transform)
        m.apply_translation(c)
        return self._add(m, color, alpha, **kw)

    def export(self, name: str) -> bytes:
        """Merge meshes that share a paint, then write one GLB."""
        groups: dict[tuple, list[trimesh.Trimesh]] = {}
        for m in self.meshes:
            groups.setdefault(m.metadata["paint"], []).append(m)
        scene = trimesh.Scene()
        for i, (paint, meshes) in enumerate(groups.items()):
            plain = [trimesh.Trimesh(vertices=m.vertices, faces=m.faces, process=False) for m in meshes]
            merged = trimesh.util.concatenate(plain)
            color, alpha, rough, metal, emissive = paint
            merged.visual = trimesh.visual.TextureVisuals(material=PBRMaterial(
                baseColorFactor=hex_rgba(color, alpha), metallicFactor=metal, roughnessFactor=rough,
                alphaMode="BLEND" if alpha < 1 else "OPAQUE", doubleSided=alpha < 1,
                emissiveFactor=hex_rgba(emissive)[:3] if emissive else None))
            scene.add_geometry(merged, node_name=f"{name}_{i}")
        return scene.export(file_type="glb")


def hex_rgba(c: str, alpha: float = 1.0) -> list[float]:
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [alpha]


def unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else np.array([0.0, 1.0, 0.0])


def rot(angle_deg: float, axis) -> np.ndarray:
    return trimesh.transformations.rotation_matrix(math.radians(angle_deg), axis)


def hotspot(hid: str, label: str, insight: str, pos, normal=None, more: str | None = None) -> dict:
    pos = [round(float(x), 3) for x in pos]
    n = unit(normal if normal is not None else pos)
    return {"id": hid, "label": label, "insight": insight, "more": more, "position": pos,
            "normal": [round(float(x), 3) for x in n]}


def question(text: str, options: list[str], answer: int, hotspot_id: str) -> dict:
    return {"question": text, "options": options, "answer": answer, "hotspot": hotspot_id}
