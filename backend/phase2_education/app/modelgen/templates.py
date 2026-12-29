"""Procedural 3D templates (method B). Each one builds real geometry from scientific values and comes with
hand-written explanations of its parts, so the model and its labels do not depend on an AI guess.

Templates: small molecules (VSEPR shapes, real bond lengths and angles), Bohr atoms for elements 1-20, a simple
electric circuit, a bicycle drive (pedal, gears, chain, brakes) and a neuron. Where a drawing is simplified or out of
scale on purpose, the model's note says so.
"""
from __future__ import annotations

import math
import re
from typing import Optional

import numpy as np

from app.stem import elements
from .geometry import Builder, hotspot, question, rot, unit


# ===================================================================================================== molecules
CPK = {"H": ("#f2f2f2", 0.17), "C": ("#3a3a3a", 0.26), "N": ("#3050f8", 0.25), "O": ("#e8312a", 0.24),
       "Cl": ("#2fbf4a", 0.31)}
ATOM_TEXT = {
    "H": ("Hydrogen atom (white)", "Hydrogen has one electron, so it forms one covalent bond."),
    "C": ("Carbon atom (dark grey)", "Carbon has four outer electrons, so it forms four covalent bonds."),
    "N": ("Nitrogen atom (blue)", "Nitrogen has five outer electrons and usually forms three bonds."),
    "O": ("Oxygen atom (red)", "Oxygen has six outer electrons and usually forms two bonds."),
    "Cl": ("Chlorine atom (green)", "Chlorine has seven outer electrons and forms one bond."),
}


def _pyramid(angle_deg: float, n: int, length: float) -> list[np.ndarray]:
    """n bond directions around a downward axis with the given angle between each pair (VSEPR geometry)."""
    cos_a = math.cos(math.radians(angle_deg))
    # angle between two bonds at polar angle t, 360/n apart: cos A = cos²t + sin²t·cos(360/n)
    k = math.cos(2 * math.pi / n)
    c2 = (cos_a - k) / (1 - k)
    t = math.acos(math.sqrt(max(0.0, min(1.0, c2))))
    return [length * np.array([math.sin(t) * math.cos(2 * math.pi * i / n), -math.cos(t),
                               math.sin(t) * math.sin(2 * math.pi * i / n)]) for i in range(n)]


def _molecule_atoms(formula: str):
    """Atom positions in ångströms, bonds as (i, j, order), the shape name and the bond angle (or None)."""
    if formula in ("H2", "O2", "N2", "HCl"):
        a, b, length, order = {"H2": ("H", "H", 0.74, 1), "O2": ("O", "O", 1.21, 2), "N2": ("N", "N", 1.10, 3),
                               "HCl": ("H", "Cl", 1.27, 1)}[formula]
        return [(a, np.array([-length / 2, 0, 0])), (b, np.array([length / 2, 0, 0]))], [(0, 1, order)], "linear", None
    if formula == "CO2":
        return ([("C", np.zeros(3)), ("O", np.array([-1.16, 0, 0])), ("O", np.array([1.16, 0, 0]))],
                [(0, 1, 2), (0, 2, 2)], "linear", 180.0)
    if formula == "H2O":
        h = 0.96 * np.array([math.sin(math.radians(52.25)), -math.cos(math.radians(52.25)), 0])
        return ([("O", np.zeros(3)), ("H", h), ("H", h * np.array([-1, 1, 1]))], [(0, 1, 1), (0, 2, 1)], "bent", 104.5)
    if formula == "NH3":
        return ([("N", np.zeros(3))] + [("H", v) for v in _pyramid(107.0, 3, 1.01)],
                [(0, i, 1) for i in (1, 2, 3)], "trigonal pyramidal", 107.0)
    if formula == "CH4":
        d = [np.array(v) / math.sqrt(3) * 1.09 for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]
        return [("C", np.zeros(3))] + [("H", v) for v in d], [(0, i, 1) for i in (1, 2, 3, 4)], "tetrahedral", 109.5
    raise KeyError(formula)


MOLECULES = {
    "H2": ("Hydrogen molecule (H₂)", ["hydrogen gas", "hydrogen molecule", "h2"]),
    "O2": ("Oxygen molecule (O₂)", ["oxygen gas", "oxygen molecule", "o2"]),
    "N2": ("Nitrogen molecule (N₂)", ["nitrogen gas", "nitrogen molecule", "n2"]),
    "HCl": ("Hydrogen chloride (HCl)", ["hydrogen chloride", "hydrochloric acid", "hcl"]),
    "CO2": ("Carbon dioxide molecule (CO₂)", ["carbon dioxide", "co2"]),
    "H2O": ("Water molecule (H₂O)", ["water molecule", "h2o", "molecule of water", "structure of water"]),
    "NH3": ("Ammonia molecule (NH₃)", ["ammonia", "nh3"]),
    "CH4": ("Methane molecule (CH₄)", ["methane", "ch4"]),
}
_BOND_NAME = {1: "Single covalent bond", 2: "Double covalent bond", 3: "Triple covalent bond"}
_BOND_TEXT = {1: "One shared pair of electrons holds these two atoms together.",
              2: "Two shared pairs of electrons: a double bond is shorter and stronger than a single bond.",
              3: "Three shared pairs of electrons: one of the strongest bonds between two atoms."}
