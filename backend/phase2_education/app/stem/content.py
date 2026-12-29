"""Subjects, topics, grade-adapted lessons and curriculum mapping.

Curriculum mapping is indicative (based on NCERT/CBSE chapter names) and can be
overridden by an administrator from the Admin Dashboard (stored in kv 'curriculum_map').
"""

SUBJECTS = {
    "physics": dict(name="PhysicsVision", short="Physics", mascot="Volt", emoji="⚡", icon="🪐",
                    c1="#3b82f6", c2="#8b5cf6", tagline="Forces, energy and the rules of the universe"),
    "chemistry": dict(name="ChemistryVision", short="Chemistry", mascot="Fizz", emoji="🧪", icon="⚗️",
                      c1="#a855f7", c2="#ec4899", tagline="Atoms, bonds and the reactions that build everything"),
    "biology": dict(name="BioVision AR", short="Biology", mascot="Leafy", emoji="🌿", icon="🧬",
                    c1="#10b981", c2="#14b8a6", tagline="Life, from tiny cells to whole ecosystems"),
    "math": dict(name="MathVision", short="Math", mascot="Pi-xel", emoji="📐", icon="∑",
                 c1="#f59e0b", c2="#3b82f6", tagline="Patterns, shapes and the language of science"),
}

MODES = {
    "explorer": dict(name="Explorer Mode", grades="6–8", emoji="🚀",
                     desc="Simple explanations, fun visuals and beginner missions."),
    "discoverer": dict(name="Discoverer Mode", grades="9–10", emoji="🔭",
                       desc="Concept-based learning, simulations and chapter assessments."),
    "innovator": dict(name="Innovator Mode", grades="11–12", emoji="🧠",
                      desc="Advanced concepts, detailed labs and competitive-exam practice."),
}


def mode_of(grade):
    g = int(grade)
    return "explorer" if g <= 8 else ("discoverer" if g <= 10 else "innovator")


CURRICULA = ["CBSE", "NCERT", "ICSE", "State Board – Maharashtra", "State Board – Tamil Nadu",
             "State Board – Karnataka", "Other"]
LANGUAGES = ["English", "Hindi", "Tamil", "Telugu", "Kannada", "Marathi", "Bengali", "Gujarati", "Malayalam"]


def T(id, subject, title, grade, ncert, explorer, discoverer, innovator, formulas=(), example="", sim=None, viz=None):
    # The original STEMVERSE chapter names (`ncert`) named the old NCERT books; textbook links now come from
    # app/stem/ncert.py, which follows the 2026-27 books, so the old names are not kept.
    return dict(id=id, subject=subject, title=title, grade=grade,
                levels=dict(explorer=explorer, discoverer=discoverer, innovator=innovator),
                formulas=list(formulas), example=example, sim=sim, viz=viz)


