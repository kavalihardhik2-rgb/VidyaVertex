"""All 118 elements with positions, standard atomic weights (rounded), category,
computed electron configurations (Aufbau with known exceptions), uses and facts."""

_RAW = """1 H Hydrogen 1.008 1 1 nonmetal
2 He Helium 4.0026 18 1 noble
3 Li Lithium 6.94 1 2 alkali
4 Be Beryllium 9.0122 2 2 alkaline
5 B Boron 10.81 13 2 metalloid
6 C Carbon 12.011 14 2 nonmetal
7 N Nitrogen 14.007 15 2 nonmetal
8 O Oxygen 15.999 16 2 nonmetal
9 F Fluorine 18.998 17 2 halogen
10 Ne Neon 20.180 18 2 noble
11 Na Sodium 22.990 1 3 alkali
12 Mg Magnesium 24.305 2 3 alkaline
13 Al Aluminium 26.982 13 3 post-transition
14 Si Silicon 28.085 14 3 metalloid
15 P Phosphorus 30.974 15 3 nonmetal
16 S Sulfur 32.06 16 3 nonmetal
17 Cl Chlorine 35.45 17 3 halogen
18 Ar Argon 39.948 18 3 noble
19 K Potassium 39.098 1 4 alkali
20 Ca Calcium 40.078 2 4 alkaline
21 Sc Scandium 44.956 3 4 transition
22 Ti Titanium 47.867 4 4 transition
23 V Vanadium 50.942 5 4 transition
24 Cr Chromium 51.996 6 4 transition
25 Mn Manganese 54.938 7 4 transition
26 Fe Iron 55.845 8 4 transition
27 Co Cobalt 58.933 9 4 transition
28 Ni Nickel 58.693 10 4 transition
29 Cu Copper 63.546 11 4 transition
30 Zn Zinc 65.38 12 4 transition
31 Ga Gallium 69.723 13 4 post-transition
32 Ge Germanium 72.630 14 4 metalloid
33 As Arsenic 74.922 15 4 metalloid
34 Se Selenium 78.971 16 4 nonmetal
35 Br Bromine 79.904 17 4 halogen
36 Kr Krypton 83.798 18 4 noble
37 Rb Rubidium 85.468 1 5 alkali
38 Sr Strontium 87.62 2 5 alkaline
39 Y Yttrium 88.906 3 5 transition
40 Zr Zirconium 91.224 4 5 transition
41 Nb Niobium 92.906 5 5 transition
42 Mo Molybdenum 95.95 6 5 transition
43 Tc Technetium 98 7 5 transition
44 Ru Ruthenium 101.07 8 5 transition
45 Rh Rhodium 102.91 9 5 transition
46 Pd Palladium 106.42 10 5 transition
47 Ag Silver 107.87 11 5 transition
48 Cd Cadmium 112.41 12 5 transition
49 In Indium 114.82 13 5 post-transition
50 Sn Tin 118.71 14 5 post-transition
51 Sb Antimony 121.76 15 5 metalloid
52 Te Tellurium 127.60 16 5 metalloid
53 I Iodine 126.90 17 5 halogen
54 Xe Xenon 131.29 18 5 noble
55 Cs Caesium 132.91 1 6 alkali
56 Ba Barium 137.33 2 6 alkaline
57 La Lanthanum 138.91 3 6 lanthanide
58 Ce Cerium 140.12 0 6 lanthanide
59 Pr Praseodymium 140.91 0 6 lanthanide
60 Nd Neodymium 144.24 0 6 lanthanide
61 Pm Promethium 145 0 6 lanthanide
62 Sm Samarium 150.36 0 6 lanthanide
63 Eu Europium 151.96 0 6 lanthanide
64 Gd Gadolinium 157.25 0 6 lanthanide
65 Tb Terbium 158.93 0 6 lanthanide
66 Dy Dysprosium 162.50 0 6 lanthanide
67 Ho Holmium 164.93 0 6 lanthanide
68 Er Erbium 167.26 0 6 lanthanide
69 Tm Thulium 168.93 0 6 lanthanide
70 Yb Ytterbium 173.05 0 6 lanthanide
71 Lu Lutetium 174.97 0 6 lanthanide
72 Hf Hafnium 178.49 4 6 transition
73 Ta Tantalum 180.95 5 6 transition
74 W Tungsten 183.84 6 6 transition
75 Re Rhenium 186.21 7 6 transition
76 Os Osmium 190.23 8 6 transition
77 Ir Iridium 192.22 9 6 transition
78 Pt Platinum 195.08 10 6 transition
79 Au Gold 196.97 11 6 transition
80 Hg Mercury 200.59 12 6 transition
81 Tl Thallium 204.38 13 6 post-transition
82 Pb Lead 207.2 14 6 post-transition
83 Bi Bismuth 208.98 15 6 post-transition
84 Po Polonium 209 16 6 post-transition
85 At Astatine 210 17 6 halogen
86 Rn Radon 222 18 6 noble
87 Fr Francium 223 1 7 alkali
88 Ra Radium 226 2 7 alkaline
89 Ac Actinium 227 3 7 actinide
90 Th Thorium 232.04 0 7 actinide
91 Pa Protactinium 231.04 0 7 actinide
92 U Uranium 238.03 0 7 actinide
93 Np Neptunium 237 0 7 actinide
94 Pu Plutonium 244 0 7 actinide
95 Am Americium 243 0 7 actinide
96 Cm Curium 247 0 7 actinide
97 Bk Berkelium 247 0 7 actinide
98 Cf Californium 251 0 7 actinide
99 Es Einsteinium 252 0 7 actinide
100 Fm Fermium 257 0 7 actinide
101 Md Mendelevium 258 0 7 actinide
102 No Nobelium 259 0 7 actinide
103 Lr Lawrencium 266 0 7 actinide
104 Rf Rutherfordium 267 4 7 transition
105 Db Dubnium 268 5 7 transition
106 Sg Seaborgium 269 6 7 transition
107 Bh Bohrium 270 7 7 transition
108 Hs Hassium 277 8 7 transition
109 Mt Meitnerium 278 9 7 unknown
110 Ds Darmstadtium 281 10 7 unknown
111 Rg Roentgenium 282 11 7 unknown
112 Cn Copernicium 285 12 7 unknown
113 Nh Nihonium 286 13 7 unknown
114 Fl Flerovium 289 14 7 unknown
115 Mc Moscovium 290 15 7 unknown
116 Lv Livermorium 293 16 7 unknown
117 Ts Tennessine 294 17 7 unknown
118 Og Oganesson 294 18 7 unknown"""

