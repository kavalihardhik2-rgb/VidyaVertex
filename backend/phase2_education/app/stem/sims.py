"""Scientific simulation models used by What-If mode, Virtual Labs and 'Imagine It'.

Every model uses textbook equations, states its assumptions, and returns
SIMULATED (calculated) data – never real measurements.
compute(p) -> dict(series=[(name, x, y)], xlabel, ylabel, scalars={label: (value, unit)},
                   notes=str, scene=small JSON drawing hint | None)
"""
import math

import numpy as np


G0 = 9.81


def S(name, label, lo, hi, default, step, unit="", options=None):
    return dict(name=name, label=label, min=lo, max=hi, default=default, step=step, unit=unit, options=options)


# ------------------------------------------------------------------ physics
def projectile(p):
    v, ang, g, h0 = p["v"], math.radians(p["angle"]), p["g"], p["h0"]
    vx, vy = v * math.cos(ang), v * math.sin(ang)
    t_flight = (vy + math.sqrt(vy ** 2 + 2 * g * h0)) / g
    t = np.linspace(0, t_flight, 200)
    x, y = vx * t, h0 + vy * t - 0.5 * g * t ** 2
    hmax = h0 + vy ** 2 / (2 * g)
    rng = vx * t_flight
    return dict(series=[("trajectory", x, y)], xlabel="Horizontal distance (m)", ylabel="Height (m)",
                scalars={"Range": (rng, "m"), "Max height": (hmax, "m"), "Time of flight": (t_flight, "s"),
                         "Impact speed": (math.hypot(vx, vy - g * t_flight), "m/s")},
                notes=f"Horizontal velocity stays {vx:.1f} m/s (no air resistance). Vertical velocity changes by {g} m/s every second.")


def freefall(p):
    g, h, m = p["g"], p["h"], p["m"]
    T = math.sqrt(2 * h / g)
    t = np.linspace(0, T, 150)
    return dict(series=[("height", t, h - 0.5 * g * t ** 2)], xlabel="Time (s)", ylabel="Height (m)",
                scalars={"Fall time": (T, "s"), "Impact speed": (g * T, "m/s"), "Weight": (m * g, "N")},
                notes="Mass changes the weight but NOT the fall time — all objects fall together without air resistance.")


def friction(p):
    m, th, mu = p["m"], math.radians(p["angle"]), p["mu"]
    N = m * G0 * math.cos(th)
    pull = m * G0 * math.sin(th)
    fmax = mu * N
    slides = pull > fmax
    a = G0 * (math.sin(th) - mu * math.cos(th)) if slides else 0
    angles = np.linspace(0, 60, 120)
    acc = np.maximum(0, G0 * (np.sin(np.radians(angles)) - mu * np.cos(np.radians(angles))))
    return dict(series=[("acceleration vs angle", angles, acc)], xlabel="Incline angle (°)", ylabel="Acceleration (m/s²)",
                scalars={"Normal force": (N, "N"), "Gravity component down slope": (pull, "N"),
                         "Max friction": (fmax, "N"), "Acceleration": (a, "m/s²"),
                         "Critical angle": (math.degrees(math.atan(mu)), "°")},
                notes=("The block SLIDES because the downhill pull exceeds maximum friction." if slides
                       else "The block STAYS PUT — static friction balances the downhill pull."))


def pendulum(p):
    L, g, A = p["L"], p["g"], math.radians(p["amp"])
    T0 = 2 * math.pi * math.sqrt(L / g)
    T = T0 * (1 + A ** 2 / 16 + 11 * A ** 4 / 3072)
    t = np.linspace(0, 3 * T, 400)
    theta = np.degrees(A) * np.cos(2 * math.pi * t / T)
    return dict(series=[("angle", t, theta)], xlabel="Time (s)", ylabel="Angle (°)",
                scalars={"Period (small-angle)": (T0, "s"), "Period (with amplitude correction)": (T, "s"),
                         "Frequency": (1 / T, "Hz"), "Max speed": (math.sqrt(2 * g * L * (1 - math.cos(A))), "m/s")},
                notes="Period depends on length and gravity, not on mass. Large swings take slightly longer.")


def wave(p):
    f, A, v = p["f"], p["A"], p["v"]
    lam = v / f
    x = np.linspace(0, 3 * lam, 400)
    return dict(series=[("displacement at t=0", x, A * np.sin(2 * math.pi * x / lam))], xlabel="Position (m)", ylabel="Displacement",
                scalars={"Wavelength": (lam, "m"), "Period": (1 / f, "s")},
                notes="For a fixed speed, a higher frequency means a shorter wavelength (v = fλ).")


