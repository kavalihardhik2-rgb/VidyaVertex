"""3D Explore: catalogue integrity, search, shapes lab maths, translation of insights."""
import copy
import math
from pathlib import Path

import pytest

from app import models3d
from app.models3d import solids

MODELS_DIR = Path(__file__).resolve().parents[3] / "frontend" / "public" / "models"


def test_catalogue_integrity():
    models = models3d.catalogue()
    assert len(models) == 8
    for m in models:
        assert (MODELS_DIR / f"{m['id']}.glb").is_file(), m["id"]
        assert (MODELS_DIR / f"{m['id']}.glb").read_bytes()[:4] == b"glTF"
        ids = [h["id"] for h in m["hotspots"]]
        assert len(ids) == len(set(ids)) and 4 <= len(ids) <= 9
        for h in m["hotspots"]:
            assert len(h["position"]) == 3 and len(h["normal"]) == 3
            assert len(h["insight"].split()) <= 22, (m["id"], h["id"])  # insights stay short
        assert len(m["questions"]) == 3
        for qq in m["questions"]:
            assert 0 <= qq["answer"] < len(qq["options"])
            assert qq["hotspot"] in ids


def test_list_and_detail(client):
    r = client.get("/api/models3d")
    assert r.status_code == 200 and len(r.json()["models"]) == 8 and "cone" in r.json()["shapes"]
    assert client.get("/api/models3d/dna").json()["title"] == "DNA double helix"
    assert client.get("/api/models3d/nope").status_code == 404


@pytest.mark.parametrize("query,expected", [
    ("Structure of the Atom", "carbon-atom"), ("Fundamental unit of life: animal cell", "animal-cell"),
    ("Heredity and DNA", "dna"), ("Inside our earth", "earth-layers"), ("The solar system", "solar-system"),
    ("photosynthesis in the chloroplast", "plant-cell"), ("Carbon compounds: methane", "methane"),
])
def test_search_matches(client, query, expected):
    matches = client.get("/api/models3d/search", params={"q": query}).json()["matches"]
    assert matches and matches[0]["id"] == expected


def test_search_no_match_is_honest(client):
    r = client.get("/api/models3d/search", params={"q": "rules of cricket"}).json()
    assert r["matches"] == [] and "no 3D model" in r["message"]


@pytest.mark.parametrize("shape,dims,name,expected", [
    ("cube", {"a": 3}, "Volume", 27), ("cube", {"a": 3}, "Total surface area", 54),
    ("cuboid", {"l": 5, "b": 3, "h": 2}, "Total surface area", 62),
    ("cylinder", {"r": 7, "h": 10}, "Volume", round(math.pi * 490, 2)),
    ("cone", {"r": 3, "h": 4}, "Slant height", 5), ("cone", {"r": 3, "h": 4}, "Curved surface area", round(15 * math.pi, 2)),
    ("sphere", {"r": 3}, "Volume", round(36 * math.pi, 2)), ("hemisphere", {"r": 3}, "Total surface area", round(27 * math.pi, 2)),
])
def test_solid_formulas(client, shape, dims, name, expected):
    r = client.get(f"/api/models3d/solids/{shape}", params=dims).json()
    value = next(p["value"] for p in r["properties"] if p["name"] == name)
    assert value == pytest.approx(expected, abs=0.01)
    glb = client.get(r["file"])
    assert glb.status_code == 200 and glb.content[:4] == b"glTF" and glb.headers["content-type"] == "model/gltf-binary"


def test_solid_validation(client):
    assert client.get("/api/models3d/solids/cone", params={"r": 0}).status_code == 422
    assert client.get("/api/models3d/solids/cone", params={"r": 50}).status_code == 422
    assert client.get("/api/models3d/solids/prism").status_code == 404
    assert client.get("/api/models3d/solids/cone").json()["dimensions"] == {"r": 3.0, "h": 4.0}  # defaults


def _translated(model, prefix="[kn] "):
    return {"title": prefix + model["title"], "summary": prefix + model["summary"], "note": model.get("note"),
            "hotspots": [{"id": h["id"], "label": prefix + h["label"], "insight": prefix + h["insight"], "more": h.get("more")}
                         for h in model["hotspots"]],
            "questions": [{"question": prefix + x["question"], "options": [prefix + o for o in x["options"]]} for x in model["questions"]]}


def test_translate_model(client, fake):
    m = models3d.get_model("animal-cell")
    fake.queue.append(_translated(m))
    r = client.post("/api/models3d/animal-cell/translate", json={"language": "kn", "grade": 8})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"]["hotspots"][0]["label"].startswith("[kn]")
    assert "target=kn" in fake.calls[0]["system"]  # the request to the Translation service names the language
    assert body["meta"]["language_status"] == {"kn": "tested"}


def test_translate_model_rejects_broken_structure(client, fake):
    m = models3d.get_model("dna")
    broken = _translated(m)
    broken["hotspots"] = broken["hotspots"][:-1]  # a hotspot went missing
    fake.queue += [broken, copy.deepcopy(broken)]
    r = client.post("/api/models3d/dna/translate", json={"language": "hi"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "translation_mismatch"


def test_translate_model_language_rules(client, fake):
    assert client.post("/api/models3d/dna/translate", json={"language": "en"}).status_code == 422
    assert client.post("/api/models3d/dna/translate", json={"language": "ta"}).status_code == 422  # not tested
    assert client.post("/api/models3d/nope/translate", json={"language": "hi"}).status_code == 404
    assert not fake.calls


def test_translate_needs_ai(client):
    r = client.post("/api/models3d/dna/translate", json={"language": "hi"})
    assert r.status_code == 503


@pytest.mark.parametrize("shape,dims", [
    ("cube", {"a": 3}), ("cuboid", {"l": 5, "b": 3, "h": 2}), ("cylinder", {"r": 2, "h": 5}),
    ("cone", {"r": 3, "h": 4}), ("sphere", {"r": 3}), ("hemisphere", {"r": 3}),
])
def test_solid_formulas_match_the_actual_mesh(shape, dims):
    """Independent check: measure the 3D mesh the student sees and compare with the formula values.
    Curved shapes are made of flat triangles, so they come out very slightly smaller (under 1%)."""
    import io as _io
    import trimesh
    d = solids.validate(shape, dims)
    data, _ = solids.build(shape, d)
    scene = trimesh.load(_io.BytesIO(data), file_type="glb")
    body = max(scene.geometry.values(), key=lambda g: g.volume if g.is_watertight else 0)
    props = {p["name"]: p["value"] for p in solids.properties(shape, d)}
    assert body.is_watertight
    assert body.volume == pytest.approx(props["Volume"], rel=0.01)
    total = props.get("Total surface area", props.get("Surface area"))
    assert body.area == pytest.approx(total, rel=0.01)


def test_every_model_records_provenance_and_licence():
    for m in models3d.catalogue():
        p = m.get("provenance") or {}
        for key in ("source", "creator", "licence", "modification_rights", "optimisation", "scientific_review"):
            assert p.get(key), f"{m['id']} is missing provenance.{key}"
        assert {"discover", "match", "quiz"} <= set(p["interaction_modes"])