CATEGORY_INFO = {
    "alkali": ("Alkali metal", "#f97316", "Soft, very reactive metals; react vigorously with water to form alkalis."),
    "alkaline": ("Alkaline earth metal", "#facc15", "Reactive metals forming basic oxides; less reactive than alkali metals."),
    "transition": ("Transition metal", "#38bdf8", "Hard, dense metals; good conductors; often form coloured compounds and act as catalysts."),
    "post-transition": ("Post-transition metal", "#94a3b8", "Softer metals with lower melting points than transition metals."),
    "metalloid": ("Metalloid", "#2dd4bf", "Properties between metals and non-metals; many are semiconductors."),
    "nonmetal": ("Reactive non-metal", "#4ade80", "Poor conductors; form covalent compounds and acidic oxides."),
    "halogen": ("Halogen", "#a3e635", "Very reactive non-metals with 7 valence electrons; form salts with metals."),
    "noble": ("Noble gas", "#c084fc", "Full outer shell, so very unreactive (inert)."),
    "lanthanide": ("Lanthanide", "#f472b6", "Rare-earth metals used in magnets, phosphors and lasers."),
    "actinide": ("Actinide", "#fb7185", "Radioactive heavy metals; some are nuclear fuels."),
    "unknown": ("Superheavy (properties predicted)", "#64748b", "Synthetic, extremely short-lived; properties largely predicted, not measured."),
}