TOPICS = [
    # ------------------------------ PHYSICS ------------------------------
    T("p_motion", "physics", "Motion & Laws of Motion", 8, {8: "Force and Pressure", 9: "Motion; Force and Laws of Motion", 11: "Laws of Motion"},
      "Things keep doing what they are doing — staying still or moving — unless a push or pull changes them. A bigger push makes things speed up faster, and every push comes with an equal push back (like a balloon zooming when air rushes out).",
      "Newton's three laws: (1) inertia — a body stays at rest or in uniform motion unless an unbalanced force acts; (2) F = ma — acceleration is proportional to net force and inversely proportional to mass; (3) every action has an equal and opposite reaction. Uniform acceleration obeys v = u + at, s = ut + ½at², v² = u² + 2as.",
      "Newton's second law in its general form is F = dp/dt. In non-inertial frames we add pseudo-forces (−ma₀). Free-body diagrams, constraint relations and impulse J = ∫F dt = Δp solve multi-body problems; momentum is conserved when net external force is zero.",
      ["F = m·a", "v = u + a·t", "s = u·t + ½·a·t²", "v² = u² + 2·a·s", "p = m·v"],
      "A seat belt stops you continuing forward (inertia) when a car brakes suddenly.", sim="projectile"),
    T("p_gravity", "physics", "Gravity", 8, {9: "Gravitation", 11: "Gravitation"},
      "Gravity is an invisible pull between all things with mass. Earth pulls everything towards its centre, which is why a dropped ball falls. The Moon has weaker gravity, so you'd weigh about one-sixth as much there!",
      "Newton's law of gravitation: F = G·m₁·m₂/r². Near Earth's surface every object falls with g ≈ 9.8 m/s² (ignoring air). Weight W = m·g changes from planet to planet; mass does not.",
      "g at height h is g(1 − 2h/R) for h ≪ R; at depth d it is g(1 − d/R). Orbital speed v = √(GM/r), escape speed v = √(2GM/R) ≈ 11.2 km/s for Earth. Kepler's third law: T² ∝ r³.",
      ["F = G·m₁·m₂ / r²", "W = m·g", "g = G·M / R²", "v_escape = √(2·G·M / R)"],
      "Satellites stay in orbit because they 'fall' around Earth while moving sideways fast enough.", sim="freefall"),
    T("p_friction", "physics", "Force & Friction", 8, {8: "Friction", 11: "Laws of Motion"},
      "Friction is a force that tries to stop surfaces sliding over each other. Rough surfaces have more friction. It helps us walk without slipping, but also wears out shoe soles.",
      "Friction opposes relative motion. Static friction adjusts up to a limit μₛN; kinetic friction is f = μₖN where N is the normal reaction. Lubricants and ball bearings reduce friction; treads increase grip.",
      "On an incline the block slides when tan θ > μₛ. Net acceleration down a rough incline: a = g(sin θ − μₖ cos θ). Rolling friction is much smaller than sliding friction, which is why wheels are efficient.",
      ["f = μ·N", "a = g(sin θ − μ cos θ)"], "Sand is spread on icy roads to increase friction.", sim="friction"),
    T("p_energy", "physics", "Work, Energy & Power", 9, {9: "Work and Energy", 11: "Work, Energy and Power"},
      "Energy is what lets things do work — move, heat up or light up. Energy is never lost; it just changes form, like the stored energy in a stretched rubber band turning into motion.",
      "Work W = F·s·cos θ. Kinetic energy KE = ½mv², potential energy PE = mgh. Mechanical energy is conserved when only gravity acts. Power P = W/t, measured in watts; 1 kWh = 3.6 × 10⁶ J.",
      "The work–energy theorem: W_net = ΔKE. Conservative forces have potential functions (F = −dU/dx). Collisions conserve momentum; only elastic ones also conserve KE. Instantaneous power P = F·v.",
      ["W = F·s·cos θ", "KE = ½·m·v²", "PE = m·g·h", "P = W / t"],
      "A hydroelectric dam turns the potential energy of stored water into electrical energy.", sim="pendulum"),
    T("p_waves", "physics", "Sound & Waves", 8, {8: "Sound", 9: "Sound", 11: "Waves"},
      "Sound is made by vibrations that travel through air, water or solids as waves. Faster vibrations make a higher pitch; bigger vibrations sound louder. Sound cannot travel through empty space.",
      "A wave carries energy without carrying matter. Speed v = f·λ. Sound is a longitudinal wave (compressions and rarefactions) travelling about 343 m/s in air at 20 °C. Echoes need the reflector at least ~17 m away.",
      "A travelling wave is y = A sin(kx − ωt) with k = 2π/λ, ω = 2πf. Stationary waves on a string have fₙ = n·v/2L. The Doppler effect shifts frequency: f′ = f(v ± v₀)/(v ∓ vₛ). Speed of sound ∝ √T.",
      ["v = f·λ", "T = 1 / f", "f_n = n·v / 2L"], "Bats and SONAR use echoes to locate objects.", sim="wave"),
    T("p_light", "physics", "Light & Optics", 8, {8: "Light", 10: "Light – Reflection and Refraction; The Human Eye", 12: "Ray Optics"},
      "Light travels in straight lines. Mirrors bounce light back (reflection) and light bends when it goes from air into water or glass (refraction) — that's why a straw looks bent in a glass of water.",
      "Laws of reflection: angle of incidence = angle of reflection. Refraction follows Snell's law n₁ sin i = n₂ sin r. Mirror and lens formulas: 1/f = 1/v + 1/u (mirror) and 1/f = 1/v − 1/u (lens), magnification m = v/u (lens).",
      "Total internal reflection occurs when i exceeds the critical angle sin c = n₂/n₁ (optical fibres). Lens-maker's formula 1/f = (n−1)(1/R₁ − 1/R₂). Dispersion arises because n depends on wavelength.",
      ["n₁·sin i = n₂·sin r", "1/f = 1/v + 1/u (mirror)", "1/f = 1/v − 1/u (lens)", "sin c = n₂ / n₁"],
      "Optical fibres carry internet data as light using total internal reflection.", sim="refraction"),
    T("p_electric", "physics", "Electricity", 8, {8: "Chemical Effects of Electric Current", 10: "Electricity", 12: "Current Electricity"},
      "Electricity is the flow of tiny charged particles called electrons through a wire. A battery pushes them around a closed loop called a circuit. If the loop is broken, the bulb goes off.",
      "Ohm's law V = I·R. Resistances in series add (R = R₁ + R₂); in parallel 1/R = 1/R₁ + 1/R₂. Electric power P = V·I = I²R. Resistance R = ρL/A depends on material, length and thickness.",
      "Kirchhoff's current and voltage laws solve networks. A real cell has internal resistance: V = E − Ir. Maximum power transfers when load R equals internal r. Wheatstone bridge balances when P/Q = R/S.",
      ["V = I·R", "R_series = R₁ + R₂", "1/R_parallel = 1/R₁ + 1/R₂", "P = V·I"],
      "Household appliances are connected in parallel so each gets the full 230 V.", sim="circuit"),
    T("p_magnet", "physics", "Magnetism", 9, {10: "Magnetic Effects of Electric Current", 12: "Moving Charges and Magnetism"},
      "Magnets have a north and south pole. Opposite poles attract and like poles repel. An electric current also makes a magnetic field — that's how electromagnets in cranes lift scrap metal.",
      "Field lines leave N and enter S. A current-carrying wire produces circular field lines (right-hand thumb rule). A conductor in a field feels force F = BIL (Fleming's left-hand rule), the basis of electric motors.",
      "Biot–Savart law gives the field of current elements; Ampère's law B·2πr = μ₀I for a long wire. Lorentz force F = q(v × B) makes charges circle with r = mv/qB. Faraday's law ε = −dΦ/dt explains generators.",
      ["F = B·I·L", "B = μ₀·I / 2πr", "F = q·v·B·sin θ", "ε = −dΦ/dt"],
      "MRI scanners use very strong magnetic fields to image the inside of the body.", sim="magnet"),
    T("p_heat", "physics", "Heat & Thermodynamics", 7, {7: "Heat", 11: "Thermal Properties of Matter; Thermodynamics"},
      "Heat is energy that flows from hot things to cold things. It travels by conduction (through solids), convection (in liquids and gases) and radiation (like sunlight).",
      "Heat needed to warm a substance: Q = m·c·ΔT. During melting or boiling, heat changes state at constant temperature (latent heat Q = mL). Gases obey PV = nRT.",
      "First law: ΔU = Q − W. Heat engines have efficiency η = 1 − T_c/T_h (Carnot limit). Entropy of an isolated system never decreases. Isothermal work W = nRT ln(V₂/V₁).",
      ["Q = m·c·ΔT", "Q = m·L", "P·V = n·R·T", "η = 1 − T_c / T_h"],
      "Sea breezes form because land heats up faster than water during the day.", sim="gaslaw"),
    T("p_modern", "physics", "Modern Physics", 11, {12: "Dual Nature of Radiation and Matter; Atoms; Nuclei"},
      "At very small scales, light behaves like tiny packets of energy called photons, and atoms have a nucleus surrounded by electrons.",
      "Light comes in photons of energy E = hf. The photoelectric effect shows electrons are ejected only when f exceeds a threshold, regardless of brightness. Nuclei release energy through fission and fusion (E = mc²).",
      "Einstein's equation K_max = hf − φ. de Broglie wavelength λ = h/p. Bohr model energies Eₙ = −13.6/n² eV. Radioactive decay N = N₀e^(−λt), half-life t½ = 0.693/λ.",
      ["E = h·f", "K_max = h·f − φ", "λ = h / p", "N = N₀·e^(−λt)"],
      "Solar panels work because photons knock electrons free in semiconductors.", sim="photoelectric"),

    # ----------------------------- CHEMISTRY -----------------------------
    T("c_atom", "chemistry", "Atomic Structure", 8, {9: "Structure of the Atom", 11: "Structure of Atom"},
      "Everything is made of atoms. Each atom has a tiny centre (nucleus) with protons and neutrons, and electrons zooming around it in shells.",
      "Atomic number Z = number of protons; mass number A = protons + neutrons. Electrons fill shells K, L, M… holding 2, 8, 18 (2n²). Valence electrons decide how an atom bonds. Isotopes have the same Z but different A.",
      "Quantum numbers (n, l, mₗ, mₛ) describe orbitals. Electrons fill by the Aufbau principle, Pauli exclusion and Hund's rule (e.g., Cr = [Ar]3d⁵4s¹). Heisenberg: Δx·Δp ≥ h/4π.",
      ["A = Z + N", "max electrons in shell = 2n²"], "Carbon-14, an isotope of carbon, is used to date ancient objects.", viz="atom"),
    T("c_periodic", "chemistry", "Periodic Table", 8, {10: "Periodic Classification of Elements (rationalised)", 11: "Classification of Elements and Periodicity"},
      "The periodic table arranges all elements in order of their atomic number. Elements in the same column (group) behave in similar ways — like a family.",
      "Modern periodic law: properties are periodic functions of atomic number. Across a period atomic size decreases and electronegativity increases; down a group size increases and metallic character increases.",
      "Periodic trends follow effective nuclear charge Z_eff and shielding. Ionisation enthalpy, electron gain enthalpy and electronegativity (Pauling) trends have exceptions (e.g., N > O in IE₁ due to half-filled p³).",
      [], "Neon (group 18) is unreactive, which makes it safe for glowing signs.", viz="periodic"),
    T("c_bond", "chemistry", "Chemical Bonding", 9, {10: "Carbon and its Compounds", 11: "Chemical Bonding and Molecular Structure"},
      "Atoms join together to become more stable. They can share electrons (like in water) or give and take electrons (like in table salt).",
      "Ionic bonds form by electron transfer between metals and non-metals (NaCl). Covalent bonds share electron pairs (H₂O, CH₄). An electronegativity difference above ~1.7 usually means ionic character.",
      "VSEPR theory predicts shapes: CH₄ tetrahedral (109.5°), NH₃ trigonal pyramidal (~107°), H₂O bent (~104.5°). Hybridisation (sp, sp², sp³) and molecular orbital theory explain bond order: O₂ has bond order 2 and is paramagnetic.",
      ["bond order = (N_b − N_a) / 2"], "Water's bent shape makes it polar, which is why it dissolves so many substances.", viz="molecule"),
    T("c_reactions", "chemistry", "Chemical Reactions & Equations", 7, {7: "Physical and Chemical Changes", 10: "Chemical Reactions and Equations"},
      "In a chemical reaction, substances change into new substances — like iron rusting or a candle burning. Signs include colour change, gas bubbles, heat or light.",
      "Reactions are written as balanced equations obeying conservation of mass. Types: combination, decomposition, displacement, double displacement, redox. Oxidation is gain of oxygen/loss of electrons.",
      "Rate = k[A]^m[B]^n; the Arrhenius equation k = A·e^(−Ea/RT) explains why temperature speeds reactions. Equilibrium constant K_c = [products]/[reactants]; Le Chatelier's principle predicts shifts.",
      ["k = A·e^(−Ea/RT)", "K_c = [C]^c[D]^d / [A]^a[B]^b"], "Antacids neutralise excess stomach acid.", sim="rate"),
    T("c_acids", "chemistry", "Acids, Bases & Salts", 7, {7: "Acids, Bases and Salts", 10: "Acids, Bases and Salts"},
      "Acids taste sour (like lemon) and bases feel soapy. Indicators like litmus change colour to tell them apart: acids turn blue litmus red, bases turn red litmus blue.",
      "Acids release H⁺ ions in water; bases release OH⁻. pH below 7 is acidic, 7 neutral, above 7 basic. Acid + base → salt + water (neutralisation).",
      "pH = −log[H⁺]; pH + pOH = 14 at 25 °C. Weak acids partially ionise (Kₐ). Buffers resist pH change: Henderson equation pH = pKₐ + log([A⁻]/[HA]).",
      ["pH = −log₁₀[H⁺]", "pH + pOH = 14"], "Toothpaste is basic to neutralise acids that cause tooth decay.", sim="ph"),
    T("c_organic", "chemistry", "Organic Chemistry", 10, {10: "Carbon and its Compounds", 11: "Organic Chemistry – Basic Principles; Hydrocarbons"},
      "Carbon can make four bonds and join with itself in long chains and rings — that's why there are millions of carbon compounds, including the ones in living things.",
      "Hydrocarbons: alkanes (single bonds, CₙH₂ₙ₊₂), alkenes (double, CₙH₂ₙ), alkynes (triple, CₙH₂ₙ₋₂). Functional groups (–OH, –COOH, –CHO, >C=O) give families like alcohols and acids. Homologous series differ by –CH₂–.",
      "IUPAC naming, isomerism (structural, geometrical, optical), electronic effects (inductive, resonance) and reaction mechanisms (SN1/SN2, electrophilic addition) explain organic behaviour.",
      ["Alkane CₙH₂ₙ₊₂", "Alkene CₙH₂ₙ", "Alkyne CₙH₂ₙ₋₂"], "Ethanol is used as a fuel additive and in hand sanitisers.", viz="molecule"),
    T("c_states", "chemistry", "States of Matter & Solutions", 9, {9: "Matter in Our Surroundings; Is Matter Around Us Pure", 12: "Solutions"},
      "Matter can be solid, liquid or gas. Heating makes particles move faster, so ice melts into water and water boils into steam.",
      "Particles in solids vibrate in place, in liquids slide past each other, and in gases move freely. Concentration = mass of solute / volume of solution. Evaporation causes cooling.",
      "Molarity M = moles of solute / litres of solution. Colligative properties depend on particle count: ΔT_b = K_b·m, ΔT_f = K_f·m, osmotic pressure π = CRT.",
      ["Molarity = n / V", "P·V = n·R·T", "ΔT_f = K_f·m"], "Salt is spread on icy roads because it lowers water's freezing point.", sim="gaslaw"),

    # ------------------------------ BIOLOGY ------------------------------
    T("b_cell", "biology", "Cell Structure", 8, {8: "Cell – Structure and Functions", 9: "The Fundamental Unit of Life", 11: "Cell: The Unit of Life"},
      "All living things are made of cells — tiny building blocks. Plant cells have a tough cell wall and green chloroplasts; animal cells don't.",
      "Organelles: nucleus (genetic control), mitochondria (aerobic respiration, ATP), ribosomes (protein synthesis), ER, Golgi apparatus (packaging), lysosomes (digestion), plastids and a large vacuole in plants. The cell membrane is selectively permeable.",
      "The fluid mosaic model describes the membrane. Prokaryotes lack membrane-bound organelles. Endosymbiotic theory explains mitochondria and chloroplasts having their own DNA and 70S ribosomes.",
      [], "Onion peel cells are easy to see under a school microscope.", viz="cell"),
    T("b_heart", "biology", "Heart & Circulatory System", 7, {7: "Transportation in Animals and Plants", 10: "Life Processes", 11: "Body Fluids and Circulation"},
      "Your heart is a muscular pump about the size of your fist. It pushes blood through blood vessels to carry oxygen and food to every part of your body.",
      "The human heart has four chambers: two atria and two ventricles. Double circulation keeps oxygenated and deoxygenated blood separate. Arteries carry blood away from the heart; veins bring it back; capillaries exchange materials.",
      "The cardiac cycle (~0.8 s) involves atrial and ventricular systole/diastole. The SA node is the pacemaker; impulses pass through the AV node, bundle of His and Purkinje fibres. Cardiac output = stroke volume × heart rate (~5 L/min).",
      ["Cardiac output = stroke volume × heart rate"], "Doctors use a stethoscope to hear the 'lub-dub' of the heart valves closing.", viz="heart"),
    T("b_brain", "biology", "Brain & Nervous System", 9, {10: "Control and Coordination", 11: "Neural Control and Coordination"},
      "Your brain is the body's control centre. Nerves carry messages between the brain and the body very quickly, helping you think, feel and move.",
      "The nervous system has the CNS (brain, spinal cord) and PNS. Neurons carry impulses; synapses pass them chemically. Reflex arcs allow quick automatic responses. Cerebrum (thinking), cerebellum (balance), medulla (involuntary actions).",
      "Resting potential (~−70 mV) is maintained by the Na⁺/K⁺ pump; an action potential follows Na⁺ influx then K⁺ efflux. Myelinated fibres conduct faster by saltatory conduction. Neurotransmitters like acetylcholine cross the synaptic cleft.",
      [], "Pulling your hand from a hot pan before you feel pain is a reflex action.", viz="brain"),
    T("b_resp", "biology", "Lungs & Respiration", 7, {7: "Respiration in Organisms", 10: "Life Processes", 11: "Breathing and Exchange of Gases"},
      "When you breathe in, your lungs fill with air. Oxygen passes into your blood and carbon dioxide comes out to be breathed away.",
      "Air passes nose → trachea → bronchi → bronchioles → alveoli where gas exchange happens by diffusion. Aerobic respiration: glucose + O₂ → CO₂ + H₂O + energy (ATP). Anaerobic respiration in muscles produces lactic acid.",
      "Breathing is driven by the diaphragm and intercostal muscles creating pressure differences. Oxygen is carried by haemoglobin (oxygen dissociation curve is sigmoid). Glycolysis, Krebs cycle and ETC yield ~36–38 ATP per glucose (textbook value).",
      ["C₆H₁₂O₆ + 6O₂ → 6CO₂ + 6H₂O + energy"], "Athletes breathe faster during a race to supply more oxygen to their muscles.", viz="lungs"),
    T("b_digest", "biology", "Digestive System", 7, {7: "Nutrition in Animals", 10: "Life Processes"},
      "Digestion breaks food into tiny pieces your body can absorb. It starts in the mouth, continues in the stomach, and most absorption happens in the small intestine.",
      "Alimentary canal: mouth (salivary amylase) → oesophagus → stomach (HCl, pepsin) → small intestine (bile, pancreatic enzymes, absorption by villi) → large intestine (water absorption). Liver produces bile which emulsifies fats.",
      "Enzymes are substrate-specific: amylase (starch → maltose), pepsin and trypsin (proteins → peptides), lipase (fats → fatty acids + glycerol). Hormones gastrin, secretin and CCK regulate secretion.",
      [], "Villi and microvilli give the small intestine a large surface area, about 30 m² in an adult (a 2014 measurement; the old 'tennis court' figure is an overestimate).", viz="digestive"),
    T("b_skeletal", "biology", "Skeletal & Muscular Systems", 6, {6: "Body Movements (older NCERT)", 11: "Locomotion and Movement"},
      "Your skeleton (206 bones in adults) holds you up and protects organs. Muscles pull on bones to move them — they can only pull, never push.",
      "Joints: ball-and-socket (shoulder), hinge (knee), pivot (neck), gliding (wrist). Muscles work in antagonistic pairs (biceps/triceps). Cartilage and ligaments support joints.",
      "Skeletal muscle contraction follows the sliding filament theory: actin and myosin cross-bridges powered by ATP, triggered by Ca²⁺ release from the sarcoplasmic reticulum.",
      [], "Your skull is a set of fused bones that protects the brain.", viz="skeleton"),
    T("b_photo", "biology", "Photosynthesis", 7, {7: "Nutrition in Plants", 10: "Life Processes", 11: "Photosynthesis in Higher Plants"},
      "Green plants make their own food using sunlight, water and carbon dioxide. They release oxygen — the oxygen we breathe!",
      "6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂ in the presence of light and chlorophyll. It occurs in chloroplasts. Rate depends on light intensity, CO₂ concentration and temperature (limiting factors).",
      "Light reactions in the thylakoids split water and make ATP and NADPH; the Calvin cycle in the stroma fixes CO₂ using RuBisCO. C₄ plants (maize) avoid photorespiration using PEP carboxylase.",
      ["6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂"], "Aquarium plants release visible oxygen bubbles in bright light.", sim="photosynthesis"),
    T("b_plant", "biology", "Plant Anatomy & Reproduction", 7, {7: "Reproduction in Plants (older NCERT)", 10: "How do Organisms Reproduce?", 12: "Sexual Reproduction in Flowering Plants"},
      "Plants have roots (absorb water), stems (support and transport), leaves (make food) and flowers (make seeds). Bees help carry pollen between flowers.",
      "Xylem carries water up; phloem carries food. Flowers have sepals, petals, stamens (male) and pistil (female). Pollination is followed by fertilisation and seed formation. Asexual methods: cuttings, grafting, budding.",
      "Double fertilisation in angiosperms forms a diploid zygote and triploid endosperm. Transpiration pull and cohesion–tension explain ascent of sap. Plant hormones (auxin, gibberellin, cytokinin, ABA, ethylene) control growth.",
      [], "Potatoes grow new plants from the 'eyes' on their tubers.", viz="plant"),
    T("b_genetics", "biology", "Genetics & DNA", 9, {10: "Heredity", 12: "Principles of Inheritance; Molecular Basis of Inheritance"},
      "DNA is a tiny instruction book inside your cells. It's shaped like a twisted ladder and is why you may have your parent's eye colour.",
      "Genes are segments of DNA on chromosomes. Mendel's laws: dominance, segregation, independent assortment. A monohybrid cross Tt × Tt gives 3:1 phenotype and 1:2:1 genotype ratios. Bases pair A–T and G–C.",
      "DNA replication is semi-conservative. Central dogma: DNA → RNA → protein. Codons are triplets; 64 codons code 20 amino acids. Chargaff's rule: A = T, G = C. Dihybrid ratio 9:3:3:1.",
      ["A pairs with T, G pairs with C", "Monohybrid ratio 3:1"], "Doctors use DNA tests to diagnose some inherited conditions.", viz="dna"),
    T("b_evolution", "biology", "Evolution", 10, {10: "Heredity (evolution sections)", 12: "Evolution"},
      "Over a very long time living things slowly change. Those best suited to where they live survive and pass their features to their young.",
      "Darwin's natural selection: variation, inheritance, overproduction and survival of the fittest. Evidence: fossils, homologous organs (same origin), analogous organs (same function), and DNA comparisons.",
      "Hardy–Weinberg equilibrium p² + 2pq + q² = 1 holds without selection, mutation, migration, drift or non-random mating. Speciation via reproductive isolation; adaptive radiation (Darwin's finches).",
      ["p + q = 1", "p² + 2pq + q² = 1"], "Antibiotic-resistant bacteria are evolution happening fast.", sim="hardy"),
    T("b_eco", "biology", "Ecosystems & Biodiversity", 6, {7: "Forests: Our Lifeline (older NCERT)", 10: "Our Environment", 12: "Ecosystem; Biodiversity and Conservation"},
      "An ecosystem is living things plus their surroundings working together. Plants make food, animals eat plants or other animals, and decomposers recycle everything.",
      "Food chains and webs show energy flow: producers → herbivores → carnivores. Only about 10% of energy passes to the next trophic level. Biodiversity keeps ecosystems stable.",
      "Population dynamics: logistic growth dN/dt = rN(1 − N/K); predator–prey cycles (Lotka–Volterra). Ecological pyramids of number, biomass and energy. India has 4 biodiversity hotspots (Himalaya, Western Ghats–Sri Lanka, Indo-Burma, Sundaland).",
      ["dN/dt = r·N·(1 − N/K)", "10% energy rule"], "Removing tigers can let deer overgraze a forest.", sim="population"),
    T("b_micro", "biology", "Microorganisms", 6, {8: "Microorganisms: Friend and Foe", 12: "Microbes in Human Welfare"},
      "Microorganisms are living things too small to see without a microscope — bacteria, fungi, viruses and more. Some make us ill, but many are helpful, like the ones that turn milk into curd.",
      "Lactobacillus makes curd; yeast makes bread rise by producing CO₂. Pathogens cause diseases like cholera (bacteria) and influenza (virus). Vaccines train our immune system; antibiotics work on bacteria, not viruses.",
      "Microbes are used in sewage treatment, biogas (methanogens), antibiotics (penicillin from Penicillium) and biocontrol (Bt). Bacterial growth shows lag, log, stationary and death phases; doubling N = N₀·2ⁿ.",
      ["N = N₀ · 2ⁿ"], "Penicillin was discovered from a mould by Alexander Fleming in 1928.", sim="bacteria"),

    # -------------------------------- MATH --------------------------------
    T("m_algebra", "math", "Algebra", 6, {7: "Algebraic Expressions", 8: "Algebraic Expressions and Identities", 10: "Polynomials; Quadratic Equations"},
      "Algebra uses letters like x to stand for unknown numbers. Solving an equation means finding the number that makes both sides balance, like a see-saw.",
      "Identities: (a+b)² = a² + 2ab + b², a² − b² = (a+b)(a−b). Quadratic equations ax² + bx + c = 0 are solved by factorisation or x = (−b ± √D)/2a where D = b² − 4ac decides the nature of roots.",
      "Polynomial division and the remainder theorem; relationships between roots and coefficients (α+β = −b/a, αβ = c/a); complex roots when D < 0; inequalities and logarithmic/exponential equations.",
      ["(a+b)² = a² + 2ab + b²", "x = (−b ± √(b²−4ac)) / 2a", "D = b² − 4ac"],
      "Algebra helps work out how many items you can buy with a budget.", viz="graph"),
    T("m_linear", "math", "Linear Equations", 7, {7: "Simple Equations", 8: "Linear Equations in One Variable", 10: "Pair of Linear Equations in Two Variables"},
      "A linear equation has x only to the power 1, like 2x + 3 = 11. Do the same thing to both sides to keep it balanced and find x.",
      "A pair of linear equations represents two straight lines: one solution (intersecting), none (parallel), or infinitely many (coincident). Solve by substitution, elimination or cross-multiplication.",
      "Consistency is decided by ratios a₁/a₂, b₁/b₂, c₁/c₂ or by matrix determinants (Cramer's rule). Systems with n variables are solved by Gaussian elimination.",
      ["ax + b = 0 → x = −b/a", "a₁/a₂ ≠ b₁/b₂ → unique solution"], "Comparing two mobile plans is a pair of linear equations.", viz="graph"),
    T("m_geometry", "math", "Geometry", 6, {7: "Lines and Angles; Triangles", 9: "Triangles; Quadrilaterals; Circles", 10: "Triangles; Circles"},
      "Geometry is about shapes, sizes and angles. The angles in any triangle always add up to 180°.",
      "Congruence rules SSS, SAS, ASA, RHS; similarity rules AA, SSS, SAS. Pythagoras' theorem a² + b² = c² for right triangles. A tangent is perpendicular to the radius at the point of contact.",
      "Basic proportionality theorem, areas of similar triangles ∝ square of sides, cyclic quadrilateral properties, and vector methods for geometric proofs.",
      ["a² + b² = c²", "Sum of angles in a triangle = 180°", "Sum of interior angles of n-gon = (n−2)·180°"],
      "Builders use the 3-4-5 rule to make perfect right angles.", viz="geometry"),
    T("m_trig", "math", "Trigonometry", 10, {10: "Introduction to Trigonometry; Some Applications of Trigonometry", 11: "Trigonometric Functions"},
      "Trigonometry links the angles and sides of triangles — it lets you find the height of a tree from its shadow.",
      "sin θ = opposite/hypotenuse, cos θ = adjacent/hypotenuse, tan θ = opposite/adjacent. Identity sin²θ + cos²θ = 1. Standard values at 0°, 30°, 45°, 60°, 90°. Heights and distances use tan θ = h/d.",
      "Radian measure, graphs of trig functions with period 2π, compound angle formulas sin(A+B) = sinA cosB + cosA sinB, and general solutions of trigonometric equations.",
      ["sin²θ + cos²θ = 1", "tan θ = sin θ / cos θ", "sin(A+B) = sinA·cosB + cosA·sinB"],
      "Surveyors use angles of elevation to measure mountain heights.", viz="trig"),
    T("m_mensuration", "math", "Mensuration & 3D Shapes", 7, {8: "Mensuration", 9: "Surface Areas and Volumes", 10: "Surface Areas and Volumes"},
      "Mensuration means measuring shapes — how much space they cover (area) or hold (volume).",
      "Cube: V = a³, TSA = 6a². Cuboid: V = lbh. Cylinder: V = πr²h, CSA = 2πrh. Cone: V = ⅓πr²h, CSA = πrl. Sphere: V = (4/3)πr³, SA = 4πr².",
      "Frustum V = (πh/3)(R² + Rr + r²). Volumes of revolution via integration V = π∫y² dx. Optimisation of surface area for a given volume using calculus.",
      ["Cylinder V = πr²h", "Cone V = ⅓πr²h", "Sphere V = 4/3·πr³", "Sphere SA = 4πr²"],
      "Engineers calculate tank volumes to know how much water a building can store.", viz="solids"),
    T("m_stats", "math", "Statistics", 6, {6: "Data Handling", 9: "Statistics", 10: "Statistics"},
      "Statistics helps us understand data. The mean is the average, the median is the middle value and the mode is the most common one.",
      "For grouped data, mean = Σfx/Σf (or assumed-mean method), median = l + ((n/2 − cf)/f)·h, and mode = l + ((f₁−f₀)/(2f₁−f₀−f₂))·h.",
      "Measures of dispersion: variance σ² = Σ(x−x̄)²/n, standard deviation σ, coefficient of variation = σ/x̄ × 100. Correlation and regression lines.",
      ["Mean = Σx / n", "σ = √(Σ(x−x̄)² / n)"], "Cricket batting averages are statistics.", sim="stats"),
    T("m_prob", "math", "Probability", 8, {8: "Data Handling (chance)", 10: "Probability", 12: "Probability"},
      "Probability tells us how likely something is, from 0 (impossible) to 1 (certain). A fair coin has a 1/2 chance of landing heads.",
      "P(E) = favourable outcomes / total outcomes. P(not E) = 1 − P(E). With more trials, experimental probability gets closer to theoretical probability (law of large numbers).",
      "Conditional probability P(A|B) = P(A∩B)/P(B), Bayes' theorem, independent events P(A∩B) = P(A)P(B), binomial distribution P(X=r) = ⁿCᵣ pʳ qⁿ⁻ʳ.",
      ["P(E) = favourable / total", "P(A|B) = P(A∩B) / P(B)", "P(X=r) = ⁿCᵣ·pʳ·qⁿ⁻ʳ"],
      "Weather forecasts give the probability of rain.", sim="dice"),
    T("m_coord", "math", "Coordinate Geometry", 9, {9: "Coordinate Geometry", 10: "Coordinate Geometry", 11: "Straight Lines; Conic Sections"},
      "A coordinate grid uses two numbers (x, y) to find any point, like a map's grid reference.",
      "Distance = √((x₂−x₁)² + (y₂−y₁)²). Section formula divides a line in ratio m:n. Slope m = (y₂−y₁)/(x₂−x₁); line y = mx + c.",
      "Straight lines in various forms, angle between lines tan θ = |(m₁−m₂)/(1+m₁m₂)|, circles (x−h)² + (y−k)² = r², and conics (parabola, ellipse, hyperbola).",
      ["d = √((x₂−x₁)² + (y₂−y₁)²)", "m = (y₂−y₁)/(x₂−x₁)", "y = m·x + c"],
      "GPS locations are coordinates on a global grid.", viz="graph"),
    T("m_calculus", "math", "Calculus", 11, {11: "Limits and Derivatives", 12: "Continuity and Differentiability; Application of Derivatives; Integrals"},
      "Calculus is the maths of change — how fast something is changing right now, and how small pieces add up to a whole.",
      "The derivative is the slope of a curve at a point: d/dx(xⁿ) = nxⁿ⁻¹. Speed is the derivative of distance with respect to time.",
      "Limits, continuity, chain/product/quotient rules, maxima–minima (f′ = 0, f″ test), definite integrals as area ∫ₐᵇ f(x)dx = F(b) − F(a), and differential equations.",
      ["d/dx(xⁿ) = n·xⁿ⁻¹", "∫xⁿ dx = xⁿ⁺¹/(n+1) + C", "∫ₐᵇ f(x)dx = F(b) − F(a)"],
      "Speedometers effectively show the derivative of distance.", viz="graph"),
    T("m_number", "math", "Number Systems & Arithmetic", 6, {6: "Knowing Our Numbers; Playing with Numbers", 9: "Number Systems", 10: "Real Numbers"},
      "Numbers come in families: natural numbers, whole numbers, integers, fractions and decimals. Prime numbers have exactly two factors: 1 and themselves.",
      "Every composite number has a unique prime factorisation (Fundamental Theorem of Arithmetic). HCF × LCM = product of two numbers. Irrational numbers like √2 and π have non-terminating, non-repeating decimals.",
      "Euclid's division lemma a = bq + r, proofs of irrationality, complex numbers z = a + ib, modular arithmetic, and mathematical induction.",
      ["HCF(a,b) × LCM(a,b) = a × b", "a = b·q + r, 0 ≤ r < b"], "Encryption that protects online banking relies on prime numbers.", viz=None),
]