def refraction(p):
    n1, n2, i = p["n1"], p["n2"], p["i"]
    s = n1 * math.sin(math.radians(i)) / n2
    tir = s > 1
    r = None if tir else math.degrees(math.asin(s))
    ix, iy = -math.sin(math.radians(i)), math.cos(math.radians(i))
    rays = [dict(name="incident", points=[[ix, iy], [0, 0]])]
    if tir:
        rays.append(dict(name="totally reflected", points=[[0, 0], [-ix, iy]]))
    else:
        rx, ry = math.sin(math.radians(r)), -math.cos(math.radians(r))
        rays.append(dict(name="refracted", points=[[0, 0], [rx, ry]]))
        rays.append(dict(name="weak reflection", points=[[0, 0], [-ix, iy]], faint=True))
    ii = np.linspace(0, 89, 180)
    ss = n1 * np.sin(np.radians(ii)) / n2
    rr = np.where(ss <= 1, np.degrees(np.arcsin(np.clip(ss, -1, 1))), np.nan)
    sc = {"Angle of refraction": (r if r is not None else float("nan"), "°")}
    if n1 > n2:
        sc["Critical angle"] = (math.degrees(math.asin(n2 / n1)), "°")
    return dict(series=[("refraction angle", ii, rr)], xlabel="Angle of incidence (°)", ylabel="Angle of refraction (°)",
                scalars=sc, scene=dict(kind="rays", rays=rays, n1=n1, n2=n2),
                notes=("TOTAL INTERNAL REFLECTION — the light cannot leave the denser medium." if tir else
                       ("Light bends TOWARDS the normal entering a denser medium." if n2 > n1 else "Light bends AWAY from the normal entering a rarer medium.")))


def circuit(p):
    V, R1, R2, R3 = p["V"], p["R1"], p["R2"], p["R3"]
    series = p["config"] == "Series"
    if series:
        R = R1 + R2 + R3
        I = V / R
        branch = [(f"R{k}", I, I * r) for k, r in zip((1, 2, 3), (R1, R2, R3))]
    else:
        R = 1 / (1 / R1 + 1 / R2 + 1 / R3)
        I = V / R
        branch = [(f"R{k}", V / r, V) for k, r in zip((1, 2, 3), (R1, R2, R3))]
    vs = np.linspace(0, 24, 50)
    sc = {"Equivalent resistance": (R, "Ω"), "Total current": (I, "A"), "Total power": (V * I, "W")}
    for nm, i, v in branch:
        sc[f"{nm}: current"] = (i, "A")
        sc[f"{nm}: voltage"] = (v, "V")
    return dict(series=[("I–V line (Ohm's law)", vs, vs / R)], xlabel="Battery voltage (V)", ylabel="Total current (A)",
                scalars=sc, scene=dict(kind="bars", title="Current through each resistor (A)",
                                       bars=[[b[0], b[1]] for b in branch]),
                notes=("Series: same current everywhere; voltages add up." if series else
                       "Parallel: same voltage across each branch; currents add up, and equivalent R is smaller than the smallest resistor."))


def magnet(p):
    I, d = p["I"], p["d"] / 100
    mu0 = 4 * math.pi * 1e-7
    B = mu0 * I / (2 * math.pi * d)
    r = np.linspace(0.005, 0.2, 200)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    Y, X = np.mgrid[-2:2:120j, -2:2:120j]
    # field of a bar magnet modelled as two poles
    def pole(x0, q):
        dx, dy = X - x0, Y
        r3 = (dx ** 2 + dy ** 2 + 0.02) ** 1.5
        return q * dx / r3, q * dy / r3
    bx1, by1 = pole(-0.5, -1)
    bx2, by2 = pole(0.5, 1)
    fig, ax = plt.subplots(figsize=(5, 4), facecolor="#0b1230")
    ax.set_facecolor("#0b1230")
    ax.streamplot(X, Y, bx1 + bx2, by1 + by2, color="#22d3ee", density=1.3, linewidth=0.8, arrowsize=0.8)
    ax.add_patch(plt.Rectangle((-0.5, -0.15), 0.5, 0.3, color="#3b82f6"))
    ax.add_patch(plt.Rectangle((0, -0.15), 0.5, 0.3, color="#ef4444"))
    ax.text(-0.25, 0, "S", color="white", ha="center", va="center", fontweight="bold")
    ax.text(0.25, 0, "N", color="white", ha="center", va="center", fontweight="bold")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("Bar-magnet field lines (simulated)", color="white", fontsize=10)
    return dict(series=[("B around a long straight wire", r * 100, mu0 * I / (2 * math.pi * r) * 1e6)],
                xlabel="Distance from wire (cm)", ylabel="Magnetic field (µT)",
                scalars={"Field at chosen distance": (B * 1e6, "µT"), "Compared with Earth's field (~50 µT)": (B * 1e6 / 50, "×")},
                notes="B = μ₀I/2πr: doubling the current doubles the field; doubling the distance halves it.", mpl=fig)