USES = {
    "H": ("Fuel cells, making ammonia, rocket fuel.", "The most abundant element in the universe — about 75% of normal matter by mass."),
    "He": ("Balloons, MRI magnet cooling, deep-sea breathing mixes.", "Discovered in the Sun's spectrum (1868) before it was found on Earth."),
    "Li": ("Rechargeable batteries in phones and EVs.", "So light it floats on oil."),
    "C": ("Steel, fuels, pencils (graphite), diamonds, all organic life.", "Diamond and graphite are both pure carbon arranged differently."),
    "N": ("Fertilisers, food packaging, liquid-nitrogen cooling.", "Makes up about 78% of Earth's air."),
    "O": ("Breathing, hospitals, steelmaking, rocket oxidiser.", "Liquid oxygen is pale blue and attracted to magnets."),
    "F": ("Toothpaste (fluoride), non-stick coatings.", "The most electronegative element."),
    "Ne": ("Glowing advertising signs.", "Neon glows red-orange in a discharge tube."),
    "Na": ("Table salt, street lamps, baking soda.", "Stored under oil because it reacts violently with water."),
    "Mg": ("Light alloys, fireworks, chlorophyll.", "A magnesium atom sits at the centre of every chlorophyll molecule."),
    "Al": ("Cans, foil, aircraft bodies, window frames.", "Once more valuable than gold before cheap extraction was invented."),
    "Si": ("Computer chips, solar cells, glass.", "Second most abundant element in Earth's crust."),
    "P": ("Fertilisers, matches, DNA backbone.", "White phosphorus glows in the dark as it reacts with air."),
    "S": ("Sulfuric acid, vulcanised rubber, fungicides.", "Known since ancient times as 'brimstone'."),
    "Cl": ("Water disinfection, PVC, bleach.", "A poisonous gas on its own, but safe as chloride in table salt."),
    "Ar": ("Light bulbs, welding shield gas.", "Makes up almost 1% of air."),
    "K": ("Fertilisers, nerve signalling in the body.", "Bananas are a famous dietary source of potassium."),
    "Ca": ("Bones and teeth, cement, chalk.", "The most abundant metal in the human body."),
    "Ti": ("Aircraft, joint replacements, white paint.", "As strong as steel but about 45% lighter."),
    "Cr": ("Stainless steel, chrome plating.", "Gives rubies their red colour."),
    "Fe": ("Steel, construction, haemoglobin in blood.", "Earth's core is mostly iron and nickel."),
    "Co": ("Battery cathodes, blue glass, vitamin B12.", "Gives 'cobalt blue' its colour."),
    "Ni": ("Coins, stainless steel, batteries.", "Many coins contain nickel alloys."),
    "Cu": ("Electrical wires, plumbing, coins.", "The Statue of Liberty is green because its copper skin oxidised."),
    "Zn": ("Galvanising iron, batteries, sunscreen.", "Galvanising coats iron with zinc to prevent rusting."),
    "Br": ("Flame retardants, photography (historically).", "One of only two elements that are liquid at room temperature."),
    "Ag": ("Jewellery, mirrors, electronics.", "The best electrical conductor of all metals."),
    "Sn": ("Solder, tin-plated cans, bronze.", "Bronze is an alloy of copper and tin."),
    "I": ("Antiseptics, iodised salt.", "Iodine deficiency can cause goitre; iodised salt prevents it."),
    "Xe": ("Car headlights, ion thrusters for spacecraft.", "One of the few noble gases that can form compounds."),
    "W": ("Bulb filaments, drill bits.", "Has the highest melting point of all metals (3422 °C)."),
    "Pt": ("Catalytic converters, jewellery, lab electrodes.", "Rarer than gold."),
    "Au": ("Jewellery, electronics, dentistry.", "Gold doesn't tarnish, so ancient gold objects still shine."),
    "Hg": ("Older thermometers, fluorescent lamps.", "The only metal liquid at room temperature; toxic, so handled carefully."),
    "Pb": ("Car batteries, radiation shielding.", "Removed from petrol and paint because it is toxic."),
    "U": ("Nuclear power fuel.", "1 kg of U-235 can release about as much energy as ~2,700 tonnes of coal (approx)."),
    "Pu": ("Nuclear reactors, spacecraft power (Pu-238).", "Pu-238 powered the Voyager space probes."),
    "Ra": ("Historically in luminous paint (now banned).", "Discovered by Marie and Pierre Curie in 1898."),
}

