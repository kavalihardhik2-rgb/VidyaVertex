"""Question bank (static, curriculum-aligned) + procedural numeric generators.

Question dict fields
  id, subject, topic, type (mcq|fill|num|match|diagram), diff (1 easy, 2 medium, 3 hard),
  q, options, answer, explain, unit/tol (num), pairs (match), diagram (diagram)
"""
import math
import random

_SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _p(n):
    """A number in an expression: negatives in brackets, so 5 − (−3) never prints as 5 − -3."""
    return f"({n})".replace("-", "−") if n < 0 else str(n)


def _signed(n, var=""):
    """'+ 4x' or '− 4x' for building expressions; empty for a zero term."""
    if n == 0:
        return ""
    return f" {'+' if n > 0 else '−'} {abs(n) if (abs(n) != 1 or not var) else ''}{var}"


def _neg(n):
    return str(n).replace("-", "−")

from app.stem.content import TOPIC


def M(id, t, d, q, options, answer, explain):
    return dict(id=id, topic=t, subject=TOPIC[t]["subject"], type="mcq", diff=d, q=q, options=options, answer=answer, explain=explain)


def F(id, t, d, q, answers, explain):
    return dict(id=id, topic=t, subject=TOPIC[t]["subject"], type="fill", diff=d, q=q, answer=answers, explain=explain)


def N(id, t, d, q, value, unit, explain, tol=0.02):
    return dict(id=id, topic=t, subject=TOPIC[t]["subject"], type="num", diff=d, q=q, answer=value, unit=unit, tol=tol, explain=explain)


def P(id, t, d, q, pairs, explain):
    return dict(id=id, topic=t, subject=TOPIC[t]["subject"], type="match", diff=d, q=q, pairs=pairs, explain=explain)


def D(id, t, d, q, diagram, answer, options, explain):
    return dict(id=id, topic=t, subject=TOPIC[t]["subject"], type="diagram", diff=d, q=q, diagram=diagram, answer=answer, options=options, explain=explain)