def gaslaw(p):
    n, T, V = p["n"], p["T"], p["V"] / 1000
    R = 8.314
    P = n * R * T / V
    vs = np.linspace(1, 50, 200) / 1000
    return dict(series=[(f"isotherm at {T:.0f} K", vs * 1000, n * R * T / vs / 1000)], xlabel="Volume (L)", ylabel="Pressure (kPa)",
                scalars={"Pressure": (P / 1000, "kPa"), "Pressure (atm)": (P / 101325, "atm")},
                notes="Ideal gas: pressure rises with temperature and amount, and falls as volume increases (Boyle's law).")


METALS = {"Caesium (2.1 eV)": 2.1, "Potassium (2.3 eV)": 2.3, "Sodium (2.75 eV)": 2.75, "Zinc (4.3 eV)": 4.3, "Platinum (5.6 eV)": 5.6}


def photoelectric(p):
    h, e = 6.626e-34, 1.602e-19
    phi = METALS[p["metal"]]
    f = p["f"] * 1e14
    E = h * f / e
    K = max(0.0, E - phi)
    fs = np.linspace(1e14, 20e14, 200)
    return dict(series=[("K_max", fs / 1e14, np.maximum(0, h * fs / e - phi))], xlabel="Frequency (×10¹⁴ Hz)", ylabel="Max kinetic energy (eV)",
                scalars={"Photon energy": (E, "eV"), "Work function": (phi, "eV"), "K_max": (K, "eV"),
                         "Threshold frequency": (phi * e / h / 1e14, "×10¹⁴ Hz"), "Stopping potential": (K, "V")},
                notes=("Electrons ARE emitted." if K > 0 else "No electrons — photon energy is below the work function, however bright the light."))


# ------------------------------------------------------------------ chemistry
def rate(p):
    T, Ea, c0 = p["T"], p["Ea"] * 1000, p["c0"]
    A = 1e10
    k = A * math.exp(-Ea / (8.314 * T))
    t = np.linspace(0, 5 / max(k, 1e-12), 200) if k > 1e-12 else np.linspace(0, 1, 2)
    k_ref = A * math.exp(-Ea / (8.314 * 298))
    return dict(series=[("[A] (first order)", t, c0 * np.exp(-k * t))], xlabel="Time (s)", ylabel="Concentration (mol/L)",
                scalars={"Rate constant k": (k, "s⁻¹"), "Half-life": (math.log(2) / k, "s"), "Initial rate": (k * c0, "mol/L·s"),
                         "Speed-up vs 25 °C": (k / k_ref, "×")},
                notes="Arrhenius model with A = 10¹⁰ s⁻¹ (illustrative). Every ~10 °C rise often roughly doubles the rate for typical Ea.")


def ph(p):
    ca, va, cb = p["ca"], p["va"], p["cb"]
    vb = np.linspace(0, 2 * ca * va / cb, 300)
    na, nb = ca * va / 1000, cb * vb / 1000
    vt = (va + vb) / 1000
    h = np.where(na > nb, (na - nb) / vt, 1e-14 / np.maximum((nb - na) / vt, 1e-14))
    ph_ = -np.log10(np.clip(np.where(np.isclose(na, nb), 1e-7, h), 1e-14, 10))
    veq = ca * va / cb
    return dict(series=[("pH", vb, ph_)], xlabel="NaOH added (mL)", ylabel="pH",
                scalars={"Equivalence volume": (veq, "mL"), "Starting pH": (-math.log10(ca), ""),
                         "pH at equivalence": (7.0, "")},
                notes="Strong acid (HCl) titrated with strong base (NaOH) at 25 °C. The steep jump near equivalence is why indicators work.")