# Aufbau order and well-known exceptions
_ORDER = ["1s", "2s", "2p", "3s", "3p", "4s", "3d", "4p", "5s", "4d", "5p", "6s", "4f", "5d", "6p", "7s", "5f", "6d", "7p"]
_CAP = {"s": 2, "p": 6, "d": 10, "f": 14}
_EXC = {24: "[Ar] 3d⁵ 4s¹", 29: "[Ar] 3d¹⁰ 4s¹", 41: "[Kr] 4d⁴ 5s¹", 42: "[Kr] 4d⁵ 5s¹", 44: "[Kr] 4d⁷ 5s¹",
        45: "[Kr] 4d⁸ 5s¹", 46: "[Kr] 4d¹⁰", 47: "[Kr] 4d¹⁰ 5s¹", 57: "[Xe] 5d¹ 6s²", 58: "[Xe] 4f¹ 5d¹ 6s²",
        64: "[Xe] 4f⁷ 5d¹ 6s²", 78: "[Xe] 4f¹⁴ 5d⁹ 6s¹", 79: "[Xe] 4f¹⁴ 5d¹⁰ 6s¹", 89: "[Rn] 6d¹ 7s²",
        90: "[Rn] 6d² 7s²", 91: "[Rn] 5f² 6d¹ 7s²", 92: "[Rn] 5f³ 6d¹ 7s²", 93: "[Rn] 5f⁴ 6d¹ 7s²", 96: "[Rn] 5f⁷ 6d¹ 7s²"}
_NOBLE = [(86, "Rn"), (54, "Xe"), (36, "Kr"), (18, "Ar"), (10, "Ne"), (2, "He")]
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _aufbau(z):
    out, left = [], z
    for orb in _ORDER:
        if left <= 0:
            break
        k = min(_CAP[orb[-1]], left)
        out.append((orb, k))
        left -= k
    return out


def configuration(z):
    if z in _EXC:
        return _EXC[z]
    full = _aufbau(z)
    for nz, sym in _NOBLE:
        if z > nz:
            core = len(_aufbau(nz))
            rest = sorted(full[core:], key=lambda x: (int(x[0][0]), "spdf".index(x[0][1])))
            return f"[{sym}] " + " ".join(f"{o}{str(k).translate(_SUP)}" for o, k in rest)
    return " ".join(f"{o}{str(k).translate(_SUP)}" for o, k in full)


def shells(z):
    """Electrons per shell (Bohr model) – from the orbital filling."""
    counts = {}
    for o, k in _aufbau(z):
        counts[int(o[0])] = counts.get(int(o[0]), 0) + k
    return [counts[n] for n in sorted(counts)]


ELEMENTS = []
for line in _RAW.splitlines():
    z, sym, name, mass, grp, per, cat = line.split()
    z, grp, per = int(z), int(grp), int(per)
    # table position: lanthanides row 9, actinides row 10
    if cat in ("lanthanide", "actinide") and not (z in (57, 89)):
        row, col = (9 if cat == "lanthanide" else 10), (z - 58 + 4 if cat == "lanthanide" else z - 90 + 4)
    elif z in (57, 89):
        row, col = (9 if z == 57 else 10), 3
    else:
        row, col = per, grp
    ELEMENTS.append(dict(z=z, sym=sym, name=name, mass=float(mass), group=grp or None, period=per, cat=cat, row=row, col=col))

BY_SYM = {e["sym"]: e for e in ELEMENTS}
BY_Z = {e["z"]: e for e in ELEMENTS}


def info(e):
    cat_name, color, cat_desc = CATEGORY_INFO[e["cat"]]
    uses, fact = USES.get(e["sym"], (f"Studied in research; typical uses follow its {cat_name.lower()} family.",
                                    f"{e['name']} is a {cat_name.lower()} in period {e['period']}."))
    sh = shells(e["z"])
    valence = sh[-1] if e["cat"] not in ("transition", "lanthanide", "actinide", "unknown") else None
    return dict(category=cat_name, color=color, properties=cat_desc, uses=uses, fact=fact,
                config=configuration(e["z"]), shells=sh, valence=valence)
