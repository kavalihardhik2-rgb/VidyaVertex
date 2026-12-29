"""STEM Lab endpoints: subject topics, question bank, simulations, formula solver, chemistry tools
and village science. Everything here is calculated by fixed code, not by AI, so it works without a key."""
from __future__ import annotations

import math
from typing import Any, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from vidya_shared.errors import AppError
from app.stem import chem, elements, formulas, ncert, questions, sims, village
from app.stem.content import MODES, SUBJECTS, TOPIC, TOPICS

router = APIRouter(prefix="/api/stem", tags=["stem"])

MAX_POINTS = 240


def _num(x: Any):
    """JSON-safe number: NaN and infinity become None."""
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) or math.isinf(f) else round(f, 6)


def _thin(xs, ys):
    xs, ys = list(xs), list(ys)
    step = max(1, math.ceil(len(xs) / MAX_POINTS))
    return [_num(v) for v in xs[::step]], [_num(v) for v in ys[::step]]


# ------------------------------------------------------------------ topics
@router.get("/catalogue")
def catalogue():
    return dict(
        subjects=[dict(id=k, name=v["short"], tagline=v["tagline"]) for k, v in SUBJECTS.items()],
        modes=[dict(id=k, name=v["name"], grades=v["grades"], description=v["desc"]) for k, v in MODES.items()],
        topics=[dict(id=t["id"], subject=t["subject"], title=t["title"], grade=t["grade"], sim=t["sim"]) for t in TOPICS],
    )


@router.get("/topics/{topic_id}")
def topic(topic_id: str):
    t = TOPIC.get(topic_id)
    if not t:
        raise AppError("not_found", "That topic does not exist.", 404)
    return dict(id=t["id"], subject=t["subject"], title=t["title"], grade=t["grade"],
                textbook=ncert.links_for(t["id"]), textbook_note=ncert.NOTE, levels=t["levels"],
                formulas=t["formulas"], example=t["example"], sim=t["sim"])


# ------------------------------------------------------------------ questions
class CheckRequest(BaseModel):
    question: dict
    response: Any = None


@router.get("/questions")
def get_questions(topic: Optional[str] = Query(default=None, max_length=40),
                  subject: Optional[str] = Query(default=None, max_length=20),
                  n: int = Query(default=5, ge=1, le=15), difficulty: Optional[int] = Query(default=None, ge=1, le=3),
                  seed: Optional[int] = Query(default=None, ge=0, le=10**9)):
    if topic and topic not in TOPIC:
        raise AppError("not_found", "That topic does not exist.", 404)
    if subject and subject not in SUBJECTS:
        raise AppError("not_found", "That subject does not exist.", 404)
    picked = questions.pick(topics=[topic] if topic else None, subject=subject, n=n, diff=difficulty, seed=seed,
                            types=["mcq", "fill", "num"])
    return dict(questions=picked, note="Practice questions from the built-in bank. They are not curriculum-approved.")


@router.post("/questions/check")
def check_answer(req: CheckRequest):
    q = req.question
    if q.get("type") not in ("mcq", "fill", "num") or "answer" not in q:
        raise AppError("invalid_question", "This question can't be checked.", 422)
    try:
        ok = questions.check(q, req.response)
    except Exception:
        ok = False
    return dict(correct=bool(ok), answer=questions.answer_text(q), explain=q.get("explain", ""))


# ------------------------------------------------------------------ simulations
class SimRequest(BaseModel):
    params: dict = Field(default_factory=dict)


@router.get("/sims")
def list_sims():
    out = []
    for sid, s in sims.SIMS.items():
        out.append(dict(id=sid, subject=s["subject"], title=s["title"], assumptions=s.get("assumptions", ""),
                        whatif=s.get("whatif", []), params=s["params"]))
    return dict(sims=out)


@router.post("/sims/{sim_id}/run")
def run_sim(sim_id: str, req: SimRequest):
    spec = sims.SIMS.get(sim_id)
    if not spec:
        raise AppError("not_found", "That simulation does not exist.", 404)
    params = sims.defaults(sim_id)
    for p in spec["params"]:
        if p["name"] not in req.params:
            continue
        val = req.params[p["name"]]
        if p.get("options"):
            if val not in p["options"]:
                raise AppError("invalid_parameter", f"{p['label']} must be one of {', '.join(map(str, p['options']))}.", 422)
        else:
            try:
                val = float(val)
            except (TypeError, ValueError):
                raise AppError("invalid_parameter", f"{p['label']} must be a number.", 422)
            if not (p["min"] <= val <= p["max"]):
                raise AppError("invalid_parameter", f"{p['label']} must be between {p['min']} and {p['max']}.", 422)
            if isinstance(p["default"], int):
                val = int(round(val))
        params[p["name"]] = val
    try:
        out = sims.run(sim_id, params)
    except (ValueError, ZeroDivisionError, OverflowError) as e:
        raise AppError("simulation_failed", f"These values can't be simulated: {e}", 422)
    series = []
    for name, xs, ys in out["series"]:
        x, y = _thin(xs, ys)
        series.append(dict(name=name, x=x, y=y))
    return dict(series=series, xlabel=out.get("xlabel", ""), ylabel=out.get("ylabel", ""),
                scalars=[dict(label=k, value=_num(v[0]), unit=v[1]) for k, v in out.get("scalars", {}).items()],
                notes=out.get("notes", ""), scene=out.get("scene"), assumptions=spec.get("assumptions", ""),
                simulated=True)


