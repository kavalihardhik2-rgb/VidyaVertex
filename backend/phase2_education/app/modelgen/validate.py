"""GLB/glTF 2.0 asset validation for generated models.

Reads the binary container directly (header, JSON and BIN chunks) and checks every reference: meshes, accessors,
buffer views, materials, textures and images. Then it loads the file with trimesh to be sure it has drawable
geometry, and checks size and triangle budgets per quality level and that the educational labels sit on the model.
"""
from __future__ import annotations

import io
import json
import math
import struct
from typing import Any, Optional

import trimesh

BUDGETS = {  # per quality level: max file size and triangles that a low-cost phone or school PC draws smoothly
    "low": {"bytes": 1_500_000, "triangles": 30_000},
    "balanced": {"bytes": 4_000_000, "triangles": 120_000},
    "high": {"bytes": 10_000_000, "triangles": 400_000},
}
_JSON, _BIN = 0x4E4F534A, 0x004E4942


def _in(index: Any, items: list) -> bool:
    return isinstance(index, int) and 0 <= index < len(items)


def inspect_glb(data: bytes) -> dict:
    """Structural check. Returns {errors, warnings, stats}."""
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, Any] = {"bytes": len(data)}
    if len(data) < 20 or data[:4] != b"glTF":
        return {"errors": ["Not a GLB file (missing the glTF header)."], "warnings": [], "stats": stats}
    _, version, length = struct.unpack_from("<4sII", data, 0)
    if version != 2:
        errors.append(f"glTF version {version} is not supported (needs 2).")
    if length != len(data):
        errors.append(f"The header says {length} bytes but the file has {len(data)}.")
    chunks, off = {}, 12
    while off + 8 <= len(data):
        clen, ctype = struct.unpack_from("<II", data, off)
        chunks.setdefault(ctype, data[off + 8: off + 8 + clen])
        off += 8 + clen  # chunk lengths include their padding
    if _JSON not in chunks:
        return {"errors": errors + ["The file has no glTF JSON chunk."], "warnings": warnings, "stats": stats}
    try:
        gltf = json.loads(chunks[_JSON].decode("utf-8").rstrip(" \x00"))
    except (UnicodeDecodeError, ValueError):
        return {"errors": errors + ["The glTF JSON chunk is not valid JSON."], "warnings": warnings, "stats": stats}
    bin_len = len(chunks.get(_BIN, b""))
    if (gltf.get("asset") or {}).get("version") != "2.0":
        errors.append("asset.version must be \"2.0\".")
    buffers = gltf.get("buffers", [])
    views = gltf.get("bufferViews", [])
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])
    textures = gltf.get("textures", [])
    images = gltf.get("images", [])
    for i, b in enumerate(buffers):
        if "uri" in b:
            errors.append(f"Buffer {i} points to an external file; generated models must be self-contained.")
        elif b.get("byteLength", 0) > bin_len:
            errors.append(f"Buffer {i} is larger than the binary data in the file.")
    for i, v in enumerate(views):
        if not _in(v.get("buffer"), buffers):
            errors.append(f"Buffer view {i} refers to a missing buffer.")
        elif v.get("byteOffset", 0) + v.get("byteLength", 0) > buffers[v["buffer"]].get("byteLength", 0):
            errors.append(f"Buffer view {i} runs past the end of its buffer.")
    for i, a in enumerate(accessors):
        if "bufferView" in a and not _in(a["bufferView"], views):
            errors.append(f"Accessor {i} refers to a missing buffer view.")
    if not meshes:
        errors.append("The file contains no meshes (missing geometry).")
    triangles, bbox_min, bbox_max = 0, [math.inf] * 3, [-math.inf] * 3
    for mi, m in enumerate(meshes):
        prims = m.get("primitives", [])
        if not prims:
            errors.append(f"Mesh {mi} has no primitives.")
        for p in prims:
            pos = (p.get("attributes") or {}).get("POSITION")
            if not _in(pos, accessors):
                errors.append(f"Mesh {mi} has no vertex positions.")
                continue
            acc = accessors[pos]
            if acc.get("count", 0) == 0:
                errors.append(f"Mesh {mi} has an empty vertex list.")
            if "min" in acc and "max" in acc:
                bbox_min = [min(a, b) for a, b in zip(bbox_min, acc["min"])]
                bbox_max = [max(a, b) for a, b in zip(bbox_max, acc["max"])]
            if "material" in p and not _in(p["material"], materials):
                errors.append(f"Mesh {mi} uses a material that does not exist.")
            if "material" not in p:
                warnings.append(f"Mesh {mi} has no material and will render plain grey.")
            mode = p.get("mode", 4)
            if "indices" in p:
                if not _in(p["indices"], accessors):
                    errors.append(f"Mesh {mi} refers to missing triangle indices.")
                elif mode == 4:
                    triangles += accessors[p["indices"]].get("count", 0) // 3
            elif mode == 4:
                triangles += acc.get("count", 0) // 3
    for i, mat in enumerate(materials):
        tex = ((mat.get("pbrMetallicRoughness") or {}).get("baseColorTexture") or {}).get("index")
        if tex is not None and not _in(tex, textures):
            errors.append(f"Material {i} uses a texture that does not exist (missing texture).")
    for i, t in enumerate(textures):
        if not _in(t.get("source"), images):
            errors.append(f"Texture {i} has no image (missing texture).")
    for i, im in enumerate(images):
        if "bufferView" in im and not _in(im["bufferView"], views):
            errors.append(f"Image {i} refers to a missing buffer view.")
        if "uri" in im and not str(im["uri"]).startswith("data:"):
            errors.append(f"Image {i} points to an external file; generated models must be self-contained.")
    bbox = None if math.inf in bbox_min else {"min": [round(x, 3) for x in bbox_min], "max": [round(x, 3) for x in bbox_max]}
    stats.update({"meshes": len(meshes), "materials": len(materials), "textures": len(textures),
                  "triangles": triangles, "bbox": bbox})
    return {"errors": errors, "warnings": warnings, "stats": stats}


