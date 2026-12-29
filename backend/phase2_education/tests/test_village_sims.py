"""Vidya Vertex 3.0 module 5: Science Around My Village simulations. Formulas are checked against hand calculations,
the physics against what a student should observe, and the API against bad input. No AI key is needed."""
import json
import math

import pytest

from app.review.checks import run_checks
from app.simulations import router as sim_router
from app.simulations import village_sims as vs

BASE = "/api/simulations"


def results(out):
    return {r["id"]: r["value"] for r in out["results"]}


def keys(out):
    return [o["key"] for o in out["observations"]]


# ------------------------------------------------------------------ bicycle
def test_bicycle_forces_match_hand_calculation():
    out = vs.run("bicycle", {"pedal_force": 200, "surface": "dry_tar", "slope": 0})
    r = results(out)
    assert r["drive_force"] == pytest.approx(200 * 0.17 * 16 / (44 * 0.34), abs=0.1)
    assert r["resistance"] == pytest.approx(0.005 * 80 * 9.81, abs=0.1)
    assert r["acceleration"] == pytest.approx((r["drive_force"] - r["resistance"]) / 80, abs=0.01)


def test_braking_distance_follows_v_squared_over_2a():
    out = vs.run("bicycle", {"brake_speed": 20, "brake_force": 300, "surface": "dry_tar"})
    r = results(out)
    v = 20 / 3.6
    a = (300 + 0.005 * 80 * 9.81) / 80
    assert r["brake_decel"] == pytest.approx(a, abs=0.01)
    # The simulation adds air drag, so it stops a little sooner than the drag-free textbook formula.
    assert v * v / (2 * a) * 0.9 < r["braking_distance"] <= v * v / (2 * a) + 0.05
    assert r["kinetic_energy"] == round(0.5 * 80 * v * v)
    # Doubling speed roughly quadruples the braking distance.
    d10 = results(vs.run("bicycle", {"brake_speed": 10}))["braking_distance"]
    d20 = results(vs.run("bicycle", {"brake_speed": 20}))["braking_distance"]
    assert 3.5 < d20 / d10 < 4.6


def test_less_grip_means_longer_stopping_and_skids():
    hard = {"brake_force": 1000, "brake_speed": 20}
    dist = {s: results(vs.run("bicycle", {**hard, "surface": s}))["braking_distance"] for s in vs.SURFACES}
    assert dist["mud"] > dist["wet_tar"] > dist["dry_tar"]
    assert "skid" in keys(vs.run("bicycle", {**hard, "surface": "mud"}))
    assert "skid" not in keys(vs.run("bicycle", {"brake_force": 200, "surface": "dry_tar"}))


def test_slopes_change_motion():
    flat = results(vs.run("bicycle", {"slope": 0}))["top_speed"]
    up = vs.run("bicycle", {"slope": 6})
    down = results(vs.run("bicycle", {"slope": -6}))["top_speed"]
    assert down > flat > results(up)["top_speed"]
    assert "cannot_start" in keys(vs.run("bicycle", {"slope": 8, "pedal_force": 50}))
    steep = vs.run("bicycle", {"slope": -8, "brake_force": 0})
    assert "no_stop" in keys(steep) and results(steep)["braking_distance"] is None


def test_energy_is_not_created():
    for s in vs.SURFACES:
        r = results(vs.run("bicycle", {"surface": s, "brake_force": 400}))
        assert 0 < r["heat"] <= r["kinetic_energy"]


# ------------------------------------------------------------------ other village simulations
def test_water_pump_pressure_and_suction_limit():
    r = results(vs.run("water_pump", {"water_depth": 6, "pipe_diameter": 75}))
    assert r["pressure_needed"] == pytest.approx(1000 * 9.81 * 6 / 1000, abs=0.2)
    assert r["pressure_made"] == pytest.approx(150 * 5 / (math.pi * 0.075 ** 2 / 4) / 1000, abs=0.1)
    assert r["flow"] > 0
    assert keys(vs.run("water_pump", {"pump_force": 20}))[0] == "too_weak"
    deep = vs.run("water_pump", {"water_depth": 12, "pump_force": 400})
    assert keys(deep)[0] == "suction_limit" and results(deep)["flow"] == 0
    # Narrower pipe, more friction loss.
    assert results(vs.run("water_pump", {"pipe_diameter": 15}))["friction_loss"] > \
        results(vs.run("water_pump", {"pipe_diameter": 50}))["friction_loss"]


def test_solar_panel_output():
    r = results(vs.run("solar_panel", {"light": 1000, "angle": 0, "shade": 0}))
    assert r["electric_power"] == round(1000 * 1.6 * 0.18)
    assert r["electric_power"] + r["heat"] == r["light_on_panel"]
    r60 = results(vs.run("solar_panel", {"light": 1000, "angle": 60, "shade": 0}))
    assert r60["electric_power"] == pytest.approx(r["electric_power"] / 2, abs=1)
    half = results(vs.run("solar_panel", {"light": 1000, "angle": 0, "shade": 50}))
    assert half["electric_power"] == pytest.approx(r["electric_power"] / 2, abs=1)
    assert keys(vs.run("solar_panel", {"light": 0})) == ["dark"]


def test_pressure_cooker_boiling_point():
    assert vs.boiling_point_c(0) == pytest.approx(100.0, abs=0.05)
    # A real pressure cooker at about 1 bar extra boils near 120 °C (steam tables: 120.2 °C at 201 kPa).
    assert vs.boiling_point_c(100) == pytest.approx(120.2, abs=1.0)
    temps = [vs.boiling_point_c(p) for p in range(0, 101, 10)]
    assert temps == sorted(temps)
    short = vs.run("pressure_cooker", {"time": 2})
    assert "not_boiling" in keys(short) and results(short)["steam"] == 0
    r = results(vs.run("pressure_cooker", {}))
    assert r["speedup"] > 3


