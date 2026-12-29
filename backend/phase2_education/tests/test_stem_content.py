"""Content checks for the STEM Lab: question bank integrity, every numeric generator re-checked by an independent
calculation, readable maths in generated text, and NCERT links that point at real 2026-27 chapters."""
import math
import random
import re

import pytest

from app.stem import ncert, questions
from app.stem.content import TOPIC, TOPICS

SEEDS = range(300)
NUM = r"−?-?\d+(?:\.\d+)?"


def nums(text):
    return [float(x.replace("−", "-")) for x in re.findall(NUM, text)]


# ------------------------------------------------------------------ question bank
@pytest.mark.parametrize("q", [q for q in questions.BANK if q["type"] in ("mcq", "diagram") and q.get("options")], ids=lambda q: q["id"])
def test_mcq_answer_is_one_of_distinct_options(q):
    assert q["answer"] in q["options"]
    assert len(set(q["options"])) == len(q["options"]) >= 3


def test_bank_ids_unique_and_topics_exist():
    ids = [q["id"] for q in questions.BANK]
    assert len(ids) == len(set(ids))
    assert all(q["topic"] in TOPIC for q in questions.BANK)


# ------------------------------------------------------------------ generators, re-checked independently
def independent(name, q):
    """Recompute the answer from the numbers in the question text, without the generator's own code."""
    t = q["q"]
    n = nums(t)
    if name == "g_force":
        return n[0] * n[1]
    if name == "g_kin":
        return n[0] + n[1] * n[2]
    if name == "g_ohm":
        return n[0] * n[1]
    if name == "g_series":
        return n[3] / (n[0] + n[1] + n[2])
    if name == "g_ke":
        return 0.5 * n[0] * n[1] ** 2
    if name == "g_pe":
        return n[0] * 9.8 * n[1]  # "a {m} kg box lifted {h} m (g = 9.8 m/s²)"
    if name == "g_power":
        return n[0] / n[1]
    if name == "g_wave":
        return n[0] * n[1]
    if name == "g_weight":
        return n[0] * n[1]
    if name == "g_snell":
        n2, i = n[0], n[1]
        return math.degrees(math.asin(math.sin(math.radians(i)) / n2))
    if name == "g_heat":
        return n[0] * 4200 * n[1]  # "warm {m} kg of water by {dt} °C (c = 4200 ...)"
    if name == "g_linear":
        a, sign, b, c = re.match(rf"Solve for x: (\d+)x ([+−]) (\d+) = ({NUM})", t).groups()
        b = float(b) if sign == "+" else -float(b)
        return (float(c.replace("−", "-")) - b) / float(a)
    if name == "g_quad":
        m = re.search(rf"x²(?: ([+−]) (\d*)x)?(?: ([+−]) (\d+))? = 0", t)
        sb, b, sc, c = m.groups()
        bb = 0 if sb is None else (1 if sb == "+" else -1) * (float(b) if b else 1.0)
        cc = 0 if sc is None else (1 if sc == "+" else -1) * float(c)
        return (-bb + math.sqrt(bb * bb - 4 * cc)) / 2
    if name == "g_pyth":
        return math.hypot(n[0], n[1])
    if name == "g_cyl":
        return math.pi * n[0] ** 2 * n[1]
    if name == "g_sphere":
        return 4 / 3 * math.pi * n[0] ** 3
    if name == "g_mean":
        return sum(n) / len(n)
    if name == "g_prob":
        return n[0] / (n[0] + n[1])
    if name == "g_slope":
        x1, y1, x2, y2 = n
        return (y2 - y1) / (x2 - x1)
    if name == "g_deriv":
        a, p, x = re.match(r"If f\(x\) = (\d+)x\^(\d+), find f′\((\d+)\)", t).groups()
        a, p, x = int(a), int(p), int(x)
        return a * p * x ** (p - 1)
    if name == "g_hcf":
        return math.gcd(int(n[0]), int(n[1]))
    if name == "g_ph":
        sup = "⁰¹²³⁴⁵⁶⁷⁸⁹"
        exp = re.search(r"10⁻([⁰-⁹¹²³]+)", t).group(1)
        return int("".join(str(sup.index(ch)) for ch in exp))
    if name == "g_molar":
        return n[1] / n[2]  # "1 mol of NaCl ... make 0.5 L" (the 1 in "1 mol" then NaCl has none)
    if name == "g_shell":
        from app.stem.elements import BY_SYM
        return BY_SYM[re.search(r"\((\w+)\)", t).group(1)]["z"]
    if name == "g_bacteria":
        return n[0] * 2 ** (n[2] / n[1])
    if name == "g_hw":
        q = n[0]
        return 2 * q * (1 - q)
    if name == "g_energy10":
        return n[0] / 100
    raise AssertionError(f"no independent check for {name}")


