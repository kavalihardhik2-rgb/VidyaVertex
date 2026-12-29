"""Vidya Vertex 3.0 hybrid 3D generation: reuse, procedural templates, the AI 3D adapter, asset validation,
permissions, language switching without regeneration, and honest failure. No AI key is used (the conftest removes
them), so concept extraction uses the keyword reading; the AI 3D provider is a test double where needed."""
import json
import struct
import time

import pytest
from fastapi.testclient import TestClient

from app.accounts import store
from app.modelgen import providers, service
from app.modelgen.geometry import Builder
from app.modelgen.templates import TEMPLATES
from app.modelgen.validate import inspect_glb, validate_glb, validate_labels
from app.review import store as review_store

H = {"X-Requested-With": "vidya"}
BASE = "/api/model-generation"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("ACCOUNTS_DB", str(tmp_path / "accounts.db"))
    monkeypatch.setenv("MODELGEN_DIR", str(tmp_path / "models"))
    store._ready.clear()
    review_store.reset_for_tests()
    service._jobs.clear()
    monkeypatch.setattr(store, "ITERATIONS", 1000)
    yield tmp_path
    for c in _OPEN:
        c.__exit__(None, None, None)
    _OPEN.clear()
    providers.set_text3d_override(None)
    store._ready.clear()
    review_store.reset_for_tests()


_OPEN: list = []


def client():
    """A client whose event loop stays up for the whole test, as on the real server, so background jobs run."""
    from app.main import app
    c = TestClient(app)
    c.__enter__()
    _OPEN.append(c)
    return c


def register(c, username, role="student"):
    body = {"username": username, "password": "password123", "name": username.title(), "role": role}
    if role == "student":
        body["grade"] = 8
    assert c.post("/api/auth/register", json=body, headers=H).status_code == 200
    return c


def generate(c, wait=True, files=None, **form):
    r = c.post(f"{BASE}/jobs", data=form, files=files, headers=H)
    assert r.status_code == 200, r.text
    job = r.json()
    for _ in range(200):
        if not wait or job["state"] != "running":
            return job
        time.sleep(0.05)
        job = c.get(f"{BASE}/jobs/{job['job_id']}").json()
    raise AssertionError("job did not finish")


def test_capabilities_are_honest(env):
    caps = client().get(f"{BASE}/capabilities").json()
    assert caps["methods"]["reuse"]["available"] and caps["methods"]["procedural"]["available"]
    assert caps["methods"]["ai_3d"]["available"] is False and "No AI text-to-3D" in caps["methods"]["ai_3d"]["reason"]
    assert {t["id"] for t in caps["methods"]["procedural"]["templates"]} == {"molecule", "atom", "circuit", "bicycle", "neuron", "heart"}


def test_login_and_app_header_are_required(env):
    anon = client()
    assert anon.post(f"{BASE}/jobs", data={"topic": "ammonia"}, headers=H).status_code == 401
    c = register(client(), "kiran")
    assert c.post(f"{BASE}/jobs", data={"topic": "ammonia"}).status_code == 403
    assert c.post(f"{BASE}/jobs", data={}, headers=H).status_code == 422


def test_topic_builds_a_procedural_model_that_waits_for_review(env):
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="Carbon dioxide", grade="8", subject="Chemistry", chapter="Atoms and molecules")
    assert job["state"] == "waiting_for_review", job
    assert job["result"]["method"] == "procedural" and job["result"]["status"] == "PENDING_TEACHER_REVIEW"
    steps = {s["id"]: s["status"] for s in job["steps"]}
    assert steps["generating_geometry"] == "done" and steps["validating_asset"] == "done"
    assert steps["analysing_textbook"] == "skipped" and steps["waiting_for_review"] == "active"
    item_id = job["result"]["item_id"]
    for q in ("low", "balanced", "high"):
        assert (env / "models" / str(item_id) / f"{q}.glb").is_file()
    q = job["result"]["quality"]
    assert q["low"]["triangles"] < q["balanced"]["triangles"] < q["high"]["triangles"]
    m = c.get(f"{BASE}/models/{item_id}").json()
    assert m["title"] == "Carbon dioxide molecule (CO₂)" and m["status"] == "PENDING_TEACHER_REVIEW"
    assert m["chapter"] == "Atoms and molecules" and len(m["hotspots"]) >= 3
    glb = c.get(m["file"])
    assert glb.status_code == 200 and glb.content[:4] == b"glTF"
    assert c.get(f"{BASE}/models/{item_id}/model.glb?quality=low").content[:4] == b"glTF"
    # It is a content item with the 3D checks, and appears in the library.
    item = c.get(f"/api/content-review/items/{item_id}").json()
    checks = {x["id"]: x["result"] for x in item["checks"]["checks"]}
    assert checks["asset"] == "pass" and checks["labels"] == "pass" and checks["model_questions"] == "pass"
    lib = c.get(f"{BASE}/library").json()["models"]
    assert [x["id"] for x in lib] == [item_id] and lib[0]["chapter"] == "Atoms and molecules"
    assert c.get(f"{BASE}/library", params={"chapter": "electricity"}).json()["models"] == []