def test_irrigation_flow_and_conservation():
    r = results(vs.run("irrigation", {"water_level": 2, "pipe_angle": 0, "opening": 25}))
    v = 0.6 * math.sqrt(2 * 9.81 * 2)
    assert r["speed"] == pytest.approx(v, abs=0.01)
    assert r["flow"] == pytest.approx(math.pi * 0.025 ** 2 / 4 * v * 60_000, abs=0.2)
    higher = results(vs.run("irrigation", {"water_level": 4, "pipe_angle": 0, "opening": 25}))
    assert higher["speed"] == pytest.approx(v * math.sqrt(2), abs=0.02)
    assert results(vs.run("irrigation", {"method": "drip"}))["useful_litres"] > \
        results(vs.run("irrigation", {"method": "flood"}))["useful_litres"]


@pytest.mark.parametrize("sim_id", list(vs.SIMS))
def test_every_text_and_template_is_complete(sim_id):
    text = vs.TEXT[sim_id]
    out = vs.run(sim_id, {})
    for c in vs.SIMS[sim_id]["controls"]:
        assert c["id"] in text["controls"]
        for o in c.get("options", []):
            assert o in text["options"]
    for r in out["results"]:
        assert r["id"] in text["results"]
    for f in out["formulas"]:
        assert f["id"] in text["formulas"]
    for o in out["observations"]:
        text["observations"][o["key"]].format(**o["values"])  # every placeholder has a value
    for q in text["questions"]:
        assert 0 <= q["answer"] < len(q["options"]) and q["why"]
    assert text["assumptions"]
    json.dumps(out)  # no NaN or non-JSON values


# ------------------------------------------------------------------ API
def test_api_list_get_run_and_check(client):
    sims = client.get(BASE).json()["simulations"]
    assert [s["id"] for s in sims] == ["bicycle", "water_pump", "solar_panel", "pressure_cooker", "irrigation"]
    d = client.get(f"{BASE}/bicycle").json()
    assert d["initial"]["results"] and "answer" not in json.dumps(d["text"]["questions"])
    r = client.post(f"{BASE}/bicycle/run", json={"params": {"surface": "mud", "brake_speed": 25}}).json()
    assert r["params"]["surface"] == "mud" and r["params"]["brake_speed"] == 25
    wrong = client.post(f"{BASE}/bicycle/check", json={"answers": [1, 0, 1]}).json()
    assert wrong["score"] == 1 and wrong["results"][1]["why"]
    right = [q["answer"] for q in vs.TEXT["bicycle"]["questions"]]
    assert client.post(f"{BASE}/bicycle/check", json={"answers": right}).json()["score"] == 3


@pytest.mark.parametrize("params", [{"pedal_force": 9999}, {"surface": "ice"}, {"slope": "steep"},
                                    {"brake_speed": float("nan")}])
def test_api_rejects_bad_values(params):
    with pytest.raises(Exception) as e:
        vs.run("bicycle", params)
    assert getattr(e.value, "status_code", None) == 422


def test_api_errors(client):
    assert client.get(f"{BASE}/rocket").status_code == 404
    assert client.post(f"{BASE}/bicycle/run", json={"params": {"pedal_force": -5}}).status_code == 422
    assert client.post(f"{BASE}/bicycle/check", json={"answers": [0]}).status_code == 422


def test_translation_keeps_numbers_and_caches(client, monkeypatch):
    sim_router.reset_cache_for_tests()
    calls = []

    async def fake_translate(data, language, grade, model_cls, allow_untested):
        calls.append(language)
        data = json.loads(json.dumps(data))
        data["title"] = "ಸೈಕಲ್"
        data["observations"]["stops"] = "ನಿಲ್ಲುತ್ತದೆ"  # lost its {placeholders}: must fall back to English
        data["observations"]["skid"] = "ಜಾರುತ್ತದೆ"
        return model_cls.model_validate(data), {"provider": "test-double", "model": "t"}

    monkeypatch.setattr(sim_router.translation_client, "translate_structured", fake_translate)
    body = {"language": "kn", "allow_untested": True}
    r = client.post(f"{BASE}/bicycle/translate", json=body).json()
    assert r["text"]["title"] == "ಸೈಕಲ್"
    assert r["text"]["observations"]["stops"] == vs.TEXT["bicycle"]["observations"]["stops"]
    assert r["text"]["observations"]["skid"] == "ಜಾರುತ್ತದೆ"
    assert any("English" in w for w in r["meta"]["warnings"])
    client.post(f"{BASE}/bicycle/translate", json=body)
    assert calls == ["kn"]
    assert client.post(f"{BASE}/bicycle/translate", json={"language": "en"}).status_code == 422
    sim_router.reset_cache_for_tests()


def test_simulation_review_checks():
    good = run_checks("simulation", {"sim": "bicycle", "params": {"surface": "mud"}}, language="en", grade=8,
                      subject="Physics", source_text=None)
    assert {c["id"]: c["result"] for c in good["checks"]}["sim_params"] == "pass"
    bad = run_checks("simulation", {"sim": "bicycle", "params": {"slope": 50}}, language="en", grade=8,
                     subject="Physics", source_text=None)
    assert {c["id"]: c["result"] for c in bad["checks"]}["sim_params"] == "fail"