BANK = [
    # ---------- physics ----------
    M("p1", "p_motion", 1, "A ball keeps rolling on a smooth floor. Which law explains this?", ["Newton's first law", "Newton's third law", "Ohm's law", "Law of reflection"], "Newton's first law", "An object keeps moving unless an unbalanced force acts — that's inertia, Newton's first law."),
    M("p2", "p_motion", 2, "A rocket moves up because hot gases are pushed down. This is an example of:", ["Newton's third law", "Newton's first law", "Archimedes' principle", "Hooke's law"], "Newton's third law", "Action (gases pushed down) and reaction (rocket pushed up) are equal and opposite."),
    F("p3", "p_motion", 2, "The SI unit of force is the ______.", ["newton", "n", "newtons"], "1 newton = 1 kg·m/s²."),
    M("p4", "p_motion", 3, "The area under a velocity–time graph gives:", ["Displacement", "Acceleration", "Force", "Momentum"], "Displacement", "∫v dt = displacement; the slope of v–t gives acceleration."),
    M("p5", "p_gravity", 1, "On the Moon your weight would be about:", ["1/6 of Earth weight", "6 times Earth weight", "The same", "Zero"], "1/6 of Earth weight", "The Moon's g ≈ 1.62 m/s², about 1/6 of Earth's 9.8 m/s². Your mass stays the same."),
    M("p6", "p_gravity", 2, "If the distance between two masses doubles, the gravitational force becomes:", ["One-quarter", "Half", "Double", "Four times"], "One-quarter", "F ∝ 1/r², so (1/2)² = 1/4."),
    F("p7", "p_gravity", 2, "The acceleration due to gravity on Earth is approximately ____ m/s².", ["9.8", "9.81", "10"], "g ≈ 9.8 m/s² (often rounded to 10 in quick estimates)."),
    M("p8", "p_friction", 1, "Which surface gives the MOST friction for a sliding box?", ["Sandpaper", "Ice", "Polished glass", "Oiled metal"], "Sandpaper", "Rough surfaces interlock more, increasing friction."),
    M("p9", "p_friction", 2, "Ball bearings are used in machines to:", ["Reduce friction", "Increase friction", "Increase mass", "Store charge"], "Reduce friction", "They convert sliding friction into much smaller rolling friction."),
    M("p10", "p_energy", 1, "A stretched rubber band stores:", ["Potential energy", "Sound energy", "Light energy", "Nuclear energy"], "Potential energy", "Elastic potential energy is stored by deformation."),
    M("p11", "p_energy", 2, "If the speed of a car doubles, its kinetic energy becomes:", ["4 times", "2 times", "Half", "Unchanged"], "4 times", "KE = ½mv² so KE ∝ v²; 2² = 4."),
    F("p12", "p_energy", 2, "1 kilowatt-hour equals ______ joules (write as 3.6e6).", ["3.6e6", "3600000", "3.6×10^6", "3.6x10^6"], "1 kWh = 1000 W × 3600 s = 3.6 × 10⁶ J."),
    M("p13", "p_waves", 1, "Sound CANNOT travel through:", ["Vacuum", "Water", "Steel", "Air"], "Vacuum", "Sound needs a medium of particles to vibrate."),
    M("p14", "p_waves", 2, "Sound waves in air are:", ["Longitudinal", "Transverse", "Electromagnetic", "Stationary only"], "Longitudinal", "Air particles vibrate parallel to the wave direction, forming compressions and rarefactions."),
    M("p15", "p_light", 1, "A straw looks bent in water because of:", ["Refraction", "Reflection", "Dispersion", "Diffraction"], "Refraction", "Light changes speed and bends when moving from water to air."),
    M("p16", "p_light", 2, "Angle of incidence is 35°. The angle of reflection is:", ["35°", "55°", "70°", "90°"], "35°", "Law of reflection: i = r."),
    M("p17", "p_light", 3, "Total internal reflection requires light to travel from:", ["Denser to rarer medium with i > critical angle", "Rarer to denser medium", "Any medium at 0°", "Vacuum to glass"], "Denser to rarer medium with i > critical angle", "TIR only occurs going to a lower refractive index and beyond the critical angle."),
    M("p18", "p_electric", 1, "Which material is a good conductor of electricity?", ["Copper", "Rubber", "Plastic", "Wood"], "Copper", "Metals like copper have free electrons that carry current."),
    M("p19", "p_electric", 2, "Two 6 Ω resistors in parallel have an equivalent resistance of:", ["3 Ω", "12 Ω", "6 Ω", "36 Ω"], "3 Ω", "1/R = 1/6 + 1/6 = 1/3, so R = 3 Ω."),
    M("p20", "p_magnet", 1, "Two north poles placed near each other will:", ["Repel", "Attract", "Do nothing", "Become south poles"], "Repel", "Like poles repel; unlike poles attract."),
    M("p21", "p_magnet", 2, "The rule used to find the direction of force on a current-carrying conductor in a magnetic field is:", ["Fleming's left-hand rule", "Fleming's right-hand rule", "Right-hand thumb rule", "Snell's rule"], "Fleming's left-hand rule", "Left-hand rule → motors (force); right-hand rule → generators (induced current)."),
    M("p22", "p_heat", 1, "Heat from the Sun reaches Earth by:", ["Radiation", "Conduction", "Convection", "Evaporation"], "Radiation", "Space is a vacuum, so only radiation can transfer the heat."),
    M("p23", "p_heat", 2, "While water is boiling, its temperature:", ["Stays constant", "Keeps rising", "Falls", "Doubles"], "Stays constant", "The supplied heat is used as latent heat to change state."),
    M("p24", "p_modern", 3, "In the photoelectric effect, increasing light INTENSITY (above threshold) increases:", ["Number of emitted electrons", "Maximum KE of electrons", "Threshold frequency", "Work function"], "Number of emitted electrons", "Intensity raises photon count; KE_max depends only on frequency: K = hf − φ."),
    M("p25", "p_modern", 3, "The de Broglie wavelength of a particle is:", ["h/p", "p/h", "hc/E²", "mc²"], "h/p", "λ = h/p links wave and particle nature."),
    # ---------- chemistry ----------
    M("c1", "c_atom", 1, "The centre of an atom is called the:", ["Nucleus", "Electron", "Shell", "Molecule"], "Nucleus", "Protons and neutrons are packed in the nucleus."),
    M("c2", "c_atom", 2, "Sodium (Z = 11) has electronic configuration:", ["2, 8, 1", "2, 9", "2, 8, 2", "8, 2, 1"], "2, 8, 1", "K holds 2, L holds 8, leaving 1 in M."),
    F("c3", "c_atom", 2, "The maximum number of electrons in the M shell (n = 3) is ____.", ["18"], "2n² = 2 × 3² = 18."),
    M("c4", "c_periodic", 1, "Elements in the same group have the same number of:", ["Valence electrons", "Neutrons", "Shells", "Isotopes"], "Valence electrons", "That's why group members react similarly."),
    M("c5", "c_periodic", 2, "Across a period from left to right, atomic radius generally:", ["Decreases", "Increases", "Stays same", "Doubles"], "Decreases", "Nuclear charge rises while electrons enter the same shell, pulling them closer."),
    F("c6", "c_periodic", 1, "The chemical symbol for gold is ____.", ["au"], "From the Latin 'aurum'."),
    M("c7", "c_bond", 1, "Table salt (NaCl) is held together by:", ["Ionic bonds", "Covalent bonds", "Hydrogen bonds", "Metallic bonds"], "Ionic bonds", "Na gives an electron to Cl, forming Na⁺ and Cl⁻ ions."),
    M("c8", "c_bond", 3, "The shape of an ammonia (NH₃) molecule is:", ["Trigonal pyramidal", "Tetrahedral", "Linear", "Trigonal planar"], "Trigonal pyramidal", "Three bond pairs and one lone pair around N (sp³) give a pyramidal shape."),
    M("c9", "c_reactions", 1, "Which is a chemical change?", ["Rusting of iron", "Melting ice", "Cutting paper", "Dissolving sugar"], "Rusting of iron", "Rust (iron oxide) is a new substance."),
    M("c10", "c_reactions", 2, "Zn + CuSO₄ → ZnSO₄ + Cu is a:", ["Displacement reaction", "Combination reaction", "Decomposition reaction", "Neutralisation"], "Displacement reaction", "More reactive zinc displaces copper from its salt."),
    M("c11", "c_acids", 1, "Lemon juice turns blue litmus:", ["Red", "Blue", "Green", "Colourless"], "Red", "Acids turn blue litmus red."),
    M("c12", "c_acids", 2, "A solution with pH 12 is:", ["Strongly basic", "Neutral", "Weakly acidic", "Strongly acidic"], "Strongly basic", "pH above 7 is basic; 12 is strongly basic."),
    F("c13", "c_acids", 2, "Acid + base → salt + ______.", ["water", "h2o"], "This is neutralisation."),
    M("c14", "c_organic", 2, "The general formula of alkanes is:", ["CₙH₂ₙ₊₂", "CₙH₂ₙ", "CₙH₂ₙ₋₂", "CₙHₙ"], "CₙH₂ₙ₊₂", "Alkanes are saturated (only single bonds)."),
    M("c15", "c_organic", 2, "The functional group –COOH is found in:", ["Carboxylic acids", "Alcohols", "Aldehydes", "Ketones"], "Carboxylic acids", "e.g., ethanoic acid CH₃COOH (vinegar)."),
    M("c16", "c_states", 1, "Particles move most freely in a:", ["Gas", "Solid", "Liquid", "Crystal"], "Gas", "Gas particles have weak attractions and lots of space."),
    M("c17", "c_states", 2, "Evaporation causes:", ["Cooling", "Heating", "No temperature change", "Freezing"], "Cooling", "Fast particles escape, lowering the average energy of the rest."),
    # ---------- biology ----------
    M("b1", "b_cell", 1, "The 'powerhouse of the cell' is the:", ["Mitochondrion", "Nucleus", "Ribosome", "Vacuole"], "Mitochondrion", "Mitochondria release energy as ATP through aerobic respiration."),
    M("b2", "b_cell", 2, "Which is found in plant cells but NOT animal cells?", ["Cell wall", "Cell membrane", "Mitochondria", "Nucleus"], "Cell wall", "Plant cells also have chloroplasts and a large central vacuole."),
    D("b3", "b_cell", 2, "In the cell diagram, which numbered part is the NUCLEUS?", "cell", "Nucleus", None, "The nucleus is the large central organelle holding DNA."),
    M("b4", "b_heart", 1, "How many chambers does the human heart have?", ["4", "2", "3", "6"], "4", "Two atria (upper) and two ventricles (lower)."),
    M("b5", "b_heart", 2, "Which blood vessels carry blood AWAY from the heart?", ["Arteries", "Veins", "Capillaries", "Lymph vessels"], "Arteries", "Arteries have thick elastic walls to cope with high pressure."),
    D("b6", "b_heart", 2, "In the heart diagram, which numbered part is the LEFT VENTRICLE?", "heart", "Left ventricle", None, "The left ventricle pumps oxygenated blood to the whole body, so it has the thickest wall."),
    M("b7", "b_brain", 2, "Which part of the brain maintains balance and posture?", ["Cerebellum", "Cerebrum", "Medulla", "Hypothalamus"], "Cerebellum", "The cerebellum coordinates voluntary movements and balance."),
    M("b8", "b_brain", 3, "The gap between two neurons is called a:", ["Synapse", "Axon", "Dendrite", "Myelin"], "Synapse", "Neurotransmitters carry the signal across the synaptic cleft."),
    M("b9", "b_resp", 1, "Gas exchange in the lungs happens in the:", ["Alveoli", "Trachea", "Larynx", "Diaphragm"], "Alveoli", "Millions of tiny air sacs with thin walls and many capillaries."),
    M("b10", "b_resp", 2, "Muscle cramps after heavy exercise are due to build-up of:", ["Lactic acid", "Ethanol", "Oxygen", "Glucose"], "Lactic acid", "Anaerobic respiration in muscles produces lactic acid."),
    M("b11", "b_digest", 1, "Most absorption of digested food happens in the:", ["Small intestine", "Stomach", "Large intestine", "Oesophagus"], "Small intestine", "Villi give a huge surface area for absorption."),
    M("b12", "b_digest", 2, "Bile is produced by the:", ["Liver", "Pancreas", "Stomach", "Gall bladder"], "Liver", "Bile is made in the liver and stored in the gall bladder."),
    P("b13", "b_digest", 2, "Match each organ to its job.", [("Stomach", "Digests proteins with acid"), ("Small intestine", "Absorbs nutrients"), ("Large intestine", "Absorbs water"), ("Liver", "Makes bile")], "Each part of the alimentary canal has a special role."),
    M("b14", "b_skeletal", 1, "How many bones does an adult human have?", ["206", "106", "300", "186"], "206", "Babies have ~300 bones; many fuse as we grow."),
    M("b15", "b_skeletal", 2, "The knee is an example of a:", ["Hinge joint", "Ball-and-socket joint", "Pivot joint", "Fixed joint"], "Hinge joint", "It moves mainly in one plane, like a door hinge."),
    M("b16", "b_photo", 1, "Which gas do plants release during photosynthesis?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Hydrogen"], "Oxygen", "Oxygen comes from splitting water molecules."),
    F("b17", "b_photo", 2, "The green pigment that captures light is ______.", ["chlorophyll"], "Chlorophyll is in the chloroplasts."),
    M("b18", "b_plant", 1, "Water is transported up a plant through:", ["Xylem", "Phloem", "Stomata", "Petals"], "Xylem", "Phloem transports food."),
    M("b19", "b_plant", 2, "The male part of a flower is the:", ["Stamen", "Pistil", "Sepal", "Ovary"], "Stamen", "Stamens have an anther (makes pollen) and filament."),
    M("b20", "b_genetics", 2, "In DNA, adenine pairs with:", ["Thymine", "Guanine", "Cytosine", "Uracil"], "Thymine", "A–T and G–C (uracil replaces thymine only in RNA)."),
    M("b21", "b_genetics", 2, "Tt × Tt gives a phenotypic ratio of:", ["3 : 1", "1 : 2 : 1", "9 : 3 : 3 : 1", "1 : 1"], "3 : 1", "TT, Tt, Tt show tall; tt shows short."),
    M("b22", "b_evolution", 2, "Wings of a bat and arms of a human are:", ["Homologous organs", "Analogous organs", "Vestigial organs", "Unrelated"], "Homologous organs", "Same basic structure and origin, different functions."),
    M("b23", "b_eco", 1, "In a food chain, plants are:", ["Producers", "Consumers", "Decomposers", "Predators"], "Producers", "They make food from sunlight."),
    M("b24", "b_eco", 2, "Roughly what percent of energy passes to the next trophic level?", ["10%", "50%", "90%", "1%"], "10%", "Lindeman's 10% law — most energy is lost as heat."),
    M("b25", "b_micro", 1, "Curd is formed from milk by:", ["Lactobacillus bacteria", "Yeast", "Viruses", "Algae"], "Lactobacillus bacteria", "They convert lactose into lactic acid."),
    M("b26", "b_micro", 2, "Antibiotics are effective against:", ["Bacteria", "Viruses", "All microbes", "Allergies"], "Bacteria", "Viral infections like the common cold aren't cured by antibiotics."),
    # ---------- math ----------
    M("m1", "m_algebra", 1, "If x + 7 = 12, then x =", ["5", "19", "7", "12"], "5", "Subtract 7 from both sides."),
    M("m2", "m_algebra", 2, "The discriminant of x² − 4x + 4 = 0 is:", ["0", "8", "−8", "16"], "0", "D = (−4)² − 4(1)(4) = 0, so equal roots."),
    M("m3", "m_linear", 2, "Lines 2x + 3y = 5 and 4x + 6y = 9 are:", ["Parallel (no solution)", "Intersecting", "Coincident", "Perpendicular"], "Parallel (no solution)", "a₁/a₂ = b₁/b₂ = 1/2 but c₁/c₂ = 5/9."),
    M("m4", "m_geometry", 1, "The angles of a triangle add up to:", ["180°", "360°", "90°", "270°"], "180°", "Angle sum property."),
    M("m5", "m_geometry", 2, "The sum of interior angles of a hexagon is:", ["720°", "540°", "360°", "900°"], "720°", "(6 − 2) × 180° = 720°."),
    M("m6", "m_trig", 2, "sin 30° =", ["1/2", "√3/2", "1", "1/√2"], "1/2", "Standard value."),
    M("m7", "m_trig", 2, "sin²θ + cos²θ =", ["1", "0", "tan²θ", "2"], "1", "Fundamental Pythagorean identity."),
    M("m8", "m_mensuration", 2, "The volume of a cone is what fraction of a cylinder with the same base and height?", ["1/3", "1/2", "2/3", "Equal"], "1/3", "V_cone = ⅓πr²h."),
    M("m9", "m_stats", 1, "The mode of 2, 3, 3, 5, 7, 3, 2 is:", ["3", "2", "5", "7"], "3", "3 appears most often (three times)."),
    M("m10", "m_prob", 1, "Probability of getting an even number on a fair die:", ["1/2", "1/3", "1/6", "2/3"], "1/2", "Even outcomes {2,4,6}: 3/6 = 1/2."),
    M("m11", "m_coord", 2, "The slope of the line through (1, 2) and (3, 8) is:", ["3", "2", "6", "1/3"], "3", "(8 − 2)/(3 − 1) = 3."),
    M("m12", "m_calculus", 3, "d/dx (x³) =", ["3x²", "x²", "3x³", "x⁴/4"], "3x²", "Power rule."),
    M("m13", "m_number", 1, "Which is a prime number?", ["29", "21", "27", "33"], "29", "29 has exactly two factors."),
    M("m14", "m_number", 2, "√2 is:", ["Irrational", "Rational", "An integer", "A whole number"], "Irrational", "Its decimal never ends or repeats."),
    P("m15", "m_mensuration", 2, "Match each solid to its volume formula.", [("Cube", "a³"), ("Cylinder", "πr²h"), ("Cone", "⅓πr²h"), ("Sphere", "4/3 πr³")], "Memorise these core formulas."),
]