def test_existing_catalogue_model_is_reused_not_copied(env):
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="Water molecule")
    assert job["state"] == "reused" and job["result"]["catalogue_id"] == "water-molecule"
    assert {s["id"]: s["status"] for s in job["steps"]}["generating_geometry"] == "skipped"
    assert not (env / "models").exists() or not any((env / "models").iterdir())


def test_a_different_atom_is_not_mistaken_for_the_carbon_atom(env):
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="Structure of a sodium atom")
    assert job["result"]["method"] == "procedural"
    m = c.get(f"{BASE}/models/{job['result']['item_id']}").json()
    assert m["title"] == "Sodium atom" and "2, 8, 1" in m["summary"]


def test_generating_the_same_model_again_reopens_it(env):
    c = register(client(), "rao", "teacher")
    first = generate(c, topic="ammonia")
    again = generate(c, topic="Ammonia molecule")
    assert again["state"] == "reused" and again["result"]["item_id"] == first["result"]["item_id"]


def test_textbook_file_is_read(env):
    c = register(client(), "kiran")
    text = ("Chapter 12. Electricity. A simple electric circuit has a cell, a switch and a bulb joined by wires. "
            "When the switch is closed, current flows and the bulb glows.")
    job = generate(c, files={"file": ("chapter12.txt", text.encode(), "text/plain")}, grade="7")
    assert job["state"] == "waiting_for_review" and job["result"]["method"] == "procedural"
    item = c.get(f"/api/content-review/items/{job['result']['item_id']}").json()
    assert item["body"]["requested"]["source"] == "pdf" and "simple electric circuit" in item["source_text"]
    assert {s["id"]: s["status"] for s in job["steps"]}["analysing_textbook"] == "done"


def test_complex_anatomy_fails_honestly_without_an_ai_3d_provider(env):
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="Human brain")
    assert job["state"] == "failed" and job["error"]["code"] == "no_generation_method"
    assert "no AI text-to-3D service is configured" in job["error"]["message"]
    assert "Nothing was generated" in job["error"]["message"]
    assert c.get(f"{BASE}/library").json()["models"] == []
    assert {s["id"]: s["status"] for s in job["steps"]}["preparing_model"] == "failed"


class FakeText3D:
    name = "fake-text-to-3d"

    def __init__(self, data):
        self.data, self.prompts = data, []

    async def generate(self, prompt):
        self.prompts.append(prompt)
        return self.data


def _valid_glb():
    b = Builder("balanced")
    TEMPLATES["neuron"].build({}, b)
    return b.export("x")


def test_ai_3d_adapter_output_is_validated_and_reviewed(env, monkeypatch):
    from app.modelgen import concepts
    from app.modelgen.concepts import ConceptPart, Concepts

    async def fake_extract(topic, text, grade, subject):
        return Concepts(main_object="human brain", summary="Controls the body", key_parts=[
            ConceptPart(name="Cerebrum", role="Thinking and memory"),
            ConceptPart(name="Cerebellum", role="Balance and movement")]), {"provider": "test", "model": "t"}

    monkeypatch.setattr(concepts, "extract", fake_extract)
    fake = FakeText3D(_valid_glb())
    providers.set_text3d_override(fake)
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="Human brain")
    assert job["state"] == "waiting_for_review" and job["result"]["method"] == "ai_3d", job
    assert fake.prompts and "human brain" in fake.prompts[0]
    item = c.get(f"/api/content-review/items/{job['result']['item_id']}").json()
    assert {x["id"]: x["result"] for x in item["checks"]["checks"]}["ai_shape"] == "not_run"
    # A provider that returns something that is not a 3D model is refused, and nothing is saved.
    providers.set_text3d_override(FakeText3D(b"\x89PNG not a model"))
    job = generate(c, topic="Human kidney")
    assert job["state"] == "failed" and job["error"]["code"] == "invalid_asset"
    assert len(c.get(f"{BASE}/library").json()["models"]) == 1