# ------------------------------------------------------------------ biology
def photosynthesis(p):
    L, co2, T = p["light"], p["co2"], p["temp"]
    def rate_(L, co2, T):
        fl = L / (L + 300)
        fc = co2 / (co2 + 400)
        ft = np.exp(-((T - 25) / 10) ** 2)
        return 100 * fl * fc * ft * 2
    Ls = np.linspace(0, 2000, 200)
    lim = min(("light", L / (L + 300)), ("CO₂", co2 / (co2 + 400)), ("temperature", math.exp(-((T - 25) / 10) ** 2)), key=lambda x: x[1])
    return dict(series=[(f"rate at {co2:.0f} ppm, {T:.0f} °C", Ls, rate_(Ls, co2, T))], xlabel="Light intensity (µmol photons/m²/s)",
                ylabel="Relative O₂ production (%)", scalars={"Relative rate": (float(rate_(L, co2, T)), "%"), "Limiting factor": (lim[0], "")},
                notes="Illustrative limiting-factor model (saturating light & CO₂ curves, temperature optimum ~25 °C). Real plants vary by species.")


def population(p):
    a, b, c, d = p["prey_growth"], p["predation"] / 100, p["pred_death"], p["efficiency"] / 100
    x, y = p["prey0"], p["pred0"]
    dt, steps = 0.02, 3000
    X, Y, Tt = [], [], []
    for i in range(steps):
        X.append(x); Y.append(y); Tt.append(i * dt)
        dx = a * x * (1 - x / 1000) - b * x * y
        dy = d * b * x * y - c * y
        x, y = max(x + dx * dt, 0), max(y + dy * dt, 0)
    return dict(series=[("prey (deer)", np.array(Tt), np.array(X)), ("predators (tigers ×10)", np.array(Tt), np.array(Y) * 10)],
                xlabel="Time (years)", ylabel="Population", scalars={"Final prey": (X[-1], ""), "Final predators": (Y[-1], ""),
                                                                    "Peak prey": (max(X), "")},
                notes="Lotka–Volterra predator–prey model with a prey carrying capacity of 1000. Populations rise and fall in linked cycles.")


def bacteria(p):
    n0, td, K = p["n0"], p["td"], p["K"]
    r = math.log(2) / td
    t = np.linspace(0, 24 * 60, 400)
    N = K / (1 + (K - n0) / n0 * np.exp(-r * t))
    return dict(series=[("logistic", t / 60, N), ("unlimited exponential", t / 60, np.minimum(n0 * np.exp(r * t), K * 3))],
                xlabel="Time (hours)", ylabel="Number of bacteria",
                scalars={"After 6 h": (float(K / (1 + (K - n0) / n0 * math.exp(-r * 360))), ""), "Growth rate r": (r * 60, "per hour")},
                notes="Food and space limit growth (carrying capacity), turning exponential growth into an S-curve.")


def hardy(p):
    q, s, gens = p["q"], p["s"], int(p["gens"])
    qs = [q]
    for _ in range(gens):
        q = q * (1 - s * q) / (1 - s * q * q)
        qs.append(q)
    g = np.arange(gens + 1)
    qa = np.array(qs)
    return dict(series=[("q (recessive allele)", g, qa), ("aa frequency (q²)", g, qa ** 2)], xlabel="Generation", ylabel="Frequency",
                scalars={"Final q": (qs[-1], ""), "Final carriers 2pq": (2 * qs[-1] * (1 - qs[-1]), "")},
                notes="Selection against the recessive phenotype (aa). Rare recessive alleles hide in carriers, so they fall slowly.")


def oxygen(p):
    T = p["temp"] + 273.15
    lnDO = -139.34411 + 1.575701e5 / T - 6.642308e7 / T ** 2 + 1.2438e10 / T ** 3 - 8.621949e11 / T ** 4
    DO = math.exp(lnDO) * (1 - p["salinity"] / 100 * 0.18)
    air = 101325 * 0.2095 * 32 / (8.314 * T)  # g/m³ = mg/L
    need = p["need"]  # g O2 / min
    water = need * 1000 / (DO * 0.8)
    air_l = need * 1000 / (air * 0.25)
    temps = np.linspace(0, 40, 100) + 273.15
    do_curve = np.exp(-139.34411 + 1.575701e5 / temps - 6.642308e7 / temps ** 2 + 1.2438e10 / temps ** 3 - 8.621949e11 / temps ** 4)
    return dict(series=[("dissolved O₂ in fresh water", temps - 273.15, do_curve)], xlabel="Water temperature (°C)", ylabel="O₂ (mg/L)",
                scalars={"O₂ in water": (DO, "mg/L"), "O₂ in air": (air, "mg/L"), "Air has": (air / DO, "× more O₂"),
                         "Water to pump through 'gills'": (water, "L/min"), "Air breathed by lungs": (air_l, "L/min")},
                notes="Benson–Krause solubility equation for O₂; gills assumed to extract 80%, lungs 25%. Shows why humans can't simply breathe water.")