# ---------------- procedural generators (numbers change each time) ----------------
def g_force(r):
    m, a = r.randint(2, 40), r.randint(1, 12)
    return N(f"gF{m}_{a}", "p_motion", 1, f"A {m} kg trolley accelerates at {a} m/s². What net force acts on it (N)?", m * a, "N", f"F = ma = {m} × {a} = {m*a} N.")


def g_kin(r):
    u, a, t = r.randint(0, 10), r.randint(1, 5), r.randint(2, 10)
    v = u + a * t
    return N(f"gK{u}_{a}_{t}", "p_motion", 2, f"A car starts at {u} m/s and accelerates at {a} m/s² for {t} s. Final speed (m/s)?", v, "m/s", f"v = u + at = {u} + {a}×{t} = {v} m/s.")


def g_ohm(r):
    i, R = r.choice([0.5, 1, 1.5, 2, 3]), r.choice([2, 4, 5, 6, 10, 12])
    return N(f"gO{i}_{R}", "p_electric", 1, f"A current of {i} A flows through a {R} Ω resistor. Voltage across it (V)?", i * R, "V", f"V = IR = {i} × {R} = {i*R:g} V.")


def g_series(r):
    a, b, c = r.sample([2, 3, 4, 5, 6, 8, 10], 3)
    return N(f"gS{a}{b}{c}", "p_electric", 2, f"Resistors of {a} Ω, {b} Ω and {c} Ω are in series with a 12 V battery. Current (A)?", round(12 / (a + b + c), 3), "A", f"R = {a+b+c} Ω, I = V/R = 12/{a+b+c} = {12/(a+b+c):.3f} A.")