SCALE = 0.55  # model units per ångström


class Molecule:
    id, subject, classes = "molecule", "Chemistry", [8, 9, 10]

    def match(self, text: str) -> Optional[dict]:
        t = f" {text.lower()} "
        for formula, (_, names) in MOLECULES.items():
            if any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", t) for n in names):
                return {"formula": formula}
        return None

    def meta(self, p: dict) -> dict:
        f = p["formula"]
        title = MOLECULES[f][0]
        atoms, bonds, shape, angle = _molecule_atoms(f)
        hs, seen = [], set()
        for sym, pos in atoms:
            if sym in seen:
                continue
            seen.add(sym)
            label, insight = ATOM_TEXT[sym]
            hs.append(hotspot(f"atom_{sym.lower()}", label, insight, pos * SCALE + unit(pos if np.linalg.norm(pos) else (0, 1, 0)) * CPK[sym][1]))
        i, j, order = bonds[0]
        mid = (atoms[i][1] + atoms[j][1]) / 2 * SCALE
        length = float(np.linalg.norm(atoms[i][1] - atoms[j][1]))
        hs.append(hotspot("bond", _BOND_NAME[order], _BOND_TEXT[order], mid + np.array([0, 0.08, 0]), normal=(0, 1, 0.3),
                          more=f"Bond length about {length:.2f} Å (0.{int(round(length * 100)):03d} nm)."))
        if angle and len(atoms) > 2:
            hs.append(hotspot("shape", f"{shape.capitalize()} shape, {angle:g}°",
                              f"The bonds are {angle:g}° apart, so the molecule is {shape}.", np.array([0, 0.35, 0.1]),
                              more="Electron pairs around the central atom push each other as far apart as they can "
                                   "(VSEPR theory)."))
        n_atoms = len(atoms)
        opts = sorted({n_atoms, n_atoms + 1, max(2, n_atoms - 1)})
        qs = [question(f"How many atoms are in one {title.split(' (')[0].lower()}?", [str(o) for o in opts],
                       opts.index(n_atoms), hs[0]["id"]),
              question("What holds the atoms together?", ["Shared pairs of electrons", "Gravity", "Magnets"], 0, "bond")]
        if angle and len(atoms) > 2:
            shapes = ["linear", "bent", "tetrahedral", "trigonal pyramidal"]
            opts2 = [shape] + [s for s in shapes if s != shape][:2]
            qs.append(question("What is the shape of this molecule?", opts2, 0, "shape"))
        return {"title": title, "subject": self.subject, "classes": self.classes,
                "summary": f"{n_atoms} atoms joined by covalent bonds in a {shape} arrangement.",
                "note": "Ball-and-stick model with real bond angles. Atom sizes are drawn smaller than real so the bonds "
                        "can be seen; colours follow the usual chemistry convention.",
                "hotspots": hs, "questions": qs, "keywords": MOLECULES[f][1]}

    def build(self, p: dict, b: Builder) -> None:
        atoms, bonds, _, _ = _molecule_atoms(p["formula"])
        for sym, pos in atoms:
            b.sphere(pos * SCALE, CPK[sym][1], CPK[sym][0], rough=0.4)
        for i, j, order in bonds:
            p1, p2 = atoms[i][1] * SCALE, atoms[j][1] * SCALE
            axis = unit(p2 - p1)
            side = unit(np.cross(axis, (0, 0, 1) if abs(axis[2]) < 0.9 else (0, 1, 0)))
            offsets = [0.0] if order == 1 else [-0.045, 0.045] if order == 2 else [-0.07, 0.0, 0.07]
            for o in offsets:
                b.rod(p1 + side * o, p2 + side * o, 0.035 if order > 1 else 0.05, "#9aa0a6", rough=0.6)


# ===================================================================================================== atoms
SHELL_NAMES = ["K", "L", "M", "N"]


