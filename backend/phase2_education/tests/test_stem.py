"""STEM Lab endpoints (merged from STEMVERSE-NOVEXA): topics, question bank, simulations, formula solver,
equation balancer, elements and village calculators. None of these use AI."""
import math

import pytest

from app.stem import sims, village


def test_catalogue_and_topic(client):
    r = client.get("/api/stem/catalogue")
    assert r.status_code == 200
    cat = r.json()
    assert {s["id"] for s in cat["subjects"]} == {"physics", "chemistry", "biology", "math"}
    assert len(cat["topics"]) >= 30
    t = client.get(f"/api/stem/topics/{cat['topics'][0]['id']}").json()
    assert set(t["levels"]) == {"explorer", "discoverer", "innovator"}
    assert client.get("/api/stem/topics/nope").status_code == 404


def test_questions_and_checking(client):
    r = client.get("/api/stem/questions", params={"subject": "physics", "n": 5, "seed": 3})
    qs = r.json()["questions"]
    assert 1 <= len(qs) <= 5 and all(q["subject"] == "physics" for q in qs)
    assert all(q["type"] in ("mcq", "fill", "num") for q in qs)
    q = qs[0]
    right = q["answer"] if q["type"] != "fill" else q["answer"][0]
    assert client.post("/api/stem/questions/check", json={"question": q, "response": right}).json()["correct"] is True
    assert client.post("/api/stem/questions/check", json={"question": q, "response": "zzz-wrong"}).json()["correct"] is False
    assert client.get("/api/stem/questions", params={"topic": "nope"}).status_code == 404
    assert client.get("/api/stem/questions", params={"n": 99}).status_code == 422


@pytest.mark.parametrize("sim_id", list(sims.SIMS))
def test_every_simulation_runs_with_defaults_and_is_json_safe(client, sim_id):
    r = client.post(f"/api/stem/sims/{sim_id}/run", json={"params": {}})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["simulated"] is True
    for s in out["series"]:
        assert len(s["x"]) == len(s["y"]) <= 240
        assert all(v is None or math.isfinite(v) for v in s["x"] + s["y"])


def test_simulation_parameter_validation(client):
    assert client.post("/api/stem/sims/projectile/run", json={"params": {"v": 10_000}}).status_code == 422
    assert client.post("/api/stem/sims/projectile/run", json={"params": {"v": "fast"}}).status_code == 422
    assert client.post("/api/stem/sims/circuit/run", json={"params": {"config": "Diagonal"}}).status_code == 422
    assert client.post("/api/stem/sims/unknown/run", json={"params": {}}).status_code == 404


def test_projectile_matches_textbook_range(client):
    # 20 m/s at 45 degrees from ground level, g = 9.8: range = v^2 sin(2θ) / g = 40.82 m
    out = client.post("/api/stem/sims/projectile/run", json={"params": {"v": 20, "angle": 45, "g": 9.8, "h0": 0}}).json()
    rng = next(s for s in out["scalars"] if s["label"] == "Range")["value"]
    assert rng == pytest.approx(400 / 9.8, rel=1e-3)


def test_circuit_scene_is_plain_json(client):
    out = client.post("/api/stem/sims/circuit/run", json={"params": {"config": "Series"}}).json()
    assert out["scene"]["kind"] == "bars" and len(out["scene"]["bars"]) == 3


def test_formula_solver(client):
    r = client.post("/api/stem/formulas/solve", json={"library": "physics", "name": "Newton's second law", "target": "a",
                                                      "known": {"F": 20, "m": 4}})
    assert r.json()["results"] == [5.0]
    # Only formulas from the library can be solved: no free-text expressions reach the solver.
    assert client.post("/api/stem/formulas/solve", json={"library": "physics", "name": "__import__('os')", "target": "a",
                                                         "known": {}}).status_code == 404
    assert client.post("/api/stem/formulas/solve", json={"library": "physics", "name": "Newton's second law", "target": "a",
                                                         "known": {"F": 20}}).status_code == 422


@pytest.mark.parametrize("eq,coefs", [("H2 + O2 -> H2O", [2, 1, 2]), ("Fe + O2 = Fe2O3", [4, 3, 2]),
                                      ("CH4 + O2 -> CO2 + H2O", [1, 2, 1, 2]), ("Ca(OH)2 + HCl -> CaCl2 + H2O", [1, 2, 1, 2])])
def test_balancer(client, eq, coefs):
    r = client.post("/api/stem/chem/balance", json={"equation": eq})
    assert r.status_code == 200, r.text
    assert r.json()["coefficients"] == coefs
    assert all(a["left"] == a["right"] for a in r.json()["atoms"])


@pytest.mark.parametrize("bad", ["H2 + O2", "Xx + O2 -> XxO", "H2O -> H2O2 + Na"])
def test_balancer_rejects_bad_equations(client, bad):
    r = client.post("/api/stem/chem/balance", json={"equation": bad})
    assert r.status_code == 422
    assert r.json()["error"]["message"]


def test_elements(client):
    els = client.get("/api/stem/elements").json()["elements"]
    assert len(els) == 118
    carbon = next(e for e in els if e["symbol"] == "C")
    assert carbon["z"] == 6 and carbon["shells"] == [2, 4]


def test_village_topics_and_calculators(client):
    data = client.get("/api/stem/village").json()
    assert len(data["topics"]) == 8
    assert sum(1 for t in data["topics"] if t["calculator"]) == 5
    # 80 mm on 100 m² at 75% = 0.08 × 100 × 0.75 m³ = 6,000 litres
    r = client.post("/api/stem/village/calculate", json={"topic": "Rainwater harvesting", "values": {"rain": 80, "area": 100, "eff": 75}})
    assert r.json()["results"][0]["value"] == pytest.approx(6000)
    # 60 W × 5 h × 30 days = 9 kWh; at ₹6 = ₹54
    r = client.post("/api/stem/village/calculate", json={"topic": "Electricity in the home", "values": {"watts": 60, "hours": 5, "days": 30, "tariff": 6}})
    assert [x["value"] for x in r.json()["results"]] == [pytest.approx(9), pytest.approx(54)]
    # ρgQH: 30 L/min lifted 8 m = 1000 × 9.81 × 0.0005 × 8 = 39.24 W
    r = client.post("/api/stem/village/calculate", json={"topic": "Irrigation and water flow", "values": {"flow": 30, "lift": 8, "efficiency": 60}})
    assert r.json()["results"][0]["value"] == pytest.approx(39.24)
    assert client.post("/api/stem/village/calculate", json={"topic": "Rainwater harvesting", "values": {"rain": 5000}}).status_code == 422
    assert client.post("/api/stem/village/calculate", json={"topic": "Weather and climate", "values": {}}).status_code == 404


def test_every_village_calculator_works_at_its_limits():
    for name, spec in village.CALCULATORS.items():
        for pick in (2, 3):  # min and max
            vals = {i[0]: i[pick] for i in spec["inputs"]}
            out = village.calculate(name, vals)
            assert all(math.isfinite(r["value"]) and r["value"] >= 0 for r in out["results"])