def g_ke(r):
    m, v = r.randint(1, 20), r.randint(2, 15)
    return N(f"gE{m}_{v}", "p_energy", 1, f"Kinetic energy of a {m} kg object moving at {v} m/s (J)?", 0.5 * m * v * v, "J", f"KE = ½mv² = 0.5 × {m} × {v}² = {0.5*m*v*v:g} J.")


def g_pe(r):
    m, h = r.randint(1, 50), r.randint(2, 30)
    return N(f"gP{m}_{h}", "p_energy", 1, f"Potential energy gained by a {m} kg box lifted {h} m (g = 9.8 m/s²) in J?", round(m * 9.8 * h, 2), "J", f"PE = mgh = {m} × 9.8 × {h} = {m*9.8*h:g} J.")


def g_power(r):
    w, t = r.choice([600, 1200, 3000, 4500, 9000]), r.choice([10, 20, 30, 60])
    return N(f"gW{w}_{t}", "p_energy", 2, f"A motor does {w} J of work in {t} s. Power (W)?", w / t, "W", f"P = W/t = {w}/{t} = {w/t:g} W.")


def g_wave(r):
    f, lam = r.choice([170, 256, 340, 440, 512]), r.choice([0.5, 1, 1.5, 2])
    return N(f"gV{f}_{lam}", "p_waves", 2, f"A wave has frequency {f} Hz and wavelength {lam} m. Speed (m/s)?", f * lam, "m/s", f"v = fλ = {f} × {lam} = {f*lam:g} m/s.")