# ------------------------------------------------------------------ math
def dice(p):
    rng = np.random.default_rng(int(p["seed"]))
    n, k = int(p["trials"]), int(p["dice"])
    rolls = rng.integers(1, 7, size=(n, k)).sum(axis=1)
    vals = np.arange(k, 6 * k + 1)
    exp = np.array([np.mean(rolls == v) for v in vals])
    # theoretical via convolution
    th = np.ones(6) / 6
    dist = th
    for _ in range(k - 1):
        dist = np.convolve(dist, th)
    return dict(series=[("experimental", vals, exp), ("theoretical", vals, dist)], xlabel="Sum of dice", ylabel="Probability",
                scalars={"Most frequent sum": (int(vals[np.argmax(exp)]), ""), "Experimental mean": (float(rolls.mean()), ""),
                         "Theoretical mean": (3.5 * k, ""), "Max error": (float(np.max(np.abs(exp - dist))), "")},
                notes="Random simulation: with more trials the experimental distribution approaches the theory (law of large numbers).", bars=True)


def stats_sim(p):
    rng = np.random.default_rng(int(p["seed"]))
    data = rng.normal(p["mean"], p["sd"], int(p["n"]))
    hist, edges = np.histogram(data, bins=15)
    mids = (edges[:-1] + edges[1:]) / 2
    return dict(series=[("frequency", mids, hist)], xlabel="Value", ylabel="Frequency",
                scalars={"Sample mean": (float(data.mean()), ""), "Median": (float(np.median(data)), ""),
                         "Std deviation": (float(data.std()), "")},
                notes="Random sample from a normal distribution; bigger samples give means closer to the true mean.", bars=True)


