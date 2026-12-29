"""Chemistry engine: formula parsing, equation balancing (linear algebra),
molecule geometry library and a valency-based molecule builder."""
import re
from collections import Counter
from fractions import Fraction
from functools import reduce
from math import gcd

import numpy as np
import sympy as sp

from app.stem.elements import BY_SYM

_TOKEN = re.compile(r"([A-Z][a-z]?|\(|\)|\[|\]|\d+)")


def parse_formula(f):
    """'Ca(OH)2' -> Counter({'Ca':1,'O':2,'H':2}). Supports () [] and hydrates with '.'."""
    f = f.replace(" ", "")
    total = Counter()
    for part in f.split("."):
        m = re.match(r"^(\d+)(.*)$", part)
        mult, part = (int(m.group(1)), m.group(2)) if m else (1, part)
        toks = _TOKEN.findall(part)
        if "".join(toks) != part or not part:
            raise ValueError(f"Can't read formula '{f}'")
        stack = [Counter()]
        i = 0
        while i < len(toks):
            t = toks[i]
            if t in "([":
                stack.append(Counter())
            elif t in ")]":
                if len(stack) == 1:
                    raise ValueError("Unbalanced brackets")
                grp = stack.pop()
                n = 1
                if i + 1 < len(toks) and toks[i + 1].isdigit():
                    n = int(toks[i + 1]); i += 1
                for k, v in grp.items():
                    stack[-1][k] += v * n
            elif t.isdigit():
                raise ValueError("Number in an unexpected place")
            else:
                if t not in BY_SYM:
                    raise ValueError(f"Unknown element '{t}'")
                n = 1
                if i + 1 < len(toks) and toks[i + 1].isdigit():
                    n = int(toks[i + 1]); i += 1
                stack[-1][t] += n
            i += 1
        if len(stack) != 1:
            raise ValueError("Unbalanced brackets")
        for k, v in stack[0].items():
            total[k] += v * mult
    return total


def molar_mass(f):
    return sum(BY_SYM[k]["mass"] * v for k, v in parse_formula(f).items())


def split_equation(eq):
    eq = eq.replace("→", "=").replace("->", "=").replace("⟶", "=")
    if "=" not in eq:
        raise ValueError("Use '=' or '->' between reactants and products.")
    lhs, rhs = eq.split("=", 1)
    clean = lambda s: [re.sub(r"^\d+", "", x.strip()) for x in s.split("+") if x.strip()]
    return clean(lhs), clean(rhs)