def g_weight(r):
    m = r.randint(20, 80)
    pl, g = r.choice([("the Moon", 1.62), ("Mars", 3.71), ("Jupiter", 24.79)])
    return N(f"gG{m}{pl}", "p_gravity", 2, f"A {m} kg astronaut stands on {pl} (g = {g} m/s²). Weight in N?", round(m * g, 2), "N", f"W = mg = {m} × {g} = {m*g:.2f} N. Mass stays {m} kg.")


def g_snell(r):
    i = r.choice([20, 30, 40, 45, 50])
    n2 = r.choice([1.33, 1.5])
    rr = math.degrees(math.asin(math.sin(math.radians(i)) / n2))
    return N(f"gR{i}_{n2}", "p_light", 3, f"Light enters a medium of n = {n2} from air at {i}°. Angle of refraction (degrees)?", round(rr, 1), "°", f"sin r = sin {i}° / {n2} → r = {rr:.1f}°.", tol=0.03)


def g_heat(r):
    m, dt = r.choice([0.5, 1, 2]), r.choice([10, 20, 25, 40])
    return N(f"gH{m}_{dt}", "p_heat", 2, f"Heat needed to warm {m} kg of water by {dt} °C (c = 4200 J/kg°C) in J?", m * 4200 * dt, "J", f"Q = mcΔT = {m} × 4200 × {dt} = {m*4200*dt:g} J.")


