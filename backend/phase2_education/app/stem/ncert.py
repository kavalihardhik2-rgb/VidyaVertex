"""NCERT chapter lists for the 2026-27 session, used to link STEM Lab topics to textbook chapters.

Classes 6 to 8 use the new Curiosity (Science) and Ganita Prakash (Maths) books, Class 9 uses Exploration (Science)
and Ganita Manjari Part I (Maths). Classes 10 to 12 still use the rationalised books (new Class 10 and 11 books are
due from 2027-28, so these lists must be updated then). Chapter titles were checked on 3 December 2026 against
NCERT-based chapter listings (bharatnotes.com, extramarks.com, careerlauncher.com, pw.live); check them against the
NCERT PDFs at ncert.nic.in/textbook.php if a link looks wrong. State boards may use different books.
"""

BOOKS = {
    # ---------------- Science
    "curiosity6": ("Curiosity, Class 6", [
        "The Wonderful World of Science", "Diversity in the Living World", "Mindful Eating: A Path to a Healthy Body",
        "Exploring Magnets", "Measurement of Length and Motion", "Materials Around Us", "Temperature and Its Measurement",
        "A Journey Through States of Water", "Methods of Separation in Everyday Life",
        "Living Creatures: Exploring Their Characteristics", "Nature's Treasures", "Beyond Earth"]),
    "curiosity7": ("Curiosity, Class 7", [
        "The Ever-Evolving World of Science", "Exploring Substances: Acidic, Basic and Neutral",
        "Electricity: Circuits and their Components", "The World of Metals and Non-metals",
        "Changes Around Us: Physical and Chemical", "Adolescence: A Stage of Growth and Change", "Heat Transfer in Nature",
        "Measurement of Time and Motion", "Life Processes in Animals", "Life Processes in Plants",
        "Light, Shadows and Reflections", "Earth, Moon and the Sun"]),
    "curiosity8": ("Curiosity, Class 8", [
        "Exploring the Investigative World of Science", "The Invisible Living World", "Health: The Ultimate Treasure",
        "Electricity: Magnetic and Heating Effects", "Exploring Forces", "Pressure, Winds, Storms, and Cyclones",
        "Particulate Nature of Matter", "Nature of Matter: Elements, Compounds, and Mixtures",
        "The Amazing World of Solutes, Solvents, and Solutions", "Light: Mirrors and Lenses", "Keeping Time with the Skies",
        "How Nature Works in Harmony", "Our Home: Earth, a Unique Life-Sustaining Planet"]),
    "exploration9": ("Exploration, Class 9", [
        "Exploration: Entering the World of Secondary Science", "Cell: The Building Block of Life", "Tissues in Action",
        "Describing Motion Around Us", "Exploring Mixtures and their Separation", "How Forces Affect Motion",
        "Work, Energy, and Simple Machines", "Journey Inside the Atom", "Atomic Foundations of Matter",
        "Sound Waves: Characteristics and Applications", "Reproduction: How Life Continues",
        "Patterns in Life: Diversity and Classification", "Earth as a System: Energy, Matter, and Life"]),
    "science10": ("Science, Class 10", [
        "Chemical Reactions and Equations", "Acids, Bases and Salts", "Metals and Non-metals", "Carbon and its Compounds",
        "Life Processes", "Control and Coordination", "How do Organisms Reproduce?", "Heredity",
        "Light – Reflection and Refraction", "The Human Eye and the Colourful World", "Electricity",
        "Magnetic Effects of Electric Current", "Our Environment"]),
    "physics11": ("Physics, Class 11", [
        "Units and Measurements", "Motion in a Straight Line", "Motion in a Plane", "Laws of Motion",
        "Work, Energy and Power", "System of Particles and Rotational Motion", "Gravitation",
        "Mechanical Properties of Solids", "Mechanical Properties of Fluids", "Thermal Properties of Matter",
        "Thermodynamics", "Kinetic Theory", "Oscillations", "Waves"]),
    "physics12": ("Physics, Class 12", [
        "Electric Charges and Fields", "Electrostatic Potential and Capacitance", "Current Electricity",
        "Moving Charges and Magnetism", "Magnetism and Matter", "Electromagnetic Induction", "Alternating Current",
        "Electromagnetic Waves", "Ray Optics and Optical Instruments", "Wave Optics",
        "Dual Nature of Radiation and Matter", "Atoms", "Nuclei", "Semiconductor Electronics"]),
    "chemistry11": ("Chemistry, Class 11", [
        "Some Basic Concepts of Chemistry", "Structure of Atom", "Classification of Elements and Periodicity in Properties",
        "Chemical Bonding and Molecular Structure", "Thermodynamics", "Equilibrium", "Redox Reactions",
        "Organic Chemistry – Some Basic Principles and Techniques", "Hydrocarbons"]),
    "chemistry12": ("Chemistry, Class 12", [
        "Solutions", "Electrochemistry", "Chemical Kinetics", "The d- and f-Block Elements", "Coordination Compounds",
        "Haloalkanes and Haloarenes", "Alcohols, Phenols and Ethers", "Aldehydes, Ketones and Carboxylic Acids",
        "Amines", "Biomolecules"]),
    "biology11": ("Biology, Class 11", [
        "The Living World", "Biological Classification", "Plant Kingdom", "Animal Kingdom",
        "Morphology of Flowering Plants", "Anatomy of Flowering Plants", "Structural Organisation in Animals",
        "Cell: The Unit of Life", "Biomolecules", "Cell Cycle and Cell Division", "Photosynthesis in Higher Plants",
        "Respiration in Plants", "Plant Growth and Development", "Breathing and Exchange of Gases",
        "Body Fluids and Circulation", "Excretory Products and their Elimination", "Locomotion and Movement",
        "Neural Control and Coordination", "Chemical Coordination and Integration"]),
    "biology12": ("Biology, Class 12", [
        "Sexual Reproduction in Flowering Plants", "Human Reproduction", "Reproductive Health",
        "Principles of Inheritance and Variation", "Molecular Basis of Inheritance", "Evolution",
        "Human Health and Disease", "Microbes in Human Welfare", "Biotechnology: Principles and Processes",
        "Biotechnology and its Applications", "Organisms and Populations", "Ecosystem", "Biodiversity and Conservation"]),
    # ---------------- Maths
    "ganita6": ("Ganita Prakash, Class 6", [
        "Patterns in Mathematics", "Lines and Angles", "Number Play", "Data Handling and Presentation", "Prime Time",
        "Perimeter and Area", "Fractions", "Playing with Constructions", "Symmetry", "The Other Side of Zero"]),
    "ganita7a": ("Ganita Prakash Part 1, Class 7", [
        "Large Numbers Around Us", "Arithmetic Expressions", "A Peek Beyond the Point", "Expressions using Letter-Numbers",
        "Parallel and Intersecting Lines", "Number Play", "A Tale of Three Intersecting Lines", "Working with Fractions"]),
    "ganita7b": ("Ganita Prakash Part 2, Class 7", [
        "Geometric Twins", "Operations with Integers", "Finding Common Ground", "Another Peek Beyond the Point",
        "Connecting the Dots", "Constructions and Tilings", "Finding the Unknown"]),
    "ganita8a": ("Ganita Prakash Part 1, Class 8", [
        "A Square and A Cube", "Power Play", "A Story of Numbers", "Quadrilaterals", "Number Play",
        "We Distribute, Yet Things Multiply", "Proportional Reasoning-1"]),
    "ganita8b": ("Ganita Prakash Part 2, Class 8", [
        "Fractions in Disguise", "The Baudhayana-Pythagoras Theorem", "Proportional Reasoning-2",
        "Exploring Some Geometrical Themes", "Tales by Dots and Lines", "Algebra Play", "Area"]),
    "manjari9": ("Ganita Manjari Part I, Class 9", [
        "Orienting Yourself: The Use of Coordinates", "Introduction to Linear Polynomials", "The World of Numbers",
        "Exploring Algebraic Identities", "I'm Up and Down, and Round and Round", "Measuring Space: Perimeter and Area",
        "The Mathematics of Maybe: Introduction to Probability",
        "Predicting What Comes Next: Exploring Sequences and Progressions"]),
    "maths10": ("Mathematics, Class 10", [
        "Real Numbers", "Polynomials", "Pair of Linear Equations in Two Variables", "Quadratic Equations",
        "Arithmetic Progressions", "Triangles", "Coordinate Geometry", "Introduction to Trigonometry",
        "Some Applications of Trigonometry", "Circles", "Areas Related to Circles", "Surface Areas and Volumes",
        "Statistics", "Probability"]),
    "maths11": ("Mathematics, Class 11", [
        "Sets", "Relations and Functions", "Trigonometric Functions", "Complex Numbers and Quadratic Equations",
        "Linear Inequalities", "Permutations and Combinations", "Binomial Theorem", "Sequences and Series",
        "Straight Lines", "Conic Sections", "Introduction to Three Dimensional Geometry", "Limits and Derivatives",
        "Statistics", "Probability"]),
    "maths12": ("Mathematics, Class 12", [
        "Relations and Functions", "Inverse Trigonometric Functions", "Matrices", "Determinants",
        "Continuity and Differentiability", "Application of Derivatives", "Integrals", "Application of Integrals",
        "Differential Equations", "Vector Algebra", "Three Dimensional Geometry", "Linear Programming", "Probability"]),
}