def balance(eq):
    """Return (reactants, products, coefficients). Raises ValueError if impossible."""
    R, P = split_equation(eq)
    species = R + P
    comps = [parse_formula(s) for s in species]
    elements = sorted(set(k for c in comps for k in c))
    A = sp.Matrix([[(c.get(e, 0) if i < len(R) else -c.get(e, 0)) for i, c in enumerate(comps)] for e in elements])
    ns = A.nullspace()
    if len(ns) != 1:
        raise ValueError("This equation can't be balanced uniquely — check the formulas.")
    v = ns[0]
    lcm = reduce(lambda a, b: a * b // gcd(a, b), [sp.fraction(x)[1] for x in v])
    v = [int(x * lcm) for x in v]
    if all(x <= 0 for x in v):
        v = [-x for x in v]
    if any(x <= 0 for x in v):
        raise ValueError("No positive solution — a species may be on the wrong side.")
    g = reduce(gcd, v)
    v = [x // g for x in v]
    return R, P, v


_SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def pretty(f):
    return f.translate(_SUB)


def fmt_side(species, coefs):
    return " + ".join((f"{c} " if c != 1 else "") + pretty(s) for s, c in zip(species, coefs))


def atom_table(R, P, coefs):
    """Atom counts on each side for verification."""
    left, right = Counter(), Counter()
    for s, c in zip(R, coefs[:len(R)]):
        for k, v in parse_formula(s).items():
            left[k] += v * c
    for s, c in zip(P, coefs[len(R):]):
        for k, v in parse_formula(s).items():
            right[k] += v * c
    return [(e, left[e], right[e]) for e in sorted(set(left) | set(right))]


# ---------------- molecule library (approximate 3D geometries, Å) ----------------
def _tet(c=(0, 0, 0), d=1.09):
    s = d / np.sqrt(3)
    return [tuple(np.array(c) + s * np.array(v)) for v in [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)]]


MOLECULES = {
    "H2O": dict(name="Water", shape="Bent (104.5°)", bond="Polar covalent", hyb="sp³ on O",
                atoms=[("O", (0, 0, 0)), ("H", (0.757, 0.586, 0)), ("H", (-0.757, 0.586, 0))], bonds=[(0, 1, 1), (0, 2, 1)]),
    "CO2": dict(name="Carbon dioxide", shape="Linear (180°)", bond="Polar bonds, non-polar molecule", hyb="sp on C",
                atoms=[("C", (0, 0, 0)), ("O", (1.16, 0, 0)), ("O", (-1.16, 0, 0))], bonds=[(0, 1, 2), (0, 2, 2)]),
    "CH4": dict(name="Methane", shape="Tetrahedral (109.5°)", bond="Covalent", hyb="sp³ on C",
                atoms=[("C", (0, 0, 0))] + [("H", p) for p in _tet()], bonds=[(0, i, 1) for i in range(1, 5)]),
    "NH3": dict(name="Ammonia", shape="Trigonal pyramidal (~107°)", bond="Polar covalent", hyb="sp³ on N",
                atoms=[("N", (0, 0, 0.12)), ("H", (0.94, 0, -0.27)), ("H", (-0.47, 0.81, -0.27)), ("H", (-0.47, -0.81, -0.27))],
                bonds=[(0, 1, 1), (0, 2, 1), (0, 3, 1)]),
    "O2": dict(name="Oxygen", shape="Linear", bond="Non-polar covalent (double bond)", hyb="—",
               atoms=[("O", (-0.6, 0, 0)), ("O", (0.6, 0, 0))], bonds=[(0, 1, 2)]),
    "N2": dict(name="Nitrogen", shape="Linear", bond="Non-polar covalent (triple bond)", hyb="sp",
               atoms=[("N", (-0.55, 0, 0)), ("N", (0.55, 0, 0))], bonds=[(0, 1, 3)]),
    "H2": dict(name="Hydrogen", shape="Linear", bond="Non-polar covalent", hyb="—",
               atoms=[("H", (-0.37, 0, 0)), ("H", (0.37, 0, 0))], bonds=[(0, 1, 1)]),
    "HCl": dict(name="Hydrogen chloride", shape="Linear", bond="Polar covalent", hyb="—",
                atoms=[("H", (-0.64, 0, 0)), ("Cl", (0.64, 0, 0))], bonds=[(0, 1, 1)]),
    "C2H4": dict(name="Ethene", shape="Trigonal planar at each C (120°)", bond="Covalent (C=C)", hyb="sp²",
                 atoms=[("C", (-0.67, 0, 0)), ("C", (0.67, 0, 0)), ("H", (-1.23, 0.92, 0)), ("H", (-1.23, -0.92, 0)),
                        ("H", (1.23, 0.92, 0)), ("H", (1.23, -0.92, 0))],
                 bonds=[(0, 1, 2), (0, 2, 1), (0, 3, 1), (1, 4, 1), (1, 5, 1)]),
    "C2H2": dict(name="Ethyne", shape="Linear (180°)", bond="Covalent (C≡C)", hyb="sp",
                 atoms=[("C", (-0.6, 0, 0)), ("C", (0.6, 0, 0)), ("H", (-1.66, 0, 0)), ("H", (1.66, 0, 0))],
                 bonds=[(0, 1, 3), (0, 2, 1), (1, 3, 1)]),
    "C2H6": dict(name="Ethane", shape="Tetrahedral at each C", bond="Covalent", hyb="sp³",
                 atoms=[("C", (-0.77, 0, 0)), ("C", (0.77, 0, 0)),
                        ("H", (-1.16, 1.02, 0)), ("H", (-1.16, -0.51, 0.88)), ("H", (-1.16, -0.51, -0.88)),
                        ("H", (1.16, -1.02, 0)), ("H", (1.16, 0.51, 0.88)), ("H", (1.16, 0.51, -0.88))],
                 bonds=[(0, 1, 1), (0, 2, 1), (0, 3, 1), (0, 4, 1), (1, 5, 1), (1, 6, 1), (1, 7, 1)]),
    "C2H5OH": dict(name="Ethanol", shape="Tetrahedral carbons, bent C–O–H", bond="Covalent (polar O–H)", hyb="sp³",
                   atoms=[("C", (-1.2, -0.2, 0)), ("C", (0.25, 0.35, 0)), ("O", (1.2, -0.65, 0)), ("H", (2.05, -0.2, 0)),
                          ("H", (-1.85, 0.68, 0)), ("H", (-1.4, -0.82, 0.88)), ("H", (-1.4, -0.82, -0.88)),
                          ("H", (0.4, 0.98, 0.88)), ("H", (0.4, 0.98, -0.88))],
                   bonds=[(0, 1, 1), (1, 2, 1), (2, 3, 1), (0, 4, 1), (0, 5, 1), (0, 6, 1), (1, 7, 1), (1, 8, 1)]),
    "C6H6": dict(name="Benzene", shape="Planar hexagon (120°)", bond="Covalent with delocalised π electrons", hyb="sp²",
                 atoms=[("C", (1.39 * np.cos(a), 1.39 * np.sin(a), 0)) for a in np.arange(6) * np.pi / 3] +
                       [("H", (2.47 * np.cos(a), 2.47 * np.sin(a), 0)) for a in np.arange(6) * np.pi / 3],
                 bonds=[(i, (i + 1) % 6, 2 if i % 2 == 0 else 1) for i in range(6)] + [(i, i + 6, 1) for i in range(6)]),
    "NaCl": dict(name="Sodium chloride (ion pair from lattice)", shape="Cubic lattice in solid", bond="Ionic", hyb="—",
                 atoms=[("Na", (x, y, z)) if (x + y + z) % 2 == 0 else ("Cl", (x, y, z))
                        for x in (0, 1) for y in (0, 1) for z in (0, 1)],
                 bonds=[(i, j, 1) for i in range(8) for j in range(i + 1, 8)
                        if sum(abs(a - b) for a, b in zip([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)][i],
                                                          [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)][j])) == 1]),
}