@pytest.mark.parametrize("gen", questions.GENERATORS, ids=lambda g: g.__name__)
def test_generator_answers_match_an_independent_calculation(gen):
    for s in SEEDS:
        q = gen(random.Random(s))
        if gen.__name__ == "g_molar":
            n = nums(q["q"])
            expect = n[0] / n[-1]
        else:
            expect = independent(gen.__name__, q)
        assert q["answer"] == pytest.approx(expect, rel=0.011, abs=0.011), (q["q"], q["answer"], expect)
        assert questions.check(q, q["answer"]), q
        # A typed answer with a typographic minus must be accepted too.
        if isinstance(q["answer"], (int, float)) and q["answer"] < 0:
            assert questions.check(q, str(q["answer"]).replace("-", "−"))


@pytest.mark.parametrize("gen", questions.GENERATORS, ids=lambda g: g.__name__)
def test_generated_text_reads_like_school_maths(gen):
    for s in SEEDS:
        q = gen(random.Random(s))
        for text in (q["q"], q["explain"]):
            assert not re.search(r"[−+-] -\d|[−+] −\d|− −|\+ \+|x\^1\b|(?<![\d.])0x\b|\(x − 0\)|10⁻\d", text), text


# ------------------------------------------------------------------ NCERT links
def test_every_topic_links_to_current_ncert_chapters():
    for t in TOPICS:
        links = ncert.links_for(t["id"])
        assert links, f"{t['id']} has no textbook link"
        for link in links:
            assert link["title"] and 6 <= link["grade"] <= 12


def test_links_only_use_known_books_and_valid_chapter_numbers():
    for topic_id, refs in ncert.LINKS.items():
        assert topic_id in TOPIC
        for book, ch in refs:
            assert book in ncert.BOOKS and book in ncert.GRADE
            assert 1 <= ch <= len(ncert.BOOKS[book][1])


def test_chapter_counts_match_the_2026_27_books():
    counts = {k: len(v[1]) for k, v in ncert.BOOKS.items()}
    assert counts == {"curiosity6": 12, "curiosity7": 12, "curiosity8": 13, "exploration9": 13, "science10": 13,
                      "physics11": 14, "physics12": 14, "chemistry11": 9, "chemistry12": 10, "biology11": 19,
                      "biology12": 13, "ganita6": 10, "ganita7a": 8, "ganita7b": 7, "ganita8a": 7, "ganita8b": 7,
                      "manjari9": 8, "maths10": 14, "maths11": 14, "maths12": 13}


def test_no_links_to_chapters_removed_from_the_books():
    titles = {link["title"] for t in TOPICS for link in ncert.links_for(t["id"])}
    removed = {"Periodic Classification of Elements", "Sources of Energy", "Force and Pressure", "Friction",
               "Body Movements", "Data Handling", "Knowing Our Numbers", "Mensuration", "Simple Equations"}
    assert not titles & removed


def test_topic_endpoint_returns_textbook_links(client):
    r = client.get("/api/stem/topics/p_light").json()
    assert "ncert" not in r
    assert any(b["book"] == "Curiosity, Class 8" and b["title"] == "Light: Mirrors and Lenses" for b in r["textbook"])
    assert "2026-27" in r["textbook_note"]