def _loads(data: bytes) -> Optional[str]:
    try:
        scene = trimesh.load(io.BytesIO(data), file_type="glb", force="scene")
        if not scene.geometry or sum(len(g.faces) for g in scene.geometry.values() if hasattr(g, "faces")) == 0:
            return "The file loads but has no drawable triangles."
    except Exception as exc:  # any loader failure means a broken asset
        return f"The file could not be loaded: {str(exc)[:160]}"
    return None


def validate_glb(data: bytes, quality: str = "balanced") -> dict:
    report = inspect_glb(data)
    if not report["errors"]:
        problem = _loads(data)
        if problem:
            report["errors"].append(problem)
    budget = BUDGETS.get(quality, BUDGETS["balanced"])
    if report["stats"]["bytes"] > budget["bytes"]:
        report["errors"].append(f"{report['stats']['bytes'] // 1000} KB is over the {budget['bytes'] // 1000} KB limit "
                                f"for {quality} quality.")
    if report["stats"].get("triangles", 0) > budget["triangles"]:
        report["errors"].append(f"{report['stats']['triangles']} triangles is over the {budget['triangles']} limit for "
                                f"{quality} quality.")
    report["quality"] = quality
    report["ok"] = not report["errors"]
    return report


def validate_labels(hotspots: list[dict], bbox: Optional[dict]) -> dict:
    """Every model needs at least two labelled parts, each with text, placed on or near the model."""
    errors, warnings = [], []
    if len(hotspots) < 2:
        errors.append("The model needs at least two labelled parts.")
    ids = [h.get("id") for h in hotspots]
    if len(set(ids)) != len(ids):
        errors.append("Two labels share the same id.")
    for h in hotspots:
        if not (h.get("label") or "").strip() or not (h.get("insight") or "").strip():
            errors.append(f"Label '{h.get('id')}' has no name or no explanation (missing educational label).")
        if bbox and h.get("position"):
            lo, hi = bbox["min"], bbox["max"]
            pad = [0.3 * (b - a) + 0.1 for a, b in zip(lo, hi)]
            if any(p < a - d or p > b + d for p, a, b, d in zip(h["position"], lo, hi, pad)):
                warnings.append(f"Label '{h.get('label')}' sits away from the model.")
    return {"ok": not errors, "errors": errors, "warnings": warnings}