def g_linear(r):
    a, x, b = r.randint(2, 9), r.randint(-9, 12), r.randint(-15, 15)
    c = a * x + b
    return N(f"gL{a}_{x}_{b}", "m_linear", 1, f"Solve for x: {a}x{_signed(b) or ' + 0'} = {_neg(c)}", x, "",
             f"{a}x = {_neg(c)}{_signed(-b) or ' − 0'} = {_neg(c - b)} → x = {_neg(x)}.", tol=0)


def g_quad(r):
    p, s = r.randint(-6, 6), r.randint(-6, 6)
    b, c = -(p + s), p * s
    def factor(root):
        return "x" if root == 0 else f"(x{_signed(-root)})"
    roots = f"{_neg(p)} and {_neg(s)}" if p != s else f"{_neg(p)} (twice)"
    return N(f"gQ{p}_{s}", "m_algebra", 2, f"Find the LARGER root of x²{_signed(b, 'x')}{_signed(c)} = 0", max(p, s), "",
             f"Factorise: {factor(p)}{factor(s)} = 0 → roots {roots}.", tol=0)


def g_pyth(r):
    a, b, c = r.choice([(3, 4, 5), (5, 12, 13), (6, 8, 10), (8, 15, 17), (7, 24, 25), (9, 12, 15)])
    return N(f"gT{a}{b}", "m_geometry", 1, f"A right triangle has legs {a} cm and {b} cm. Hypotenuse (cm)?", c, "cm", f"c = √({a}² + {b}²) = √{a*a+b*b} = {c}.", tol=0)