def test_who_can_open_a_generated_model(env):
    rao, iyer = register(client(), "rao", "teacher"), register(client(), "iyer", "teacher")
    kiran, meena, arun = register(client(), "kiran"), register(client(), "meena"), register(client(), "arun")
    code = rao.post("/api/classes", json={"name": "8A"}, headers=H).json()["code"]
    class_id = rao.get("/api/classes").json()["classes"][0]["id"]
    for s in (kiran, meena):
        s.post("/api/classes/join", json={"code": code}, headers=H)
    job = generate(kiran, topic="methane")
    if job["state"] == "reused":  # methane is in the catalogue: use a model the catalogue does not have
        job = generate(kiran, topic="ammonia")
    item_id = job["result"]["item_id"]
    url = f"{BASE}/models/{item_id}"
    assert client().get(url).status_code == 401
    assert meena.get(url).status_code == 403 and meena.get(f"{url}/model.glb").status_code == 403
    assert iyer.get(url).status_code == 403 and arun.get(url).status_code == 403
    assert rao.get(url).status_code == 200  # Kiran's teacher reviews it
    rao.post(f"/api/content-review/items/{item_id}/review", json={"action": "approve"}, headers=H)
    rao.post(f"/api/content-review/items/{item_id}/assignments", json={"class_id": class_id}, headers=H)
    assert meena.get(url).json()["approved"] is True
    assert meena.get(f"{url}/model.glb?quality=high").content[:4] == b"glTF"
    assert [m["id"] for m in meena.get(f"{BASE}/library", params={"scope": "class"}).json()["models"]] == [item_id]
    assert arun.get(url).status_code == 403


def test_changing_language_translates_text_only(env, monkeypatch):
    from app.modelgen import router as mg_router
    calls = []

    async def fake_translate(data, language, grade, model_cls, allow_untested):
        calls.append(language)
        data = json.loads(json.dumps(data))
        data["title"] = "ಅಮೋನಿಯ"
        for h in data["hotspots"]:
            h["label"] = "ಭಾಗ " + h["label"]
        return model_cls.model_validate(data), {"provider": "test-double", "model": "t"}

    monkeypatch.setattr(mg_router.translation_client, "translate_structured", fake_translate)
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="ammonia")
    item_id = job["result"]["item_id"]
    files = sorted((env / "models" / str(item_id)).iterdir())
    before = [(f.name, f.stat().st_mtime_ns, f.read_bytes()) for f in files]
    r = c.post(f"{BASE}/models/{item_id}/translate", json={"language": "kn", "allow_untested": True}, headers=H).json()
    assert r["text"]["title"] == "ಅಮೋನಿಯ" and r["cached"] is False
    again = c.post(f"{BASE}/models/{item_id}/translate", json={"language": "kn", "allow_untested": True}, headers=H).json()
    assert again["cached"] is True and calls == ["kn"]
    after = [(f.name, f.stat().st_mtime_ns, f.read_bytes()) for f in sorted((env / "models" / str(item_id)).iterdir())]
    assert before == after  # the 3D files were not touched


def test_blanking_a_label_blocks_approval(env):
    c = register(client(), "rao", "teacher")
    item_id = generate(c, topic="ammonia")["result"]["item_id"]
    body = c.get(f"/api/content-review/items/{item_id}").json()["body"]
    body["hotspots"][0]["insight"] = " "
    edited = c.put(f"/api/content-review/items/{item_id}", json={"body": body}, headers=H).json()
    assert {x["id"]: x["result"] for x in edited["checks"]["checks"]}["labels"] == "fail"
    r = c.post(f"/api/content-review/items/{item_id}/review", json={"action": "approve"}, headers=H)
    assert r.status_code == 409


def test_generated_models_support_challenges(env):
    c = register(client(), "rao", "teacher")
    item_id = generate(c, topic="structure of a neuron")["result"]["item_id"]
    r = c.post(f"{BASE}/models/{item_id}/challenges", json={"mode": "quiz"}, headers=H)
    assert r.status_code == 200 and r.json()["items"]