TOPIC = {t["id"]: t for t in TOPICS}


def topics_for(subject, grade=None):
    ts = [t for t in TOPICS if t["subject"] == subject]
    return ts


def curriculum_map():
    from app.stem import db
    override = db.kv_get(0, "curriculum_map", {}) or {}
    return override


def chapter_for(topic, grade, curriculum="CBSE"):
    """Return the mapped chapter for this grade (or nearest lower grade)."""
    over = curriculum_map().get(topic["id"], {})
    m = {int(k): v for k, v in topic["ncert"].items()}
    m.update({int(k): v for k, v in over.items()})
    best = None
    for g in sorted(m):
        if g <= int(grade):
            best = (g, m[g])
    if best is None and m:
        g = min(m)
        best = (g, m[g])
    return best


MASCOT_LINES = {
    "physics": "Hi, I'm Volt! ⚡ Let's bend light, launch rockets and bend the rules — I mean, *learn* the rules.",
    "chemistry": "Fizz here! 🧪 Every substance you've ever touched is atoms holding hands. Let's see how.",
    "biology": "I'm Leafy! 🌿 From one tiny cell to a whole rainforest — life is amazing. Let's explore.",
    "math": "Pi-xel reporting! 📐 Numbers are patterns in disguise. Let's crack them.",
}

CHARACTERS = [  # unlockable characters: (name, emoji, level needed)
    ("Nova", "🧑‍🚀", 1), ("Volt", "⚡", 2), ("Fizz", "🧪", 3), ("Leafy", "🌿", 4),
    ("Pi-xel", "📐", 5), ("Quark", "⚛️", 7), ("Helix", "🧬", 9), ("Nebula", "🌌", 12),
]