# ------------------------------------------------------------------ formula solver
class SolveRequest(BaseModel):
    library: str = Field(max_length=20)
    name: str = Field(max_length=80)
    target: str = Field(max_length=10)
    known: dict[str, float] = Field(default_factory=dict)


@router.get("/formulas")
def list_formulas():
    return dict(libraries={lib: [dict(name=n, equation=eq, variables=[dict(symbol=s, description=d, unit=u, default=df)
                                                                       for s, (d, u, df) in vs.items()])
                                 for n, (eq, vs) in items.items()] for lib, items in formulas.LIBS.items()})


@router.post("/formulas/solve")
def solve_formula(req: SolveRequest):
    lib = formulas.LIBS.get(req.library)
    if not lib or req.name not in lib:
        raise AppError("not_found", "That formula is not in the library.", 404)
    eq, vars_ = lib[req.name]
    if req.target not in vars_:
        raise AppError("invalid_parameter", "Choose one of the formula's own variables to find.", 422)
    known = {}
    for sym in vars_:
        if sym == req.target:
            continue
        if sym not in req.known or not math.isfinite(req.known[sym]):
            raise AppError("invalid_parameter", f"Enter a value for {sym}.", 422)
        known[sym] = float(req.known[sym])
    try:
        steps, results, _ = formulas.solve(eq, req.target, known)
    except (ValueError, ZeroDivisionError, TypeError) as e:
        raise AppError("cannot_solve", str(e) or "No answer for these values.", 422)
    return dict(steps=[s.replace("**", "") for s in steps], results=[_num(r) for r in results], unit=vars_[req.target][1])


# ------------------------------------------------------------------ chemistry
class BalanceRequest(BaseModel):
    equation: str = Field(min_length=3, max_length=200)


@router.post("/chem/balance")
def balance(req: BalanceRequest):
    try:
        R, P, coefs = chem.balance(req.equation)
        if len(R) + len(P) > 12:
            raise ValueError("Use at most 12 substances.")
        table = chem.atom_table(R, P, coefs)
    except (ValueError, KeyError) as e:
        msg = str(e) if isinstance(e, ValueError) else f"Unknown element symbol {e}."
        raise AppError("cannot_balance", msg or "This equation can't be balanced.", 422)
    except Exception:
        raise AppError("cannot_balance", "This equation can't be read. Check the formulas, for example H2 + O2 -> H2O.", 422)
    left = " + ".join((f"{c} " if c > 1 else "") + chem.pretty(s) for s, c in zip(R, coefs[:len(R)]))
    right = " + ".join((f"{c} " if c > 1 else "") + chem.pretty(s) for s, c in zip(P, coefs[len(R):]))
    return dict(balanced=f"{left} → {right}", coefficients=coefs, reactants=R, products=P,
                atoms=[dict(element=e, left=l, right=r) for e, l, r in table])


@router.get("/elements")
def list_elements():
    out = []
    for e in elements.ELEMENTS:
        i = elements.info(e)
        out.append(dict(z=e["z"], symbol=e["sym"], name=e["name"], mass=e["mass"], group=e["group"], period=e["period"],
                        row=e["row"], col=e["col"], category=i["category"], config=i["config"], shells=i["shells"],
                        valence=i["valence"], uses=i["uses"], fact=i["fact"]))
    return dict(elements=out)


# ------------------------------------------------------------------ village science
class VillageCalcRequest(BaseModel):
    topic: str = Field(max_length=60)
    values: dict[str, float] = Field(default_factory=dict)


@router.get("/village")
def village_topics():
    out = []
    for name, t in village.TOPICS.items():
        q = village.CHECKS.get(name)
        calc = village.CALCULATORS.get(name)
        out.append(dict(
            name=name, subject=t["subject"],
            levels=dict(beginner=t["beginner"], student=t["student"], advanced=t["advanced"]),
            example=t["example"], activity=t["activity"],
            check=dict(question=q[0], options=q[1], answer_index=q[2], explain=q[3]) if q else None,
            calculator=dict(formula=calc["formula"], inputs=[dict(name=n, label=l, min=lo, max=hi, default=d, step=s, unit=u)
                                                            for n, l, lo, hi, d, s, u in calc["inputs"]]) if calc else None))
    return dict(topics=out, note="Calculator results are simplified learning estimates, not engineering advice.")


@router.post("/village/calculate")
def village_calculate(req: VillageCalcRequest):
    if req.topic not in village.CALCULATORS:
        raise AppError("not_found", "That topic has no calculator.", 404)
    try:
        return village.calculate(req.topic, req.values)
    except ValueError as e:
        raise AppError("invalid_parameter", str(e), 422)