SIMS = {
    "projectile": dict(subject="physics", title="Projectile Motion", fn=projectile,
                       params=[S("v", "Launch speed", 1, 60, 20, 1, "m/s"), S("angle", "Launch angle", 5, 85, 45, 1, "°"),
                               S("g", "Gravity", 1.0, 25.0, 9.8, 0.1, "m/s²"), S("h0", "Launch height", 0, 50, 0, 1, "m")],
                       assumptions="No air resistance; flat ground; constant gravity.",
                       whatif=["What if gravity increases?", "What if the angle changes?", "What if speed doubles? (range ×4)"]),
    "freefall": dict(subject="physics", title="Free Fall on Different Worlds", fn=freefall,
                     params=[S("g", "Gravity (Moon 1.62, Mars 3.71, Earth 9.81, Jupiter 24.8)", 0.5, 30.0, 9.81, 0.01, "m/s²"),
                             S("h", "Drop height", 1, 200, 20, 1, "m"), S("m", "Mass", 0.1, 100.0, 1.0, 0.1, "kg")],
                     assumptions="Vacuum (no air drag); g constant over the fall.", whatif=["What if gravity doubles?", "Does a heavier ball fall faster?"]),
    "friction": dict(subject="physics", title="Block on a Rough Incline", fn=friction,
                     params=[S("m", "Mass", 0.5, 50.0, 5.0, 0.5, "kg"), S("angle", "Incline angle", 0, 60, 25, 1, "°"),
                             S("mu", "Coefficient of friction μ", 0.0, 1.0, 0.3, 0.01)],
                     assumptions="μ_static = μ_kinetic; rigid block; g = 9.81 m/s².", whatif=["What if the surface is icier?", "What if the slope is steeper?"]),
    "pendulum": dict(subject="physics", title="Simple Pendulum", fn=pendulum,
                     params=[S("L", "String length", 0.1, 5.0, 1.0, 0.1, "m"), S("g", "Gravity", 1.0, 25.0, 9.81, 0.01, "m/s²"),
                             S("amp", "Amplitude", 1, 60, 10, 1, "°")],
                     assumptions="Massless string, no friction; series correction for large angles.", whatif=["What if the string is 4× longer?", "What if the pendulum is on the Moon?"]),
    "wave": dict(subject="physics", title="Waves: Frequency & Wavelength", fn=wave,
                 params=[S("f", "Frequency", 20, 2000, 440, 10, "Hz"), S("A", "Amplitude", 0.1, 2.0, 1.0, 0.1), S("v", "Wave speed", 100, 1500, 343, 1, "m/s")],
                 assumptions="Ideal sinusoidal wave in a uniform medium.", whatif=["What if frequency doubles?", "What if sound travels in water (≈1480 m/s)?"]),
    "refraction": dict(subject="physics", title="Reflection & Refraction of Light", fn=refraction,
                       params=[S("n1", "Refractive index n₁ (top)", 1.0, 2.5, 1.0, 0.01), S("n2", "Refractive index n₂ (bottom)", 1.0, 2.5, 1.5, 0.01),
                               S("i", "Angle of incidence", 0, 89, 40, 1, "°")],
                       assumptions="Snell's law at a flat boundary; Fresnel reflection estimate at normal incidence.", whatif=["What if light goes from glass to air?", "When does total internal reflection start?"]),
    "circuit": dict(subject="physics", title="Electric Circuit Builder", fn=circuit,
                    params=[S("V", "Battery voltage", 1, 24, 12, 0.5, "V"), S("R1", "R1", 1, 100, 10, 1, "Ω"), S("R2", "R2", 1, 100, 20, 1, "Ω"),
                            S("R3", "R3", 1, 100, 30, 1, "Ω"), S("config", "Connection", 0, 0, "Series", 0, options=["Series", "Parallel"])],
                    assumptions="Ideal battery (no internal resistance) and ideal wires.", whatif=["What if resistance increases?", "Series vs parallel?"]),
    "magnet": dict(subject="physics", title="Magnetic Fields", fn=magnet,
                   params=[S("I", "Wire current", 0.5, 50.0, 10.0, 0.5, "A"), S("d", "Distance from wire", 0.5, 20.0, 2.0, 0.5, "cm")],
                   assumptions="Infinitely long straight wire in air; bar magnet modelled as two point poles.", whatif=["What if the current doubles?"]),
    "gaslaw": dict(subject="chemistry", title="Gas Laws (PV = nRT)", fn=gaslaw,
                   params=[S("n", "Amount of gas", 0.1, 5.0, 1.0, 0.1, "mol"), S("T", "Temperature", 100, 1000, 298, 1, "K"),
                           S("V", "Volume", 1, 50, 24.5, 0.5, "L")],
                   assumptions="Ideal gas: no intermolecular forces, point particles.", whatif=["What if temperature doubles?", "What if the volume halves?"]),
    "photoelectric": dict(subject="physics", title="Photoelectric Effect", fn=photoelectric,
                          params=[S("f", "Light frequency (×10¹⁴ Hz)", 1.0, 20.0, 7.5, 0.1), S("metal", "Metal", 0, 0, "Sodium (2.75 eV)", 0, options=list(METALS))],
                          assumptions="Einstein's photoelectric equation; work functions are typical textbook values.", whatif=["What if we use red light?", "What if the metal changes?"]),
    "rate": dict(subject="chemistry", title="Reaction Rate & Temperature", fn=rate,
                 params=[S("T", "Temperature", 273, 400, 298, 1, "K"), S("Ea", "Activation energy", 20, 120, 60, 1, "kJ/mol"),
                         S("c0", "Starting concentration", 0.1, 2.0, 1.0, 0.1, "mol/L")],
                 assumptions="First-order reaction; Arrhenius pre-factor fixed at 10¹⁰ s⁻¹ (illustrative).", whatif=["What if the temperature rises by 10 °C?", "What does a catalyst (lower Ea) do?"]),
    "ph": dict(subject="chemistry", title="Acid–Base Titration", fn=ph,
               params=[S("ca", "HCl concentration", 0.01, 1.0, 0.1, 0.01, "mol/L"), S("va", "HCl volume", 5, 50, 25, 1, "mL"),
                       S("cb", "NaOH concentration", 0.01, 1.0, 0.1, 0.01, "mol/L")],
               assumptions="Strong acid & strong base, complete dissociation, 25 °C, Kw = 10⁻¹⁴.", whatif=["What if the acid is 10× more concentrated?"]),
    "photosynthesis": dict(subject="biology", title="Photosynthesis Rate", fn=photosynthesis,
                           params=[S("light", "Light intensity", 0, 2000, 600, 10, "µmol/m²/s"), S("co2", "CO₂ concentration", 100, 1500, 420, 10, "ppm"),
                                   S("temp", "Temperature", 0, 45, 25, 1, "°C")],
                           assumptions="Illustrative limiting-factor model, not species-specific measured data.", whatif=["What if light intensity increases?", "What if it gets too hot?"]),
    "population": dict(subject="biology", title="Predator–Prey Ecosystem", fn=population,
                       params=[S("prey0", "Starting deer", 10, 800, 300, 10), S("pred0", "Starting tigers", 1, 60, 10, 1),
                               S("prey_growth", "Deer birth rate", 0.1, 2.0, 0.8, 0.05, "/yr"), S("predation", "Hunting success", 0.1, 2.0, 0.5, 0.05, "%"),
                               S("pred_death", "Tiger death rate", 0.05, 1.0, 0.3, 0.05, "/yr"), S("efficiency", "Food-to-cubs efficiency", 1, 50, 10, 1, "%")],
                       assumptions="Lotka–Volterra with logistic prey growth; no migration or disease.", whatif=["What if tigers disappear?", "What if deer breed faster?"]),
    "bacteria": dict(subject="biology", title="Bacterial Growth", fn=bacteria,
                     params=[S("n0", "Starting bacteria", 1, 1000, 10, 1), S("td", "Doubling time", 10, 120, 20, 1, "min"),
                             S("K", "Carrying capacity", 1000, 1000000, 100000, 1000)],
                     assumptions="Logistic growth in a closed flask; constant temperature.", whatif=["What if food is limited?", "What if refrigeration slows doubling?"]),
    "hardy": dict(subject="biology", title="Natural Selection on an Allele", fn=hardy,
                  params=[S("q", "Starting recessive allele frequency q", 0.01, 0.99, 0.5, 0.01), S("s", "Selection against aa", 0.0, 1.0, 0.2, 0.01),
                          S("gens", "Generations", 5, 200, 50, 5)],
                  assumptions="Large random-mating population; selection only against aa.", whatif=["What if selection is stronger?"]),
    "oxygen": dict(subject="biology", title="Breathing Underwater: Oxygen Budget", fn=oxygen,
                   params=[S("temp", "Water temperature", 0, 40, 20, 1, "°C"), S("salinity", "Salinity (% of sea water)", 0, 100, 0, 5, "%"),
                           S("need", "Human O₂ use (rest ≈ 0.36 g/min)", 0.2, 3.0, 0.36, 0.02, "g/min")],
                   assumptions="Saturated water; salinity reduces solubility by ~18% at full sea water (approx.).", whatif=["What if the water is warmer?", "What if we exercise?"]),
    "dice": dict(subject="math", title="Probability: Rolling Dice", fn=dice,
                 params=[S("dice", "Number of dice", 1, 4, 2, 1), S("trials", "Number of rolls", 10, 20000, 500, 10), S("seed", "Random seed", 0, 999, 7, 1)],
                 assumptions="Fair six-sided dice; pseudo-random numbers.", whatif=["What if we roll 10× more times?"]),
    "stats": dict(subject="math", title="Sampling & Statistics", fn=stats_sim,
                  params=[S("mean", "True mean", 0, 100, 50, 1), S("sd", "Spread (σ)", 1, 30, 10, 1), S("n", "Sample size", 5, 5000, 100, 5),
                          S("seed", "Random seed", 0, 999, 3, 1)],
                  assumptions="Normal distribution; pseudo-random sampling.", whatif=["What if the sample is bigger?"]),
}


def defaults(sim_id):
    return {p["name"]: p["default"] for p in SIMS[sim_id]["params"]}


def run(sim_id, params):
    return SIMS[sim_id]["fn"](params)


# normalise slider types: all-int or all-float per parameter (Streamlit requires matching types)
for _s in SIMS.values():
    for _p in _s["params"]:
        if _p.get("options"):
            continue
        _f = any(isinstance(_p[k], float) for k in ("min", "max", "default", "step"))
        for k in ("min", "max", "default", "step"):
            _p[k] = float(_p[k]) if _f else int(_p[k])