GRADE = {"curiosity6": 6, "curiosity7": 7, "curiosity8": 8, "exploration9": 9, "science10": 10, "physics11": 11,
         "physics12": 12, "chemistry11": 11, "chemistry12": 12, "biology11": 11, "biology12": 12, "ganita6": 6,
         "ganita7a": 7, "ganita7b": 7, "ganita8a": 8, "ganita8b": 8, "manjari9": 9, "maths10": 10, "maths11": 11,
         "maths12": 12}

# Topic id -> list of (book, chapter number). Only chapters whose title clearly covers the topic are listed.
LINKS = {
    "p_motion": [("curiosity7", 8), ("curiosity8", 5), ("exploration9", 4), ("exploration9", 6), ("physics11", 3), ("physics11", 4)],
    "p_gravity": [("curiosity8", 5), ("physics11", 7)],
    "p_friction": [("curiosity8", 5), ("physics11", 4)],
    "p_energy": [("exploration9", 7), ("physics11", 5)],
    "p_waves": [("exploration9", 10), ("physics11", 14)],
    "p_light": [("curiosity7", 11), ("curiosity8", 10), ("science10", 9), ("science10", 10), ("physics12", 9)],
    "p_electric": [("curiosity7", 3), ("curiosity8", 4), ("science10", 11), ("physics12", 3)],
    "p_magnet": [("curiosity6", 4), ("curiosity8", 4), ("science10", 12), ("physics12", 4)],
    "p_heat": [("curiosity6", 7), ("curiosity7", 7), ("physics11", 10), ("physics11", 11)],
    "p_modern": [("physics12", 11), ("physics12", 12), ("physics12", 13)],
    "c_atom": [("curiosity8", 7), ("exploration9", 8), ("chemistry11", 2)],
    "c_periodic": [("chemistry11", 3)],
    "c_bond": [("science10", 4), ("chemistry11", 4)],
    "c_reactions": [("curiosity7", 5), ("science10", 1)],
    "c_acids": [("curiosity7", 2), ("science10", 2)],
    "c_organic": [("science10", 4), ("chemistry11", 8), ("chemistry11", 9)],
    "c_states": [("curiosity6", 8), ("curiosity8", 7), ("curiosity8", 9), ("exploration9", 5), ("chemistry12", 1)],
    "b_cell": [("curiosity8", 2), ("exploration9", 2), ("biology11", 8)],
    "b_heart": [("curiosity7", 9), ("science10", 5), ("biology11", 15)],
    "b_brain": [("science10", 6), ("biology11", 18)],
    "b_resp": [("curiosity7", 9), ("science10", 5), ("biology11", 14)],
    "b_digest": [("curiosity6", 3), ("curiosity7", 9), ("science10", 5)],
    "b_skeletal": [("exploration9", 3), ("biology11", 17)],
    "b_photo": [("curiosity7", 10), ("science10", 5), ("biology11", 11)],
    "b_plant": [("curiosity7", 10), ("exploration9", 11), ("science10", 7), ("biology12", 1)],
    "b_genetics": [("science10", 8), ("biology12", 4), ("biology12", 5)],
    "b_evolution": [("biology12", 6)],
    "b_eco": [("curiosity8", 12), ("exploration9", 13), ("science10", 13), ("biology12", 12), ("biology12", 13)],
    "b_micro": [("curiosity8", 2), ("biology12", 8)],
    "m_algebra": [("ganita7a", 4), ("ganita8a", 6), ("ganita8b", 6), ("manjari9", 4), ("maths10", 2), ("maths10", 4)],
    "m_linear": [("ganita7b", 7), ("manjari9", 2), ("maths10", 3)],
    "m_geometry": [("ganita6", 2), ("ganita7a", 5), ("ganita7a", 7), ("ganita8a", 4), ("ganita8b", 2), ("maths10", 6), ("maths10", 10)],
    "m_trig": [("maths10", 8), ("maths10", 9), ("maths11", 3)],
    "m_mensuration": [("ganita6", 6), ("ganita8b", 7), ("manjari9", 6), ("maths10", 12)],
    "m_stats": [("ganita6", 4), ("ganita8b", 5), ("maths10", 13), ("maths11", 13)],
    "m_prob": [("manjari9", 7), ("maths10", 14), ("maths11", 14), ("maths12", 13)],
    "m_coord": [("manjari9", 1), ("maths10", 7), ("maths11", 9), ("maths11", 10)],
    "m_calculus": [("maths11", 12), ("maths12", 5), ("maths12", 6), ("maths12", 7)],
    "m_number": [("ganita6", 3), ("ganita6", 5), ("ganita6", 10), ("ganita7a", 1), ("ganita8a", 1), ("ganita8a", 2), ("manjari9", 3), ("maths10", 1)],
}

NOTE = ("Chapters from the NCERT books for 2026-27: Curiosity and Ganita Prakash (Classes 6 to 8), Exploration and "
        "Ganita Manjari Part I (Class 9) and the current books for Classes 10 to 12. New Class 10 and 11 books arrive "
        "in 2027-28. State boards may differ.")


def links_for(topic_id: str) -> list[dict]:
    out = []
    for book, ch in LINKS.get(topic_id, []):
        name, chapters = BOOKS[book]
        out.append(dict(grade=GRADE[book], book=name, chapter=ch, title=chapters[ch - 1]))
    return sorted(out, key=lambda x: (x["grade"], x["book"], x["chapter"]))