def g_cyl(r):
    rr, h = r.randint(1, 7), r.randint(2, 12)
    v = math.pi * rr * rr * h
    return N(f"gC{rr}_{h}", "m_mensuration", 2, f"Volume of a cylinder with r = {rr} cm, h = {h} cm (cm³, use π = 3.1416)?", round(v, 1), "cm³", f"V = πr²h = π × {rr}² × {h} = {v:.1f} cm³.")


def g_sphere(r):
    rr = r.randint(1, 9)
    v = 4 / 3 * math.pi * rr ** 3
    return N(f"gSp{rr}", "m_mensuration", 2, f"Volume of a sphere of radius {rr} m (m³)?", round(v, 1), "m³", f"V = 4/3 π r³ = {v:.1f} m³.")


def g_mean(r):
    xs = [r.randint(1, 30) for _ in range(5)]
    return N(f"gM{'_'.join(map(str, xs))}", "m_stats", 1, f"Find the mean of {', '.join(map(str, xs))}.", round(sum(xs) / 5, 2), "", f"Sum = {sum(xs)}, mean = {sum(xs)}/5 = {sum(xs)/5:g}.")


def g_prob(r):
    red, blue = r.randint(1, 9), r.randint(1, 9)
    return N(f"gPr{red}_{blue}", "m_prob", 2, f"A bag has {red} red and {blue} blue balls. P(red) as a decimal?", round(red / (red + blue), 3), "", f"P = {red}/{red+blue} = {red/(red+blue):.3f}.")


def g_slope(r):
    x1, y1, x2 = r.randint(-5, 5), r.randint(-5, 5), r.randint(6, 10)
    m = r.randint(-4, 4)
    y2 = y1 + m * (x2 - x1)
    return N(f"gSl{x1}{y1}{x2}{y2}", "m_coord", 2, f"Slope of the line through ({_neg(x1)}, {_neg(y1)}) and ({x2}, {_neg(y2)})?", m, "", f"m = ({_neg(y2)} − {_p(y1)})/({x2} − {_p(x1)}) = {_neg(m)}.", tol=0)


def g_deriv(r):
    a, n = r.randint(2, 6), r.randint(2, 5)
    x = r.randint(1, 3)
    val = a * n * x ** (n - 1)
    return N(f"gD{a}{n}{x}", "m_calculus", 3, f"If f(x) = {a}x^{n}, find f′({x}).", val, "", f"f′(x) = {a*n}x{'' if n - 1 == 1 else '^' + str(n - 1)}; f′({x}) = {val}.", tol=0)


def g_hcf(r):
    a, b = r.choice([(12, 18), (24, 36), (15, 25), (48, 60), (21, 28), (32, 40)])
    return N(f"gHc{a}{b}", "m_number", 1, f"Find the HCF of {a} and {b}.", math.gcd(a, b), "", f"Prime factorisation gives HCF = {math.gcd(a,b)}.", tol=0)


def g_ph(r):
    e = r.randint(1, 13)
    return N(f"gpH{e}", "c_acids", 3, f"[H⁺] = 1 × 10{('-' + str(e)).translate(_SUP)} mol/L. What is the pH?", e, "", f"pH = −log(10{('-' + str(e)).translate(_SUP)}) = {e}.", tol=0)


def g_molar(r):
    n, v = r.choice([0.5, 1, 2]), r.choice([0.25, 0.5, 1, 2])
    return N(f"gMo{n}_{v}", "c_states", 3, f"{n} mol of NaCl is dissolved to make {v} L of solution. Molarity (mol/L)?", n / v, "M", f"M = n/V = {n}/{v} = {n/v:g} M.")