# ------------------------------------------------------------------ validator
def _repack(glb: bytes, change) -> bytes:
    jlen = struct.unpack_from("<I", glb, 12)[0]
    gltf = json.loads(glb[20:20 + jlen])
    change(gltf)
    j = json.dumps(gltf).encode()
    j += b" " * ((4 - len(j) % 4) % 4)
    rest = glb[20 + jlen:]
    out = struct.pack("<II", len(j), 0x4E4F534A) + j + rest
    return struct.pack("<4sII", b"glTF", 2, 12 + len(out)) + out


def test_validator_accepts_every_template_at_every_quality():
    for tid, params in (("molecule", {"formula": "CH4"}), ("atom", {"z": 20}), ("circuit", {"switch": "open"}),
                        ("bicycle", {}), ("neuron", {}), ("heart", {})):
        for q in ("low", "balanced", "high"):
            b = Builder(q)
            TEMPLATES[tid].build(params, b)
            r = validate_glb(b.export(tid), q)
            assert r["ok"], (tid, q, r["errors"])
            assert validate_labels(TEMPLATES[tid].meta(params)["hotspots"], r["stats"]["bbox"])["ok"]


def test_validator_finds_broken_assets():
    good = _valid_glb()
    assert validate_glb(b"hello")["errors"][0].startswith("Not a GLB")
    assert any("JSON" in e for e in inspect_glb(good[:12] + b"\x00" * 8)["errors"])

    def bad_texture(g):
        g["materials"][0].setdefault("pbrMetallicRoughness", {})["baseColorTexture"] = {"index": 3}
    assert any("missing texture" in e for e in inspect_glb(_repack(good, bad_texture))["errors"])

    def bad_material(g):
        g["meshes"][0]["primitives"][0]["material"] = 99
    assert any("material that does not exist" in e for e in inspect_glb(_repack(good, bad_material))["errors"])

    def external(g):
        g["buffers"][0]["uri"] = "http://example.com/x.bin"
    assert any("external file" in e for e in inspect_glb(_repack(good, external))["errors"])

    def no_meshes(g):
        g["meshes"] = []
    assert any("missing geometry" in e for e in inspect_glb(_repack(good, no_meshes))["errors"])
    high = Builder("high")
    TEMPLATES["atom"].build({"z": 20}, high)
    big = validate_glb(high.export("a"), "low")  # a high-detail file is too heavy for the low level
    assert not big["ok"] and any("limit for low quality" in e for e in big["errors"])


def test_label_validation():
    hs = [{"id": "a", "label": "A", "insight": "x", "position": [0, 0, 0]},
          {"id": "a", "label": "", "insight": "y", "position": [50, 0, 0]}]
    r = validate_labels(hs, {"min": [-1, -1, -1], "max": [1, 1, 1]})
    assert not r["ok"] and any("same id" in e for e in r["errors"]) and r["warnings"]


def test_deleting_a_model_removes_its_files(env):
    c = register(client(), "file_owner", "teacher")
    job = generate(c, topic="carbon dioxide")
    item_id = job["result"]["item_id"]
    folder = env / "models" / str(item_id)
    assert folder.is_dir()
    assert c.delete(f"/api/content-review/items/{item_id}", headers=H).status_code == 200
    assert not folder.exists()
    # Folders left by a deleted account are cleared before the next generation.
    (env / "models" / "9999").mkdir()
    generate(c, topic="water molecule")
    assert not (env / "models" / "9999").exists()


def test_heart_is_built_from_its_template_and_waits_for_review(env):
    from app.modelgen.templates import find_template
    assert find_template("human heart")[0] == "heart"
    assert find_template("chambers of the heart")[0] == "heart"
    assert find_template("heart rate during exercise") is None  # a topic about heart rate is not a model of the heart
    c = register(client(), "rao", "teacher")
    job = generate(c, topic="heart")
    assert job["state"] == "waiting_for_review" and job["result"]["method"] == "procedural", job
    labels = {h["label"] for h in c.get(f"{BASE}/models/{job['result']['item_id']}").json()["hotspots"]}
    assert {"Left ventricle", "Right atrium", "Aorta", "Pulmonary artery", "Septum", "Valves"} <= labels