def _n(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def bohr_shells(z: int) -> list[int]:
    """School Bohr model (2, 8, 8, 2) for elements 1-20."""
    out, left = [], z
    for cap in (2, 8, 8, 2):
        if left <= 0:
            break
        out.append(min(cap, left))
        left -= cap
    return out


class Atom:
    id, subject, classes = "atom", "Chemistry", [8, 9]

    def match(self, text: str) -> Optional[dict]:
        t = text.lower()
        if not re.search(r"\batom|atomic structure|bohr|electron shell|electronic configuration", t):
            return None
        for e in elements.ELEMENTS[:20]:
            if re.search(rf"\b{e['name'].lower()}\b", t):
                return {"z": e["z"]}
        m = re.search(r"\b(?:element|atomic number)\s*(?:z\s*=\s*)?(\d{1,2})\b", t)
        if m and 1 <= int(m.group(1)) <= 20:
            return {"z": int(m.group(1))}
        return None

    def _data(self, z: int):
        e = elements.ELEMENTS[z - 1]
        neutrons = round(e["mass"]) - z
        shells = bohr_shells(z)
        outer = shells[-1]
        valency = 0 if (z in (2, 10, 18)) else (outer if outer <= 4 else 8 - outer)
        return e, neutrons, shells, outer, valency

    def meta(self, p: dict) -> dict:
        e, neutrons, shells, outer, valency = self._data(p["z"])
        name, z = e["name"], p["z"]
        top = self._radius(z + neutrons) + 0.07  # outer edge of the nucleus
        hs = [hotspot("nucleus", "Nucleus", f"The tiny, heavy centre of the {name.lower()} atom, holding its protons "
                      "and neutrons.", (0, top, 0), more="A real nucleus is about 100,000 times smaller than the atom."),
              hotspot("proton", "Proton (red)", f"Positive charge. {name} has {z} proton{'s' if z > 1 else ''}; the "
                      f"number of protons (atomic number {z}) is what makes it {name.lower()}.",
                      (top * 0.6, top * 0.6, top * 0.5))]
        if neutrons:
            hs.append(hotspot("neutron", "Neutron (grey)", f"No charge. The common form of {name.lower()} has "
                              f"{neutrons} neutron{'s' if neutrons > 1 else ''}.", (-top * 0.6, top * 0.6, -top * 0.5),
                              more=f"Mass number ≈ protons + neutrons = {z + neutrons}."))
        for i, n in enumerate(shells):
            r = 0.75 + 0.45 * i
            hs.append(hotspot(f"shell{i + 1}", f"{SHELL_NAMES[i]} shell: {n} electron{'s' if n > 1 else ''}",
                              f"Shell {i + 1} holds {n} of {name.lower()}'s electrons"
                              + (" (full)." if n == (2 if i == 0 else 8) else "."), (r, 0.06, 0), normal=(1, 0.3, 0)))
        hs.append(hotspot("valence", "Valence electrons", f"{outer} electron{'s' if outer > 1 else ''} in the outer "
                          f"shell. Valency of {name.lower()}: {valency}.", (0, 0.06, 0.75 + 0.45 * (len(shells) - 1)),
                          normal=(0, 0.3, 1), more="Outer electrons take part in bonding."))
        qs = [question(f"How many protons does a {name.lower()} atom have?", [str(z), str(z + 1), str(max(1, z * 2))],
                       0, "proton"),
              question(f"How many electrons are in the outer shell of {name.lower()}?",
                       sorted({str(outer), str(min(8, outer + 1)), str(max(1, outer - 1))}, key=int), None, "valence")]
        qs[1]["answer"] = qs[1]["options"].index(str(outer))
        qs.append(question("Which particle has no charge?", ["Neutron", "Proton", "Electron"], 0,
                           "neutron" if neutrons else "nucleus"))
        return {"title": f"{name} atom", "subject": self.subject, "classes": self.classes,
                "summary": f"{_n(z, 'proton')}, {_n(neutrons, 'neutron')} and {_n(z, 'electron')} arranged as "
                           f"{', '.join(map(str, shells))}.",
                "note": "Bohr model: a simplified picture used in school. The nucleus is drawn far bigger than it really "
                        "is, and electrons do not really move on fixed circles.",
                "hotspots": hs, "questions": qs, "keywords": ["atom", "atomic structure", e["name"].lower()]}

    @staticmethod
    def _radius(total: int) -> float:
        return 0.07 * max(1.0, total ** (1 / 3)) if total > 1 else 0.0

    def build(self, p: dict, b: Builder) -> None:
        e, neutrons, shells, _, _ = self._data(p["z"])
        z = p["z"]
        total = z + neutrons
        rad = self._radius(total)
        golden = math.pi * (3 - math.sqrt(5))
        # exactly z protons and the rest neutrons, mixed in a fixed order so the model is the same every time
        kinds = np.array([1] * z + [0] * neutrons)
        np.random.default_rng(z).shuffle(kinds)
        for i in range(total):  # nucleons packed on a small sphere (Fibonacci points)
            y = 1 - 2 * (i + 0.5) / total if total > 1 else 0
            r = math.sqrt(max(0.0, 1 - y * y))
            pos = rad * np.array([math.cos(golden * i) * r, y, math.sin(golden * i) * r])
            b.sphere(pos, 0.07, "#e04a3c" if kinds[i] else "#9aa0a6", rough=0.45)
        for i, n in enumerate(shells):
            r = 0.75 + 0.45 * i
            b.ring(r, 0.008, "#7b86c6", normal=(0, 1, 0), alpha=0.6)
            for k in range(n):
                a = 2 * math.pi * k / n + i * 0.4
                b.sphere((r * math.cos(a), 0, r * math.sin(a)), 0.055, "#3d8bfd", emissive="#1d4fa8")


# ===================================================================================================== circuit
class Circuit:
    id, subject, classes = "circuit", "Physics", [6, 7, 8, 10]

    def match(self, text: str) -> Optional[dict]:
        t = text.lower()
        if re.search(r"electric circuit|simple circuit|circuit diagram|closed circuit|open circuit|bulb.*(cell|battery)|"
                     r"(cell|battery).*bulb", t):
            return {"switch": "open" if re.search(r"open circuit|switch (is )?off", t) else "closed"}
        return None

    def meta(self, p: dict) -> dict:
        closed = p.get("switch", "closed") == "closed"
        hs = [hotspot("cell", "Electric cell", "Its chemical energy pushes charge round the circuit. The longer "
                      "terminal is positive (+).", (-1.0, 0.25, 0), normal=(-1, 0.4, 0),
                      more="Several cells joined together make a battery."),
              hotspot("switch", f"Switch ({'closed' if closed else 'open'})",
                      "A closed switch completes the circuit so current can flow. Open it and the bulb goes out."
                      if closed else "The switch is open, so there is a gap: no current flows and the bulb stays off.",
                      (0, 0.2, 0.62), normal=(0, 1, 0.4)),
              hotspot("bulb", "Bulb", "Current through the thin filament heats it until it glows: electrical energy "
                      "becomes light and heat.", (1.0, 0.65, 0), normal=(1, 0.5, 0)),
              hotspot("wire", "Connecting wire", "Copper wire is a good conductor; its plastic cover is an insulator "
                      "that keeps us safe.", (0, 0.08, -0.62), normal=(0, 0.6, -1)),
              hotspot("current", "Direction of current", "By convention, current flows from the + terminal of the "
                      "cell, round the circuit, to the − terminal.", (-0.5, 0.1, 0.62), normal=(0, 0.6, 1),
                      more="Electrons actually move the other way, from − to +.")]
        qs = [question("What must happen for the bulb to glow?", ["The circuit must be closed", "The wire must be cut",
                                                                  "The cell must be removed"], 0, "switch"),
              question("Which energy change happens in the bulb?", ["Electrical → light and heat", "Light → chemical",
                                                                    "Heat → electrical"], 0, "bulb"),
              question("Why is the wire made of copper?", ["It conducts electricity well", "It is an insulator",
                                                           "It is a magnet"], 0, "wire")]
        return {"title": "Simple electric circuit", "subject": self.subject, "classes": self.classes,
                "summary": "A cell, a switch, a bulb and wires joined in a closed loop.",
                "note": "Parts are drawn as simple shapes, not to scale. Arrows show conventional current.",
                "hotspots": hs, "questions": qs, "keywords": ["circuit", "electricity", "cell", "bulb", "switch"]}

    def build(self, p: dict, b: Builder) -> None:
        closed = p.get("switch", "closed") == "closed"
        b.box((0, -0.06, 0), (2.6, 0.06, 1.6), "#c9a26b", rough=0.9)  # wooden board
        w = "#c0392b"
        corners = [(-1.0, 0.05, -0.6), (1.0, 0.05, -0.6), (1.0, 0.05, 0.6), (-1.0, 0.05, 0.6)]
        b.rod(corners[0], corners[1], 0.02, w)
        b.rod(corners[1], (1.0, 0.05, -0.15), 0.02, w)
        b.rod((1.0, 0.05, 0.15), corners[2], 0.02, w)
        b.rod(corners[2], (0.25, 0.05, 0.6), 0.02, w)
        b.rod((-0.25, 0.05, 0.6), corners[3], 0.02, w)
        b.rod(corners[3], (-1.0, 0.05, 0.3), 0.02, w)
        b.rod((-1.0, 0.05, -0.3), corners[0], 0.02, w)
        # cell: long cylinder lying along z, + terminal nub at the +z end
        b.rod((-1.0, 0.12, -0.3), (-1.0, 0.12, 0.3), 0.11, "#2d3436", metal=0.3)
        b.rod((-1.0, 0.12, 0.3), (-1.0, 0.12, 0.36), 0.04, "#d4af37", metal=0.8)
        b.rod((-1.0, 0.12, 0.0), (-1.0, 0.12, 0.3), 0.112, "#e17055")  # + half coloured
        # switch: two posts and a lever
        b.rod((-0.25, 0.0, 0.6), (-0.25, 0.1, 0.6), 0.03, "#636e72")
        b.rod((0.25, 0.0, 0.6), (0.25, 0.1, 0.6), 0.03, "#636e72")
        tip = (0.25, 0.1, 0.6) if closed else (0.18, 0.4, 0.6)
        b.rod((-0.25, 0.1, 0.6), tip, 0.018, "#b2bec3", metal=0.7)
        # bulb on a holder at the right side
        b.rod((1.0, 0.0, -0.15), (1.0, 0.25, -0.15), 0.015, w)
        b.rod((1.0, 0.0, 0.15), (1.0, 0.25, 0.15), 0.015, w)
        b.rod((1.0, 0.25, 0), (1.0, 0.38, 0), 0.1, "#b2bec3", metal=0.6)
        b.sphere((1.0, 0.6, 0), 0.22, "#fff6d5" if closed else "#eef2f3", alpha=0.45,
                 emissive="#ffd166" if closed else None)
        b.rod((0.96, 0.45, -0.04), (1.0, 0.62, 0.0), 0.008, "#ff9f1c", emissive="#ff9f1c" if closed else None)
        b.rod((1.0, 0.62, 0.0), (1.04, 0.45, 0.04), 0.008, "#ff9f1c", emissive="#ff9f1c" if closed else None)
        if closed:  # conventional current arrows: + terminal (z=+0.36) -> switch -> bulb -> back to −
            for base, tip_ in (((-1.0, 0.12, 0.6), (-0.7, 0.12, 0.6)), ((0.5, 0.12, 0.6), (0.8, 0.12, 0.6)),
                               ((0.8, 0.12, -0.6), (0.5, 0.12, -0.6)), ((-0.5, 0.12, -0.6), (-0.8, 0.12, -0.6))):
                b.cone(base, tip_, 0.05, "#fdcb6e")


# ===================================================================================================== bicycle drive
class Bicycle:
    id, subject, classes = "bicycle", "Physics", [7, 8, 9]
    FRONT_TEETH, REAR_TEETH = 44, 16

    def match(self, text: str) -> Optional[dict]:
        t = text.lower()
        return {} if re.search(r"bicycle|cycle (chain|gear|brake|pedal|mechanism)|\bbike\b", t) else None

    def meta(self, p: dict) -> dict:
        ratio = self.FRONT_TEETH / self.REAR_TEETH
        hs = [hotspot("pedal", "Pedal and crank", "Your push on the pedal turns the crank. Force × crank length = "
                      "turning effect (torque).", (0.0, -0.25, 0.42), normal=(0, -0.2, 1),
                      more="A longer crank gives more turning effect for the same push."),
              hotspot("chainring", f"Front gear: {self.FRONT_TEETH} teeth", "The big front gear pulls the chain.",
                      (0.0, 0.34, 0.12), normal=(0, 0.5, 1)),
              hotspot("chain", "Chain", "The chain carries the turning from the front gear to the rear gear.",
                      (0.55, 0.3, 0.12), normal=(0, 1, 0.4), more="Oil reduces friction between the chain links."),
              hotspot("sprocket", f"Rear gear: {self.REAR_TEETH} teeth",
                      f"{self.FRONT_TEETH} ÷ {self.REAR_TEETH} ≈ {ratio:.2f}: one turn of the pedals turns the back "
                      f"wheel about {ratio:.2f} times.", (1.1, 0.14, 0.12), normal=(0.3, 0.6, 1)),
              hotspot("tyre", "Tyre and road", "Friction between the tyre and the road pushes the bicycle forward and "
                      "stops it skidding.", (1.1, -0.66, 0.0), normal=(0, -1, 0.3),
                      more="Treads on the tyre increase grip on wet roads."),
              hotspot("brake", "Brake pad", "Brake pads rub on the wheel rim. Friction turns kinetic energy into heat "
                      "and slows the bicycle.", (1.1, 0.62, -0.08), normal=(0.2, 1, 0),
                      more="Braking distance grows with the square of speed: double the speed, about four times the "
                           "distance.")]
        qs = [question("What carries the turning from the pedals to the back wheel?", ["The chain", "The brake",
                                                                                         "The tyre"], 0, "chain"),
              question(f"With {self.FRONT_TEETH} and {self.REAR_TEETH} teeth, how many times does the back wheel turn "
                       "for one pedal turn?", [f"{ratio:.2f}", "1", f"{1 / ratio:.2f}"], 0, "sprocket"),
              question("Which force lets the brakes slow the bicycle?", ["Friction", "Magnetism", "Buoyancy"], 0,
                       "brake")]
        return {"title": "Bicycle drive and brakes", "subject": self.subject, "classes": self.classes,
                "summary": "How pedals, gears and a chain turn the wheel, and how friction moves and stops a bicycle.",
                "note": "Simplified: one gear at each end, frame drawn as simple tubes. Teeth counts are typical values.",
                "hotspots": hs, "questions": qs, "keywords": ["bicycle", "friction", "gear", "chain", "brake", "force"]}

    def _wheel(self, b: Builder, cx: float):
        b.ring(0.62, 0.05, "#2d2d2d", normal=(0, 0, 1), center=(cx, 0, 0), rough=0.9)
        b.ring(0.56, 0.015, "#b2bec3", normal=(0, 0, 1), center=(cx, 0, 0), metal=0.8)
        spokes = 12 if b.q["sub"] > 1 else 8
        for k in range(spokes):
            a = 2 * math.pi * k / spokes
            b.rod((cx, 0, 0), (cx + 0.55 * math.cos(a), 0.55 * math.sin(a), 0), 0.005, "#dfe6e9", metal=0.8)
        b.rod((cx, 0, -0.06), (cx, 0, 0.06), 0.035, "#636e72", metal=0.6)

    def build(self, p: dict, b: Builder) -> None:
        self._wheel(b, -1.1)
        self._wheel(b, 1.1)
        frame = "#0984e3"
        bb, seat, head, rear = (0, 0, 0), (0.35, 0.75, 0), (-0.85, 0.7, 0), (1.1, 0, 0)
        for p1, p2 in ((bb, seat), (bb, head), (seat, head), (bb, rear), (seat, rear), (head, (-1.1, 0, 0))):
            b.rod(p1, p2, 0.03, frame, metal=0.3)
        b.box((0.38, 0.82, 0), (0.28, 0.05, 0.1), "#2d3436")  # saddle
        b.rod((-0.85, 0.7, 0), (-0.8, 0.9, 0), 0.025, "#636e72")
        b.rod((-0.8, 0.9, -0.25), (-0.8, 0.9, 0.25), 0.02, "#636e72")  # handlebar
        # gears with teeth
        z = 0.1
        for (cx, r, teeth) in ((0.0, 0.26, self.FRONT_TEETH), (1.1, 0.1, self.REAR_TEETH)):
            b.disc((cx, 0, z), r, 0.015, "#b2bec3", metal=0.85)
            shown = teeth if b.q["sub"] > 1 else teeth // 2
            for k in range(shown):
                a = 2 * math.pi * k / shown
                b.box((cx + (r + 0.012) * math.cos(a), (r + 0.012) * math.sin(a), z), (0.018, 0.018, 0.012),
                      "#95a5a6", transform=rot(math.degrees(a), (0, 0, 1)), metal=0.85)
        # chain: upper and lower straight runs plus links
        for y1, y2 in ((0.29, 0.13), (-0.29, -0.13)):
            b.rod((0.0, y1, z), (1.1, y2, z), 0.012, "#4b4b4b", metal=0.7)
        # crank and pedals
        b.rod((0, 0, 0.13), (0, -0.4, 0.13), 0.02, "#636e72", metal=0.7)
        b.box((0, -0.42, 0.22), (0.16, 0.03, 0.08), "#2d3436")
        b.rod((0, 0, -0.13), (0, 0.4, -0.13), 0.02, "#636e72", metal=0.7)
        b.box((0, 0.42, -0.22), (0.16, 0.03, 0.08), "#2d3436")
        # rear brake: caliper and pads on the rim
        b.rod((1.0, 0.75, 0), (1.1, 0.68, 0), 0.015, "#636e72")
        for s in (-1, 1):
            b.box((1.1, 0.58, 0.04 * s), (0.08, 0.03, 0.02), "#e17055")


# ===================================================================================================== neuron
class Neuron:
    id, subject, classes = "neuron", "Biology", [9, 10]

    def match(self, text: str) -> Optional[dict]:
        return {} if re.search(r"\bneuron|nerve cell|structure of (a )?nerve", text.lower()) else None

    def meta(self, p: dict) -> dict:
        hs = [hotspot("dendrite", "Dendrites", "Short branches that receive messages from other nerve cells.",
                      (-1.15, 0.35, 0.1), normal=(-1, 0.4, 0)),
              hotspot("cell_body", "Cell body", "Contains the nucleus and keeps the neuron alive.",
                      (-0.75, 0.28, 0.12), normal=(0, 1, 0.4)),
              hotspot("nucleus", "Nucleus", "Holds the cell's DNA and controls its work.", (-0.75, 0.05, 0.25),
                      normal=(0, 0.3, 1)),
              hotspot("axon", "Axon", "A long fibre that carries the nerve impulse away from the cell body.",
                      (0.0, 0.14, 0.05), normal=(0, 1, 0.3), more="Some axons are over a metre long."),
              hotspot("myelin", "Myelin sheath", "A fatty covering that insulates the axon and speeds up the impulse.",
                      (0.35, 0.13, 0.08), normal=(0, 1, 0.5)),
              hotspot("node", "Node of Ranvier", "A gap in the myelin; the impulse jumps from node to node.",
                      (0.62, 0.08, 0.05), normal=(0, 1, 0.3)),
              hotspot("terminal", "Axon terminals", "Endings that pass the message to the next cell across a tiny gap "
                      "called a synapse.", (1.45, 0.2, 0.05), normal=(1, 0.5, 0))]
        qs = [question("Which part receives messages from other cells?", ["Dendrites", "Axon terminals", "Myelin"], 0,
                       "dendrite"),
              question("Which way does the impulse travel?", ["Dendrites → cell body → axon", "Axon → dendrites",
                                                              "It does not move"], 0, "axon"),
              question("What does the myelin sheath do?", ["Insulates the axon and speeds up the impulse",
                                                           "Makes food", "Stores DNA"], 0, "myelin")]
        return {"title": "Neuron (nerve cell)", "subject": self.subject, "classes": self.classes,
                "summary": "A nerve cell receives messages on its dendrites and sends them along its axon.",
                "note": "Simplified diagram; real neurons have many more branches and the axon is far longer.",
                "hotspots": hs, "questions": qs, "keywords": ["neuron", "nerve cell", "nervous system", "axon"]}

    def build(self, p: dict, b: Builder) -> None:
        soma = np.array([-0.75, 0.0, 0.0])
        b.ellipsoid(soma, (0.26, 0.22, 0.22), "#d980fa", alpha=0.55)
        b.sphere(soma + (0, 0, 0.06), 0.08, "#6c3483")
        rng = np.random.default_rng(7)  # fixed seed: the same model every time
        for k in range(7):
            a = 2 * math.pi * k / 7 + 0.4
            d = unit((-0.6 + 0.6 * math.cos(a), math.sin(a), 0.4 * math.cos(2 * a)))
            if d[0] > 0.2:
                d[0] = -d[0]
            p1 = soma + d * 0.2
            p2 = p1 + d * 0.35
            b.rod(p1, p2, 0.025, "#be2edd")
            for s in (-1, 1):
                tip = p2 + unit(d + s * 0.6 * unit(np.cross(d, (0, 0, 1))) + rng.normal(0, 0.1, 3)) * 0.2
                b.rod(p2, tip, 0.012, "#be2edd")
        start, end = soma + (0.24, 0, 0), np.array([1.3, 0, 0])
        b.rod(start, end, 0.03, "#be2edd")
        x = 0.0
        while x < 1.15:  # myelin segments with gaps (nodes)
            b.rod((x, 0, 0), (x + 0.24, 0, 0), 0.075, "#f6e58d", rough=0.7)
            x += 0.31
        for k in range(5):
            a = (k - 2) * 0.35
            tip = end + 0.22 * np.array([math.cos(a), math.sin(a), 0.3 * math.sin(2 * a)])
            b.rod(end, tip, 0.015, "#be2edd")
            b.sphere(tip, 0.035, "#e056fd")


class Heart:
    """A labelled teaching model of the human heart (front view). Like the textbook diagram, the heart's left side
    is on the viewer's right. Blue = blood low in oxygen, red = blood rich in oxygen."""
    id, subject, classes = "heart", "Biology", [10, 11]
    BLUE, DARK_BLUE, RED, DARK_RED = "#4a69bd", "#1e3799", "#c0392b", "#a93226"

    def match(self, text: str) -> Optional[dict]:
        t = text.lower()
        if re.search(r"\bheart\s*(rate|beat|attack|disease|failure)", t) and not re.search(r"structure|chamber|model", t):
            return None
        return {} if re.search(r"\b(human |mammalian )?heart\b|\bcardiac\b|chambers? of the heart", t) else None

    def meta(self, p: dict) -> dict:
        hs = [hotspot("right_atrium", "Right atrium", "Receives blood low in oxygen from the body through the vena cava.",
                      (-0.62, 0.62, 0.22), normal=(-1, 0.4, 0.6)),
              hotspot("right_ventricle", "Right ventricle", "Pumps blood low in oxygen to the lungs through the "
                      "pulmonary artery.", (-0.38, -0.3, 0.42), normal=(-0.3, 0, 1)),
              hotspot("left_atrium", "Left atrium", "Receives oxygen-rich blood from the lungs through the pulmonary "
                      "veins.", (0.6, 0.66, 0.1), normal=(1, 0.4, 0.4)),
              hotspot("left_ventricle", "Left ventricle", "Pumps oxygen-rich blood to the whole body through the aorta. "
                      "Its wall is the thickest because it pumps the farthest.", (0.45, -0.45, 0.36),
                      normal=(0.4, -0.2, 1), more="It squeezes about 70 mL of blood with every beat."),
              hotspot("septum", "Septum", "A muscular wall that keeps oxygen-rich and oxygen-poor blood from mixing.",
                      (0.0, -0.25, 0.3), normal=(0, 0, 1)),
              hotspot("valves", "Valves", "Flaps between the chambers that open one way only, so blood cannot flow "
                      "backwards. Their closing makes the 'lub-dub' sound.", (-0.38, 0.2, 0.25), normal=(0, 0.3, 1)),
              hotspot("aorta", "Aorta", "The largest artery. Carries oxygen-rich blood from the left ventricle to the "
                      "body.", (0.2, 1.3, 0.05), normal=(0, 1, 0.3)),
              hotspot("pulmonary_artery", "Pulmonary artery", "Carries blood low in oxygen from the right ventricle to "
                      "the lungs. It is the only artery that carries oxygen-poor blood.", (-0.2, 1.0, 0.32),
                      normal=(-0.3, 0.6, 1)),
              hotspot("pulmonary_veins", "Pulmonary veins", "Bring oxygen-rich blood from the lungs back to the left "
                      "atrium.", (0.98, 0.55, -0.15), normal=(1, 0, 0)),
              hotspot("vena_cava", "Vena cava", "Two large veins that bring blood low in oxygen from the body to the "
                      "right atrium.", (-0.6, 1.25, 0.0), normal=(-1, 0.4, 0))]
        qs = [question("Which chamber pumps blood to the whole body?", ["Left ventricle", "Right atrium",
                                                                        "Right ventricle"], 0, "left_ventricle"),
              question("Where does the pulmonary artery take blood?", ["To the lungs", "To the brain",
                                                                       "To the left atrium"], 0, "pulmonary_artery"),
              question("What stops blood from flowing backwards in the heart?", ["Valves", "The septum",
                                                                                 "The aorta"], 0, "valves")]
        return {"title": "Human heart", "subject": self.subject, "classes": self.classes,
                "summary": "The heart has four chambers and pumps blood twice in each round: to the lungs and to "
                           "the body (double circulation).",
                "note": "Simplified teaching model, not to scale. Shown from the front, so the heart's left side is "
                        "on your right. Blue = blood low in oxygen, red = oxygen-rich blood.",
                "hotspots": hs, "questions": qs,
                "keywords": ["heart", "human heart", "circulatory system", "double circulation", "ventricle", "atrium"]}

    def _tube(self, b: Builder, pts, r, color):
        pts = [np.asarray(x, float) for x in pts]
        for a, c in zip(pts, pts[1:]):
            b.rod(a, c, r, color)
        for x in pts[1:-1]:
            b.sphere(x, r, color)  # smooth joints

    def build(self, p: dict, b: Builder) -> None:
        # Outer heart muscle (see-through, so the chambers show), tilted like a real heart.
        b.ellipsoid((0.02, -0.05, 0.0), (0.88, 1.0, 0.62), "#e17055", alpha=0.12, rough=0.8)
        b.cone((0.15, -0.75, 0.0), (0.28, -1.12, 0.0), 0.32, "#e17055", alpha=0.12, rough=0.8)
        # Chambers: right side (viewer's left) blue, left side (viewer's right) red.
        b.ellipsoid((-0.45, 0.45, 0.02), (0.3, 0.27, 0.3), self.BLUE, alpha=0.92)          # right atrium
        b.ellipsoid((-0.3, -0.28, 0.1), (0.36, 0.52, 0.33), self.BLUE, alpha=0.92)         # right ventricle
        b.ellipsoid((0.42, 0.48, -0.08), (0.28, 0.24, 0.28), self.RED, alpha=0.92)         # left atrium
        b.ellipsoid((0.28, -0.36, -0.02), (0.36, 0.6, 0.36), self.RED, alpha=0.92)         # left ventricle
        b.ellipsoid((0.28, -0.36, -0.02), (0.46, 0.7, 0.45), "#922b21", alpha=0.15)         # thick left wall
        b.box((0.0, -0.22, 0.02), (0.08, 0.95, 0.55), "#b33939", transform=rot(-8, (0, 0, 1)))  # septum
        # Valves (one-way flaps)
        for c, n in (((-0.38, 0.18, 0.06), (0, 1, 0)), ((0.36, 0.18, -0.05), (0, 1, 0)),
                     ((-0.12, 0.3, 0.26), (0.2, 1, 0.2)), ((0.12, 0.28, 0.05), (0, 1, 0))):
            b.disc(c, 0.11, 0.025, "#f5f6fa", normal=n, rough=0.4)
        # Vena cava (blue, into the right atrium)
        b.rod((-0.52, 0.65, 0.0), (-0.55, 1.35, 0.0), 0.11, self.DARK_BLUE)
        b.rod((-0.5, 0.25, -0.18), (-0.55, -1.0, -0.3), 0.11, self.DARK_BLUE)
        # Pulmonary artery (blue, from the right ventricle up and out to both lungs)
        self._tube(b, [(-0.15, 0.2, 0.28), (-0.08, 0.75, 0.3), (0.0, 0.98, 0.25)], 0.1, self.BLUE)
        self._tube(b, [(0.0, 0.98, 0.25), (-0.45, 1.05, 0.15), (-0.85, 1.0, 0.1)], 0.075, self.BLUE)
        self._tube(b, [(0.0, 0.98, 0.25), (0.45, 1.05, 0.15), (0.85, 1.0, 0.1)], 0.075, self.BLUE)
        # Aorta (red): up from the left ventricle, the arch, then down behind the heart, with three branches.
        arch = [(0.1 + 0.32 * (1 - math.cos(a)), 1.05 + 0.3 * math.sin(a), -0.22 * (1 - math.cos(a)))
                for a in np.linspace(0, math.pi, 9)]
        self._tube(b, [(0.12, 0.15, 0.05), (0.1, 0.7, 0.03), *arch, (0.74, 0.6, -0.44), (0.74, -1.1, -0.44)],
                   0.12, "#e55039")
        for k, a in enumerate((0.7, 1.4, 2.1)):
            base = np.array(arch[1 + 2 * k])
            b.rod(base, base + (0.02 * (k - 1), 0.32, 0.0), 0.045, "#e55039")
        # Pulmonary veins (red, from the lungs into the left atrium)
        for end in ((0.98, 0.65, -0.12), (0.98, 0.42, -0.15), (0.3, 0.78, -0.48), (0.55, 0.3, -0.48)):
            b.rod((0.45, 0.5, -0.1), end, 0.05, "#eb4d4b")
        # Flow arrows: blood in through the vena cava, out through the aorta.
        b.cone((-0.55, 1.5, 0.0), (-0.55, 1.36, 0.0), 0.09, self.DARK_BLUE)
        b.cone((0.74, -1.12, -0.44), (0.74, -1.3, -0.44), 0.09, self.DARK_RED)


TEMPLATES = {t.id: t for t in (Molecule(), Atom(), Circuit(), Bicycle(), Neuron(), Heart())}
# Anatomy and other complex objects need a real AI text-to-3D provider (method C); these words help say so clearly.
COMPLEX_HINTS = ("brain", "digestive", "kidney", "lung", "eye", "ear", "skeleton", "flower", "insect",
                 "volcano", "engine")


def find_template(text: str) -> Optional[tuple[str, dict]]:
    """The first template whose rules match the text, with its parameters."""
    for t in TEMPLATES.values():
        params = t.match(text)
        if params is not None:
            return t.id, params
    return None