def g_shell(r):
    from app.stem.elements import ELEMENTS
    e = r.choice([el for el in ELEMENTS if el["z"] <= 20])
    return N(f"gEl{e['z']}", "c_atom", 1, f"How many protons are in an atom of {e['name']} ({e['sym']})?", e["z"], "", f"Atomic number of {e['name']} = {e['z']} = number of protons.", tol=0)


def g_bacteria(r):
    n0, gens = r.choice([10, 50, 100]), r.randint(3, 8)
    return N(f"gBa{n0}{gens}", "b_micro", 2, f"{n0} bacteria double every 20 min. How many after {gens*20} min?", n0 * 2 ** gens, "", f"{gens} generations: {n0} × 2^{gens} = {n0*2**gens}.", tol=0)


def g_hw(r):
    q = r.choice([0.1, 0.2, 0.3, 0.4])
    return N(f"gHW{q}", "b_evolution", 3, f"In a Hardy–Weinberg population q = {q}. Frequency of heterozygotes (2pq)?", round(2 * q * (1 - q), 3), "", f"p = {1-q:g}; 2pq = 2 × {1-q:g} × {q} = {2*q*(1-q):.3f}.")


def g_energy10(r):
    e = r.choice([1000, 10000, 50000])
    return N(f"gEn{e}", "b_eco", 2, f"Producers capture {e} J. Using the 10% rule, how much reaches secondary consumers (J)?", e / 100, "J", f"{e} → {e/10:g} (primary) → {e/100:g} J (secondary).")


GENERATORS = [g_force, g_kin, g_ohm, g_series, g_ke, g_pe, g_power, g_wave, g_weight, g_snell, g_heat,
              g_linear, g_quad, g_pyth, g_cyl, g_sphere, g_mean, g_prob, g_slope, g_deriv, g_hcf,
              g_ph, g_molar, g_shell, g_bacteria, g_hw, g_energy10]
GEN_TOPIC = {}
for _g in GENERATORS:
    GEN_TOPIC.setdefault(_g(random.Random(1))["topic"], []).append(_g)


def custom_questions():
    """Teacher-authored quizzes are not stored in Vidya Vertex yet; only the built-in bank is used."""
    return []


def pick(topics=None, subject=None, n=5, diff=None, seed=None, types=None, include_custom=False):
    """Pick a varied set of questions. diff: target difficulty 1-3 (None = mixed)."""
    r = random.Random(seed)
    pool = BANK + (custom_questions() if include_custom else [])
    if subject:
        pool = [x for x in pool if x["subject"] == subject]
    if topics:
        pool = [x for x in pool if x["topic"] in topics]
    gens = [g for t, gs in GEN_TOPIC.items() for g in gs
            if (not topics or t in topics) and (not subject or TOPIC[t]["subject"] == subject)]
    for g in gens:
        for _ in range(2):
            pool.append(g(r))
    if types:
        pool = [x for x in pool if x["type"] in types]
    if diff:
        near = [x for x in pool if abs(x["diff"] - diff) <= 0]
        if len(near) >= n:
            pool = near + [x for x in pool if abs(x["diff"] - diff) == 1][: n // 2]
    r.shuffle(pool)
    seen, out = set(), []
    for x in pool:
        if x["id"] in seen:
            continue
        seen.add(x["id"])
        out.append(x)
        if len(out) >= n:
            break
    return out


def check(qn, response):
    """Return True if `response` is correct for question `qn`."""
    t = qn["type"]
    if response is None or response == "":
        return False
    if t in ("mcq", "diagram"):
        return str(response) == str(qn["answer"])
    if t == "fill":
        norm = str(response).strip().lower().replace(" ", "")
        return norm in [a.lower().replace(" ", "") for a in qn["answer"]]
    if t == "num":
        try:
            v = float(str(response).replace(",", "").replace("−", "-").strip())  # accept the typographic minus too
        except ValueError:
            return False
        a = float(qn["answer"])
        tol = qn.get("tol", 0.02)
        if tol == 0:
            return abs(v - a) < 1e-6
        return abs(v - a) <= max(abs(a) * tol, 0.011)
    if t == "match":
        return all(response.get(l) == rgt for l, rgt in qn["pairs"])
    return False


def answer_text(qn):
    t = qn["type"]
    if t == "fill":
        return qn["answer"][0]
    if t == "num":
        return f"{qn['answer']:g} {qn.get('unit','')}".strip()
    if t == "match":
        return "; ".join(f"{a} → {b}" for a, b in qn["pairs"])
    return str(qn["answer"])