ATOM_STYLE = {"H": ("#f8fafc", 10), "C": ("#334155", 16), "O": ("#ef4444", 16), "N": ("#3b82f6", 16),
              "Cl": ("#22c55e", 18), "Na": ("#a855f7", 18), "S": ("#facc15", 18)}

VALENCE = {"H": 1, "C": 4, "N": 3, "O": 2, "Cl": 1, "F": 1, "S": 2, "Br": 1}
EN = {"H": 2.20, "C": 2.55, "N": 3.04, "O": 3.44, "F": 3.98, "Cl": 3.16, "Br": 2.96, "S": 2.58, "Na": 0.93, "K": 0.82,
      "Mg": 1.31, "Ca": 1.00, "Al": 1.61, "Li": 0.98}

KNOWN = {  # Hill-order formula -> (name, note)
    "H2": ("Hydrogen gas", "H–H"), "O2": ("Oxygen gas", "O=O"), "N2": ("Nitrogen gas", "N≡N"), "Cl2": ("Chlorine gas", "Cl–Cl"),
    "H2O": ("Water", "Bent"), "H2O2": ("Hydrogen peroxide", "H–O–O–H"), "CO2": ("Carbon dioxide", "O=C=O"),
    "CO": ("Carbon monoxide (toxic!)", "C≡O"), "CH4": ("Methane", "Tetrahedral"), "H3N": ("Ammonia (NH₃)", "Pyramidal"),
    "ClH": ("Hydrogen chloride (HCl)", "Linear"), "C2H6": ("Ethane", "Alkane"), "C2H4": ("Ethene", "Alkene"),
    "C2H2": ("Ethyne", "Alkyne"), "C3H8": ("Propane", "Alkane (LPG)"), "C4H10": ("Butane", "Alkane (LPG)"),
    "C2H6O": ("Ethanol / dimethyl ether (isomers)", "Same formula, different structures"),
    "CH4O": ("Methanol", "Alcohol"), "CH2O": ("Methanal (formaldehyde)", "Aldehyde"),
    "CH2O2": ("Methanoic acid", "Carboxylic acid"), "C2H4O2": ("Ethanoic acid (vinegar)", "Carboxylic acid"),
    "C6H6": ("Benzene", "Aromatic"), "CCl4": ("Tetrachloromethane", "Tetrahedral"), "CH3Cl": ("Chloromethane", "Tetrahedral"),
    "HNO3": ("Nitric acid", "Oxoacid"), "H2S": ("Hydrogen sulfide", "Bent"), "N2O": ("Nitrous oxide", "Linear"),
    "C6H12O6": ("Glucose", "Sugar"), "CH5N": ("Methylamine", "Amine"), "CHN": ("Hydrogen cyanide (toxic)", "Linear"),
}


def hill(counts):
    keys = sorted(counts)
    if "C" in counts:
        keys = ["C"] + (["H"] if "H" in counts else []) + sorted(k for k in counts if k not in ("C", "H"))
    return "".join(k + (str(counts[k]) if counts[k] > 1 else "") for k in keys if counts[k] > 0)


def builder_check(counts):
    """Can these atoms form one neutral molecule using normal valencies? (graph-theory test)"""
    atoms = {k: v for k, v in counts.items() if v > 0}
    n = sum(atoms.values())
    if n < 2:
        return False, "Add at least two atoms."
    total_val = sum(VALENCE[k] * v for k, v in atoms.items())
    if total_val % 2:
        return False, f"Total valency is {total_val} (odd) — one bond would be left dangling. Every bond uses 2 bonding electrons."
    if total_val < 2 * (n - 1):
        return False, f"Not enough bonds to connect {n} atoms (need ≥ {2*(n-1)} valency, have {total_val})."
    maxv = max(VALENCE[k] for k in atoms)
    if maxv == 1 and n > 2:
        return False, "Atoms with valency 1 (H, Cl…) can only form pairs — add a C, N or O to join them."
    # a single atom can't need more bonds than all others can offer (bonds limited to triple)
    for k in atoms:
        others = total_val - VALENCE[k]
        if VALENCE[k] > others:
            return False, f"{k} needs {VALENCE[k]} bonds but the other atoms can only offer {others}."
    dbe = (total_val - 2 * (n - 1)) // 2
    return True, f"Valid! Degree of unsaturation = {dbe} (number of rings + double bonds, triple counts as 2)."


def bond_character(a, b):
    if a not in EN or b not in EN:
        return "Unknown"
    d = abs(EN[a] - EN[b])
    kind = "Ionic" if d >= 1.7 else ("Polar covalent" if d >= 0.4 else "Non-polar covalent")
    return f"{kind} (ΔEN = {d:.2f})"
